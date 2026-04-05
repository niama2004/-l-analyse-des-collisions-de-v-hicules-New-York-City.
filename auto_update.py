"""
============================================================================
PROJET SID — NYC Motor Vehicle Collisions
auto_update.py — Pipeline ETL d'automatisation
============================================================================
Ce script orchestre les scripts EXISTANTS :
  1. Télécharge Crashes + Vehicles depuis NYC Open Data API
  2. Appelle geocoding.py  → reverse geocoding sur Crashes
  3. Appelle traitement.py → nettoyage + génération des 7 CSV
  4. Importe les 7 CSV dans PostgreSQL (ON CONFLICT DO NOTHING)
  5. Appelle les procédures stockées PostgreSQL
  6. Loggue tout le processus

Usage :
  python auto_update.py                  # mise à jour incrémentale
  python auto_update.py --full-reload    # rechargement complet
  python auto_update.py --check-only     # audit sans modification

Prérequis :
  pip install pandas psycopg2-binary requests
============================================================================
"""

import sys
import logging
import argparse
import subprocess
import requests
import pandas as pd
import numpy as np
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
import os

load_dotenv()

# ============================================================================
# CONFIGURATION
# ============================================================================

PROJECT_DIR = Path(__file__).parent

GEOCODING_SCRIPT  = PROJECT_DIR / "geocoding_wrapper.py"
TRAITEMENT_SCRIPT = PROJECT_DIR / "traitement.py"

CRASHES_RAW_FILE = PROJECT_DIR / "Motor_Vehicle_Collisions_-_Crashes.csv"
GEOCODED_FILE    = PROJECT_DIR / "Motor_Vehicle_Collisions_Crashes_GEOCODED.csv"
VEHICLES_FILE    = PROJECT_DIR / "Motor_Vehicle_Collisions_-_Vehicles.csv"

DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "database": "nyc_crashes_analysis",
    "user":     "postgres",
    "password": os.getenv("your_password")
}

CRASHES_ENDPOINT  = "https://data.cityofnewyork.us/resource/h9gi-nx95.json"
VEHICLES_ENDPOINT = "https://data.cityofnewyork.us/resource/bm4k-52h4.json"
API_LIMIT = 50000

# traitement.py attend ces noms EXACTS en majuscules
VEHICLES_COLUMN_RENAME = {
    "unique_id":             "UNIQUE_ID",
    "collision_id":          "COLLISION_ID",
    "vehicle_id":            "VEHICLE_ID",
    "vehicle_type":          "VEHICLE_TYPE",       # ← était "vehicle_type_code", c'est "vehicle_type"
    "contributing_factor_1": "CONTRIBUTING_FACTOR_1",
}

# ============================================================================
# Mapping API (minuscules) → noms attendus par geocoding.py et traitement.py
# geocoding.py  attend : 'CRASH DATE', 'CRASH TIME', 'ZIP CODE',
#                        'ON STREET NAME', 'CROSS STREET NAME',
#                        'CONTRIBUTING FACTOR VEHICLE 1/2',
#                        'VEHICLE TYPE CODE 1/2', etc.  (espaces, pas underscores)
# traitement.py attend : mêmes noms avec espaces (il lit le fichier GEOCODED)
# ============================================================================
CRASHES_COLUMN_RENAME = {
    # colonnes que l'API retourne avec underscore → nom original avec espace
    "CRASH_DATE":                       "CRASH DATE",
    "CRASH_TIME":                       "CRASH TIME",
    "ZIP_CODE":                         "ZIP CODE",
    "ON_STREET_NAME":                   "ON STREET NAME",
    "CROSS_STREET_NAME":                "CROSS STREET NAME",
    "OFF_STREET_NAME":                  "OFF STREET NAME",
    "NUMBER_OF_PERSONS_INJURED":        "NUMBER OF PERSONS INJURED",
    "NUMBER_OF_PERSONS_KILLED":         "NUMBER OF PERSONS KILLED",
    "NUMBER_OF_PEDESTRIANS_INJURED":    "NUMBER OF PEDESTRIANS INJURED",
    "NUMBER_OF_PEDESTRIANS_KILLED":     "NUMBER OF PEDESTRIANS KILLED",
    "NUMBER_OF_CYCLIST_INJURED":        "NUMBER OF CYCLIST INJURED",
    "NUMBER_OF_CYCLIST_KILLED":         "NUMBER OF CYCLIST KILLED",
    "NUMBER_OF_MOTORIST_INJURED":       "NUMBER OF MOTORIST INJURED",
    "NUMBER_OF_MOTORIST_KILLED":        "NUMBER OF MOTORIST KILLED",
    "CONTRIBUTING_FACTOR_VEHICLE_1":    "CONTRIBUTING FACTOR VEHICLE 1",
    "CONTRIBUTING_FACTOR_VEHICLE_2":    "CONTRIBUTING FACTOR VEHICLE 2",
    "CONTRIBUTING_FACTOR_VEHICLE_3":    "CONTRIBUTING FACTOR VEHICLE 3",
    "CONTRIBUTING_FACTOR_VEHICLE_4":    "CONTRIBUTING FACTOR VEHICLE 4",
    "CONTRIBUTING_FACTOR_VEHICLE_5":    "CONTRIBUTING FACTOR VEHICLE 5",
    "VEHICLE_TYPE_CODE1":               "VEHICLE TYPE CODE 1",
    "VEHICLE_TYPE_CODE2":               "VEHICLE TYPE CODE 2",
    "VEHICLE_TYPE_CODE_3":              "VEHICLE TYPE CODE 3",
    "VEHICLE_TYPE_CODE_4":              "VEHICLE TYPE CODE 4",
    "VEHICLE_TYPE_CODE_5":              "VEHICLE TYPE CODE 5",
}

LOG_DIR  = PROJECT_DIR / "logs"
LOG_FILE = LOG_DIR / f"update_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
LAST_UPDATE_FILE = PROJECT_DIR / "last_update.txt"

CSV_TABLE_MAP = {
    "DIM_DATE.csv":                "dim_date",
    "DIM_TIME.csv":                "dim_time",
    "DIM_BOROUGH.csv":             "dim_borough",
    "DIM_VEHICLE_TYPE.csv":        "dim_vehicle_type",
    "DIM_CONTRIBUTING_FACTOR.csv": "dim_contributing_factor",
    "DIM_LOCATION.csv":            "dim_location",
    "FAIT_ACCIDENTS.csv":          "fait_accidents",
}

# ============================================================================
# LOGGING
# ============================================================================

LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(str(LOG_FILE), encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger(__name__)


# ============================================================================
# ÉTAPE 1 — TÉLÉCHARGEMENT (Crashes + Vehicles)
# ============================================================================

def get_last_update_date():
    if LAST_UPDATE_FILE.exists():
        with open(LAST_UPDATE_FILE) as f:
            try:
                return datetime.strptime(f.read().strip(), "%Y-%m-%d").date()
            except ValueError:
                pass
    return (datetime.now() - timedelta(days=30)).date()


def save_last_update_date():
    with open(LAST_UPDATE_FILE, "w") as f:
        f.write(str(datetime.now().date()))
    log.info(f"Dernière mise à jour sauvegardée : {datetime.now().date()}")


def normalize_crashes(df):
    """
    Normalise le DataFrame Crashes pour qu'il soit identique
    au CSV manuel original attendu par geocoding.py et traitement.py.

    Règles :
      - Colonnes en MAJUSCULES
      - Underscores → espaces (ex: CRASH_DATE → CRASH DATE)
      - ZIP CODE stocké comme string propre ('10001' ou '')
        avec un caractère sentinelle pour forcer pandas à inférer object
        lors du pd.read_csv() dans geocoding.py
    """
    # 1. Tout en majuscules
    df.columns = df.columns.str.upper()

    # 2. Renommer les colonnes connues (underscore → espace)
    df = df.rename(columns=CRASHES_COLUMN_RENAME)

    # 3. Nettoyer ZIP CODE :
    #    - Convertir en string propre sans décimale ('10001', pas '10001.0')
    #    - Les NaN deviennent la chaîne vide ''
    #    Le truc clé : on ajoute un espace invisible \u200b dans les cellules
    #    vides pour que pandas ne puisse PAS inférer float64 au rechargement.
    #    geocoding.py fait crashes['ZIP CODE'].isna() donc il faut que les
    #    vraies valeurs manquantes restent NaN → on utilise np.nan pour elles
    #    et on s'assure que les valeurs présentes sont des strings.
    #
    #    Solution propre : sauvegarder avec na_rep='' et forcer dtype via
    #    un fichier .dtypes ou... plus simplement : mettre une valeur
    #    non-numérique bidon dans au moins une cellule vide → NON, ça casse les données.
    #
    #    Vraie solution : ZIP CODE doit avoir AU MOINS UNE valeur string
    #    non-vide pour que pandas infère object. C'est garanti car ~75% des
    #    lignes ont un ZIP CODE valide (ex: '10001'). Le problème vient des
    #    NaN qu'on doit laisser comme NaN (pas comme '').
    #    On force donc : valeurs présentes = string, absentes = NaN.

    if 'ZIP CODE' in df.columns:
        def clean_zip(val):
            if pd.isna(val) or str(val).strip() in ('', 'nan', 'NaN', 'NAN'):
                return np.nan
            try:
                return str(int(float(str(val).strip())))
            except (ValueError, TypeError):
                return str(val).strip()

        df['ZIP CODE'] = df['ZIP CODE'].apply(clean_zip)
        # Forcer dtype object AVANT la sauvegarde CSV
        df['ZIP CODE'] = df['ZIP CODE'].astype(object)

    return df


def download_dataset(endpoint, output_file, dataset_name, since_date=None, full_reload=False):
    """
    Télécharge un dataset NYC Open Data et le sauvegarde en CSV.
    Gère la pagination automatiquement.
    """
    log.info(f"  Téléchargement {dataset_name}...")
    all_records = []
    offset = 0

    while True:
        params = {
            "$limit":  API_LIMIT,
            "$offset": offset,
            "$order":  "crash_date DESC",
        }
        if not full_reload and since_date:
            params["$where"] = f"crash_date >= '{since_date}T00:00:00'"

        try:
            response = requests.get(endpoint, params=params, timeout=60)
            response.raise_for_status()
            records = response.json()

            if not records:
                break

            all_records.extend(records)
            log.info(f"    {len(all_records)} lignes récupérées...")

            if len(records) < API_LIMIT:
                break

            offset += API_LIMIT

        except requests.RequestException as e:
            log.error(f"  Erreur API {dataset_name} : {e}")
            raise

    if not all_records:
        log.warning(f"  Aucune donnée pour {dataset_name}.")
        return 0

    df = pd.DataFrame(all_records)

    if dataset_name == "Vehicles":
        df = df.rename(columns=VEHICLES_COLUMN_RENAME)
        cols_needed = ['UNIQUE_ID', 'COLLISION_ID', 'VEHICLE_ID', 'VEHICLE_TYPE', 'CONTRIBUTING_FACTOR_1']
        cols_present = [c for c in cols_needed if c in df.columns]
        df = df[cols_present]
        log.info(f"  Colonnes Vehicles conservées : {cols_present}")
        # Log warning if VEHICLE_TYPE missing
        if 'VEHICLE_TYPE' not in cols_present:
           log.warning("  ⚠ VEHICLE_TYPE introuvable — vérifier le nom exact dans l'API Vehicles")
                


    elif dataset_name == "Crashes":
        # Normaliser pour correspondre exactement au CSV manuel original
        df = normalize_crashes(df)
        log.info(f"  Colonnes Crashes normalisées ({len(df.columns)} colonnes)")
        log.info(f"  Exemple colonnes : {list(df.columns[:8])}")
        # Vérifier ZIP CODE dtype
        log.info(f"  ZIP CODE dtype : {df['ZIP CODE'].dtype}")
        log.info(f"  ZIP CODE non-null : {df['ZIP CODE'].notna().sum()} / {len(df)}")

    # Sauvegarder — pour Crashes on garde les NaN comme cellules vides dans le CSV
    # ce qui permet à geocoding.py de les détecter correctement avec .isna()
    df.to_csv(output_file, index=False, encoding="utf-8")
    log.info(f"  Sauvegardé : {output_file.name} ({len(df)} lignes)")
    return len(df)


def fetch_all_data(since_date=None, full_reload=False):
    log.info("=" * 60)
    log.info("ÉTAPE 1 — Téléchargement NYC Open Data API")
    log.info("=" * 60)

    nb_crashes = download_dataset(
        endpoint=CRASHES_ENDPOINT,
        output_file=CRASHES_RAW_FILE,
        dataset_name="Crashes",
        since_date=since_date,
        full_reload=full_reload
    )

    nb_vehicles = download_dataset(
        endpoint=VEHICLES_ENDPOINT,
        output_file=VEHICLES_FILE,
        dataset_name="Vehicles",
        since_date=since_date,
        full_reload=full_reload
    )

    log.info(f"  Résultat : {nb_crashes} crashes + {nb_vehicles} vehicles")
    return nb_crashes, nb_vehicles


# ============================================================================
# ÉTAPE 2 — GEOCODING (geocoding.py existant, pas modifié)
# ============================================================================

def run_script(script_path, script_name):
    """Lance un script Python existant et loggue sa sortie."""
    if not script_path.exists():
        raise FileNotFoundError(f"Script introuvable : {script_path}")

    log.info(f"  Lancement : {script_name}")
    result = subprocess.run(
        [sys.executable, str(script_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(PROJECT_DIR),
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}
    )

    if result.stdout:
        for line in result.stdout.strip().split("\n"):
            if line.strip():
                log.info(f"  [{script_name}] {line}")
    if result.stderr:
        for line in result.stderr.strip().split("\n"):
            if line.strip():
                log.warning(f"  [{script_name}] {line}")

    if result.returncode != 0:
        raise RuntimeError(f"{script_name} a échoué (code {result.returncode})")

    log.info(f"  {script_name} terminé avec succès.")


def run_geocoding():
    log.info("=" * 60)
    log.info("ÉTAPE 2 — Géocodage (geocoding.py)")
    log.info("=" * 60)
    run_script(GEOCODING_SCRIPT, "geocoding.py")


# ============================================================================
# ÉTAPE 3 — TRAITEMENT ETL (traitement.py existant, pas modifié)
# ============================================================================

def run_traitement():
    log.info("=" * 60)
    log.info("ÉTAPE 3 — Traitement ETL (traitement.py)")
    log.info("=" * 60)
    run_script(TRAITEMENT_SCRIPT, "traitement.py")

    log.info("  Vérification des 7 CSV...")
    for csv_file in CSV_TABLE_MAP.keys():
        csv_path = PROJECT_DIR / csv_file
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV manquant : {csv_file}")
        log.info(f"  ✓ {csv_file} ({csv_path.stat().st_size // 1024} KB)")


# ============================================================================
# ÉTAPE 4 — IMPORT CSV DANS POSTGRESQL
# ============================================================================

def get_connection():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        log.info("  Connexion PostgreSQL établie.")
        return conn
    except psycopg2.Error as e:
        log.error(f"Échec connexion PostgreSQL : {e}")
        raise


def import_csv_to_table(conn, csv_file, table_name):
    """Importe un CSV dans PostgreSQL. ON CONFLICT DO NOTHING = jamais de doublons."""
    csv_path = PROJECT_DIR / csv_file
    log.info(f"  Import {csv_file} → {table_name}...")

    df = pd.read_csv(csv_path, low_memory=False)
    if table_name == "dim_borough":
        df = df.rename(columns={"avg_population": "population"})
    if df.empty:
        log.warning(f"  CSV vide : {csv_file}")
        return 0

    cols = list(df.columns)
    rows = [
        tuple(None if pd.isna(v) else v for v in row)
        for row in df.itertuples(index=False)
    ]

    sql = f"""
        INSERT INTO {table_name} ({', '.join(cols)})
        VALUES %s
        ON CONFLICT DO NOTHING
    """

    cur = conn.cursor()
    try:
        execute_values(cur, sql, rows, page_size=1000)
        conn.commit()
        inserted = cur.rowcount
        log.info(f"  ✓ {table_name} : {inserted} nouvelles lignes")
        return inserted
    except psycopg2.Error as e:
        conn.rollback()
        log.error(f"  Erreur import {table_name} : {e}")
        raise
    finally:
        cur.close()


def import_all_csvs(conn):
    log.info("=" * 60)
    log.info("ÉTAPE 4 — Import des 7 CSV dans PostgreSQL")
    log.info("=" * 60)
    total = 0
    for csv_file, table_name in CSV_TABLE_MAP.items():
        total += import_csv_to_table(conn, csv_file, table_name)
    log.info(f"  Total nouvelles lignes insérées : {total}")
    return total


# ============================================================================
# ÉTAPE 5 — PROCÉDURES STOCKÉES
# ============================================================================

def call_stored_procedures(conn):
    log.info("=" * 60)
    log.info("ÉTAPE 5 — Procédures stockées PostgreSQL")
    log.info("=" * 60)

    procedures = [
        "CALL sp_refresh_stats()",
        "CALL sp_detect_anomalies()",
        "CALL sp_log_update()",
    ]

    cur = conn.cursor()
    for proc in procedures:
        try:
            cur.execute(proc)
            conn.commit()
            log.info(f"  ✓ {proc}")
        except psycopg2.Error as e:
            conn.rollback()
            log.warning(f"  ⚠ {proc} ignoré : {e}")
    cur.close()


# ============================================================================
# PIPELINE PRINCIPAL
# ============================================================================

def run_pipeline(full_reload=False, check_only=False):
    start_time = datetime.now()
    log.info("=" * 60)
    log.info("DÉMARRAGE PIPELINE ETL — NYC Motor Vehicle Collisions")
    log.info(f"Date : {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    log.info(f"Mode : {'FULL RELOAD' if full_reload else 'CHECK ONLY' if check_only else 'INCRÉMENTAL'}")
    log.info("=" * 60)

    conn = None
    try:
        conn = get_connection()

        if check_only:
            log.info("Mode CHECK ONLY — aucune modification des données.")
            call_stored_procedures(conn)
            return

        since_date = None if full_reload else get_last_update_date()
        nb_crashes, nb_vehicles = fetch_all_data(since_date, full_reload)

        if nb_crashes == 0:
            log.info("Aucun nouveau crash. Pipeline terminé.")
            return

        run_geocoding()
        run_traitement()

        nb_inserted = import_all_csvs(conn)
        call_stored_procedures(conn)
        save_last_update_date()

        duration = (datetime.now() - start_time).seconds
        log.info("=" * 60)
        log.info("PIPELINE TERMINÉ AVEC SUCCÈS")
        log.info(f"  Crashes téléchargés  : {nb_crashes}")
        log.info(f"  Vehicles téléchargés : {nb_vehicles}")
        log.info(f"  Lignes insérées      : {nb_inserted}")
        log.info(f"  Durée totale         : {duration}s")
        log.info(f"  Log                  : {LOG_FILE}")
        log.info("=" * 60)

    except Exception as e:
        log.error(f"ERREUR PIPELINE : {e}", exc_info=True)
        raise
    finally:
        if conn:
            conn.close()
            log.info("Connexion PostgreSQL fermée.")


# ============================================================================
# POINT D'ENTRÉE
# ============================================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline ETL — NYC Motor Vehicle Collisions")
    parser.add_argument("--full-reload", action="store_true",
                        help="Recharge toutes les données depuis le début")
    parser.add_argument("--check-only", action="store_true",
                        help="Audit uniquement, sans modifier les données")
    args = parser.parse_args()
    run_pipeline(full_reload=args.full_reload, check_only=args.check_only)