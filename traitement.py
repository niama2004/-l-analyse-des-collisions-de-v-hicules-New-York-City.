# ============================================================================
# SCRIPT ETL COMPLET - NYC MOTOR VEHICLE COLLISIONS
# Nettoyage et Transformation pour PostgreSQL
# ============================================================================

import pandas as pd
import numpy as np
import re
from datetime import datetime, time
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("ETL - NETTOYAGE ET TRANSFORMATION DES DONNÉES")
print("=" * 80)

# ============================================================================
# ÉTAPE 1: CHARGEMENT DES DONNÉES BRUTES
# ============================================================================

print("\n📥 CHARGEMENT DES FICHIERS CSV...")

crashes = pd.read_csv('Motor_Vehicle_Collisions_Crashes_GEOCODED.csv')
vehicles = pd.read_csv('Motor_Vehicle_Collisions_-_Vehicles.csv')

print(f"✅ CRASHES   : {len(crashes):,} lignes")
print(f"✅ VEHICLES  : {len(vehicles):,} lignes")

# ============================================================================
# ÉTAPE 2: TRAITEMENT CRASHES
# ============================================================================

print("\n" + "=" * 80)
print("🚗 TRAITEMENT DATASET CRASHES")
print("=" * 80)

# 2.1 Sélectionner colonnes utiles
colonnes_crashes = [
    'COLLISION_ID', 'CRASH DATE', 'CRASH TIME', 'BOROUGH', 'ZIP CODE',
    'LATITUDE', 'LONGITUDE', 'ON STREET NAME', 'CROSS STREET NAME',
    'NUMBER OF PERSONS INJURED', 'NUMBER OF PERSONS KILLED',
    'NUMBER OF PEDESTRIANS INJURED', 'NUMBER OF PEDESTRIANS KILLED',
    'NUMBER OF CYCLIST INJURED', 'NUMBER OF CYCLIST KILLED',
    'NUMBER OF MOTORIST INJURED', 'NUMBER OF MOTORIST KILLED',
    'CONTRIBUTING FACTOR VEHICLE 1', 'CONTRIBUTING FACTOR VEHICLE 2',
    'VEHICLE TYPE CODE 1', 'VEHICLE TYPE CODE 2'
]

crashes_clean = crashes[colonnes_crashes].copy()
print(f"\n✓ Colonnes réduites: 29 → {len(colonnes_crashes)}")

# 2.2 Convertir dates/heures
print("\n✓ Conversion dates et heures...")
crashes_clean['CRASH_DATE'] = pd.to_datetime(crashes_clean['CRASH DATE'], errors='coerce')
crashes_clean['CRASH_TIME_CLEAN'] = pd.to_datetime(crashes_clean['CRASH TIME'], format='%H:%M', errors='coerce').dt.time


# Supprimer lignes avec dates invalides
crashes_clean = crashes_clean[crashes_clean['CRASH_DATE'].notna()].copy()
print(f"  Lignes après nettoyage dates: {len(crashes_clean):,}")

# 2.3 Nettoyer colonnes texte (trim, uppercase)
print("\n✓ Nettoyage colonnes texte...")
text_columns = ['BOROUGH', 'ON STREET NAME', 'CROSS STREET NAME', 
                'CONTRIBUTING FACTOR VEHICLE 1', 'CONTRIBUTING FACTOR VEHICLE 2',
                'VEHICLE TYPE CODE 1', 'VEHICLE TYPE CODE 2']

for col in text_columns:
    if col in crashes_clean.columns:
        crashes_clean[col] = crashes_clean[col].astype(str).str.strip().str.upper()
        crashes_clean[col] = crashes_clean[col].replace(['NAN', 'NONE', ''], np.nan)

# 2.4 Normaliser BOROUGH : 
print("\n✓ Normalisation BOROUGH...")
#crashes_clean['BOROUGH'] = crashes_clean['BOROUGH'].replace({
#    'BROOKLYN': 'BROOKLYN',
#    'MANHATTAN': 'MANHATTAN',
#    'QUEENS': 'QUEENS',
#    'BRONX': 'BRONX',
#    'STATEN ISLAND': 'STATEN ISLAND'
#}) we checked previously , there is no mistyping
crashes_clean['BOROUGH'] = crashes_clean['BOROUGH'].fillna('UNKNOWN')

# 2.5 Filtrer accidents avec localisation : won't do it cuz the unknown mean just outside the perimetre of new york
#print("\n✓ Filtrage accidents avec localisation...")
#crashes_clean = crashes_clean[
#    (crashes_clean['BOROUGH'] != 'UNKNOWN') | 
#    (crashes_clean['LATITUDE'].notna())
#].copy()
print(f"  Lignes après des modifications: {len(crashes_clean):,} ({len(crashes_clean)/len(crashes)*100:.1f}%)")

# 2.6 Nettoyer ZIP CODE
print("\n✓ Nettoyage ZIP CODE...")
crashes_clean['ZIP CODE'] = crashes_clean['ZIP CODE'].astype(str).str.strip()
crashes_clean['ZIP CODE'] = crashes_clean['ZIP CODE'].replace(['nan', 'NAN', ''], '00000')

# 2.7 Valider coordonnées GPS (NYC bounds)
print("\n✓ Validation coordonnées GPS...")

total = len(crashes_clean)

# Compter chaque catégorie AVANT nettoyage
nan_coords = crashes_clean[['LATITUDE', 'LONGITUDE']].isna().any(axis=1).sum()
zero_coords = (
    (crashes_clean['LATITUDE'] == 0) | 
    (crashes_clean['LONGITUDE'] == 0)
).sum()

valid_coords_mask = (
    (crashes_clean['LATITUDE'].between(40.4, 41.0)) & 
    (crashes_clean['LONGITUDE'].between(-74.3, -73.7))
)

invalid_nonzero = (
    ~valid_coords_mask & 
    (crashes_clean['LATITUDE'] != 0) & 
    (crashes_clean['LONGITUDE'] != 0) & 
    crashes_clean['LATITUDE'].notna() & 
    crashes_clean['LONGITUDE'].notna()
).sum()

valid = valid_coords_mask.sum()

print(f"""
{'='*45}
📊 RÉPARTITION DES COORDONNÉES GPS
{'='*45}
  Total lignes                : {total:>10,} (100%)

  ✅ Valides (dans NYC)       : {valid:>10,} ({valid/total*100:.1f}%)
  ❌ NaN                      : {nan_coords:>10,} ({nan_coords/total*100:.1f}%)
  ❌ Zéro (0.0, 0.0)          : {zero_coords:>10,} ({zero_coords/total*100:.1f}%)
  ❌ Non-nulles mais hors NYC : {invalid_nonzero:>10,} ({invalid_nonzero/total*100:.1f}%)
{'='*45}
  Total invalides             : {total-valid:>10,} ({(total-valid)/total*100:.1f}%)
{'='*45}
""")

# ============================================================
# CAS 1: Zéros et NaN → NaN
# ============================================================
zero_or_nan_mask = (
    (crashes_clean['LATITUDE'].isna()) |
    (crashes_clean['LONGITUDE'].isna()) |
    (crashes_clean['LATITUDE'] == 0) |
    (crashes_clean['LONGITUDE'] == 0)
)
crashes_clean.loc[zero_or_nan_mask, ['LATITUDE', 'LONGITUDE']] = np.nan
print(f"❌ Zéros/NaN remplacés : {zero_or_nan_mask.sum():,}")

# ============================================================
# CAS 2: Voir à quoi ressemblent les non-valides non-nulls
# ============================================================
out_of_nyc_mask = (
    crashes_clean['LATITUDE'].notna() &
    crashes_clean['LONGITUDE'].notna() &
    ~(
        crashes_clean['LATITUDE'].between(40.4, 41.0) &
        crashes_clean['LONGITUDE'].between(-74.3, -73.7)
    )
)

out_of_nyc = crashes_clean[out_of_nyc_mask]
print(f"\n🔍 Non-valides mais non-nulls : {len(out_of_nyc):,}")
print("="*60)
print(out_of_nyc[['COLLISION_ID', 'LATITUDE', 'LONGITUDE', 'BOROUGH', 'ZIP CODE']].to_string())

# 2.8 Nettoyer facteurs contributifs
print("\n✓ Nettoyage facteurs contributifs...")

print("\n📊 Valeurs unique avant nettoyage")

for col in ['CONTRIBUTING FACTOR VEHICLE 1', 'CONTRIBUTING FACTOR VEHICLE 2']:
    unique_vals = crashes_clean[col].value_counts(dropna=False)
    print(f"\n🔹 {col}")
    print(f"   Nombre de valeurs uniques: {crashes_clean[col].nunique(dropna=False)}")
    print(f"\n{unique_vals.to_string()}")
    print("-"*60)

crashes_clean['CONTRIBUTING FACTOR VEHICLE 1'] = crashes_clean['CONTRIBUTING FACTOR VEHICLE 1'].replace(
    ['UNSPECIFIED', 'UNKNOWN', ''], 'Unspecified'
)
crashes_clean['CONTRIBUTING FACTOR VEHICLE 2'] = crashes_clean['CONTRIBUTING FACTOR VEHICLE 2'].replace(
    ['UNSPECIFIED', 'UNKNOWN', ''], np.nan
)

# 2.9 Remplacer NaN dans mesures par 0
print("\n✓ Remplacement NaN dans KPIs par 0...")
kpi_cols = [
    'NUMBER OF PERSONS INJURED', 'NUMBER OF PERSONS KILLED',
    'NUMBER OF PEDESTRIANS INJURED', 'NUMBER OF PEDESTRIANS KILLED',
    'NUMBER OF CYCLIST INJURED', 'NUMBER OF CYCLIST KILLED',
    'NUMBER OF MOTORIST INJURED', 'NUMBER OF MOTORIST KILLED'
]
crashes_clean[kpi_cols] = crashes_clean[kpi_cols].fillna(0).astype(int)

print(f"\n✅ CRASHES nettoyé: {len(crashes_clean):,} lignes conservées")

# ============================================================================
# ÉTAPE 3: CRÉATION DIM_DATE
# ============================================================================

print("\n" + "=" * 80)
print("📅 CRÉATION DIM_DATE")
print("=" * 80)

unique_dates = crashes_clean['CRASH_DATE'].dropna().unique()
unique_dates = pd.Series(unique_dates)
unique_dates = pd.to_datetime(unique_dates).sort_values()
# Jours fériés fédéraux US (2012-2026)
us_holidays = [
    # New Year's Day
    '2012-01-01','2013-01-01','2014-01-01','2015-01-01','2016-01-01',
    '2017-01-01','2018-01-01','2019-01-01','2020-01-01','2021-01-01',
    '2022-01-01','2023-01-01','2024-01-01','2025-01-01','2026-01-01',
    # Independence Day
    '2012-07-04','2013-07-04','2014-07-04','2015-07-04','2016-07-04',
    '2017-07-04','2018-07-04','2019-07-04','2020-07-04','2021-07-04',
    '2022-07-04','2023-07-04','2024-07-04','2025-07-04',
    # Christmas
    '2012-12-25','2013-12-25','2014-12-25','2015-12-25','2016-12-25',
    '2017-12-25','2018-12-25','2019-12-25','2020-12-25','2021-12-25',
    '2022-12-25','2023-12-25','2024-12-25','2025-12-25',
    # Thanksgiving (4ème jeudi novembre)
    '2012-11-22','2013-11-28','2014-11-27','2015-11-26','2016-11-24',
    '2017-11-23','2018-11-22','2019-11-28','2020-11-26','2021-11-25',
    '2022-11-24','2023-11-23','2024-11-28','2025-11-27',
    # Labor Day (1er lundi septembre)
    '2012-09-03','2013-09-02','2014-09-01','2015-09-07','2016-09-05',
    '2017-09-04','2018-09-03','2019-09-02','2020-09-07','2021-09-06',
    '2022-09-05','2023-09-04','2024-09-02','2025-09-01',
]


dim_date = pd.DataFrame({
    'date_id': range(1, len(unique_dates) + 1),
    'date_full': unique_dates
})

# Attributs calculés
dim_date['year'] = dim_date['date_full'].dt.year
dim_date['month'] = dim_date['date_full'].dt.month
dim_date['month_name'] = dim_date['date_full'].dt.month_name()
dim_date['day'] = dim_date['date_full'].dt.day
dim_date['day_of_week'] = dim_date['date_full'].dt.dayofweek + 1  # 1=Lundi, 7=Dimanche
dim_date['day_name'] = dim_date['date_full'].dt.day_name()
dim_date['quarter'] = dim_date['date_full'].dt.quarter
dim_date['is_weekend'] = dim_date['day_of_week'].isin([6, 7])
dim_date['is_holiday'] = dim_date['date_full'].astype(str).isin(us_holidays)

# Saison
def get_season(month):
    if month in [12, 1, 2]:
        return 'Winter'
    elif month in [3, 4, 5]:
        return 'Spring'
    elif month in [6, 7, 8]:
        return 'Summer'
    else:
        return 'Fall'

dim_date['season'] = dim_date['month'].apply(get_season)

print(f"✅ DIM_DATE créée: {len(dim_date):,} dates uniques")
print(f"   Période: {dim_date['date_full'].min()} → {dim_date['date_full'].max()}")

# ============================================================================
# ÉTAPE 4: CRÉATION DIM_TIME
# ============================================================================

print("\n" + "=" * 80)
print("🕐 CRÉATION DIM_TIME")
print("=" * 80)

# Créer toutes les heures possibles (simplification: par heure, pas par minute)
hours = range(0, 24)
dim_time = pd.DataFrame({
    'time_id': hours,
    'crash_time': [time(h, 0, 0) for h in hours],
    'hour': hours
})

# Catégorisation
def get_time_period(hour):
    if 6 <= hour < 12:
        return 'Morning'
    elif 12 <= hour < 18:
        return 'Afternoon'
    elif 18 <= hour < 22:
        return 'Evening'
    else:
        return 'Night'

dim_time['time_period'] = dim_time['hour'].apply(get_time_period)
dim_time['is_rush_hour'] = dim_time['hour'].isin([7, 8, 9, 10, 16, 17, 18, 19])
dim_time['is_daylight'] = dim_time['hour'].between(6 , 20)

print(f"✅ DIM_TIME créée: {len(dim_time):,} créneaux horaires")

# ============================================================================
# ÉTAPE 5: CRÉATION DIM_BOROUGH
# ============================================================================

print("\n" + "=" * 80)
print("🏙️  CRÉATION DIM_BOROUGH")
print("=" * 80)

# Table manuelle (données US Census 2023)
dim_borough = pd.DataFrame({
    'borough_id': [1, 2, 3, 4, 5, 6],
    'borough_name': ['MANHATTAN', 'BROOKLYN', 'QUEENS', 'BRONX', 'STATEN ISLAND', 'UNKNOWN'],
    'avg_population': [1613106, 2572160, 2298084, 1395002, 481665, 0],
    'area_sq_miles': [22.8, 69.5, 108.1, 42.2, 57.5, 0],
    'density': [70750.3, 37009.5, 21258.9, 33056.9, 8376.8, 0]
})

print(f"✅ DIM_BOROUGH créée: {len(dim_borough):,} boroughs")

# ============================================================================
# ÉTAPE 6: CRÉATION DIM_LOCATION
# ============================================================================

print("\n" + "=" * 80)
print("📍 CRÉATION DIM_LOCATION")
print("=" * 80)

# Grouper locations similaires
location_cols = ['ON STREET NAME', 'CROSS STREET NAME', 'ZIP CODE']

for col in ['ON STREET NAME', 'CROSS STREET NAME', 'ZIP CODE']:
    crashes_clean[col] = crashes_clean[col].fillna('').astype(str).str.strip()

dim_location = crashes_clean[location_cols].drop_duplicates().reset_index(drop=True)
# Keeps only unique rows combination of location columns 

# OPTIONAL: aggregate lat/lon safely
coords = crashes_clean.groupby(location_cols)[['LATITUDE', 'LONGITUDE']].mean().reset_index()
# For each unique location, computes the mean LAT/LON across all crashes that happened there

dim_location = dim_location.merge(coords, on= location_cols, how='left')
dim_location = dim_location.drop_duplicates(
    subset=['ON STREET NAME', 'CROSS STREET NAME', 'ZIP CODE']
)
dim_location['location_id'] = range(1, len(dim_location) + 1)

# Catégoriser type
def get_location_type(row):
    if pd.notna(row['CROSS STREET NAME']) and row['CROSS STREET NAME'] != '':
        return 'Intersection'
    elif pd.notna(row['ON STREET NAME']) and 'HIGHWAY' in str(row['ON STREET NAME']):
        return 'Highway'
    elif pd.notna(row['ON STREET NAME']):
        return 'Mid-Block'
    else:
        return 'Off-Street'

dim_location['location_type'] = dim_location.apply(get_location_type, axis=1)


# Réorganiser colonnes
dim_location = dim_location[[
    'location_id',
    'ON STREET NAME',
    'CROSS STREET NAME',
    'ZIP CODE',
    'LATITUDE',
    'LONGITUDE',
    'location_type'
]]
dim_location.columns = [
    'location_id',
    'on_street_name',
    'cross_street_name',
    'zip_code',
    'latitude',
    'longitude',
    'location_type'
]

print(f"✅ DIM_LOCATION créée: {len(dim_location):,} locations uniques")

# ============================================================================
# ÉTAPE 7: TRAITEMENT VEHICLES (pour dimensions)
# ============================================================================

print("\n" + "=" * 80)
print("🚙 TRAITEMENT DATASET VEHICLES")
print("=" * 80)

# Colonnes à garder
colonnes_vehicles = [
    'UNIQUE_ID', 'COLLISION_ID', 'VEHICLE_ID', 'VEHICLE_TYPE',
    'CONTRIBUTING_FACTOR_1']

vehicles_clean = vehicles[colonnes_vehicles].copy()

# Nettoyer texte
vehicles_clean['VEHICLE_TYPE'] = vehicles_clean['VEHICLE_TYPE'].astype(str).str.strip().str.upper()
vehicles_clean['VEHICLE_TYPE'] = vehicles_clean['VEHICLE_TYPE'].replace(['NAN', 'NONE', ''], 'UNKNOWN')

vehicles_clean['CONTRIBUTING_FACTOR_1'] = vehicles_clean['CONTRIBUTING_FACTOR_1'].astype(str).str.strip().str.upper()
vehicles_clean['CONTRIBUTING_FACTOR_1'] = vehicles_clean['CONTRIBUTING_FACTOR_1'].replace(
    ['NAN', 'NONE', '', 'UNSPECIFIED'], 'Unspecified'
)

print(f"✅ VEHICLES nettoyé: {len(vehicles_clean):,} lignes")

# ============================================================================
# ÉTAPE 8: CRÉATION DIM_VEHICLE_TYPE
# ============================================================================

print("\n" + "=" * 80)
print("🚗 CRÉATION DIM_VEHICLE_TYPE")
print("=" * 80)


# Dictionnaire de consolidation (regex → label propre)
VEHICLE_MAP = [
    (r'.*SEDAN.*|.*4\s?DR.*|.*2\s?DR.*|.*SALOON.*',        'SEDAN'),
    (r'.*SPORT.?UTIL.*|.*\bSUV\b.*',                        'SUV'),
    (r'.*STATION.?WAG.*',                                   'STATION WAGON'),
    (r'.*PICK.?UP.*',                                       'PICK-UP TRUCK'),
    (r'.*MINIVAN.*|.*MINI.?VAN.*',                          'MINIVAN'),
    (r'.*\bVAN\b.*',                                        'VAN'),
    (r'.*BOX.?TRUCK.*|.*BOX.?TR.*',                         'BOX TRUCK'),
    (r'.*DUMP.?TR.*',                                       'DUMP TRUCK'),
    (r'.*TRACTOR.*|.*SEMI.*|.*18.?WHEEL.*',                 'TRACTOR-TRAILER'),
    (r'.*GARBAGE.*|.*SANIT.*|.*REFUS.*',                    'GARBAGE TRUCK'),
    (r'.*FLAT.?BED.*|.*FLATB.*',                            'FLATBED TRUCK'),
    (r'.*\bTRUCK\b.*|.*\bTRK\b.*',                         'TRUCK (OTHER)'),
    (r'.*\bBUS\b.*|.*SCHOOL.?BUS.*|.*COACH.*',              'BUS'),
    (r'.*TAXI.*',                                           'TAXI'),
    (r'.*LIVERY.*',                                         'LIVERY VEHICLE'),
    (r'.*AMBU.*',                                           'AMBULANCE'),
    (r'.*FIRE.*|.*FIRET.*',                                 'FIRE TRUCK'),
    (r'.*MOTORCYCLE.*|.*MOTOR.?BIKE.*',                     'MOTORCYCLE'),
    (r'.*MOPED.*|.*MOPAD.*',                                'MOPED'),
    (r'.*E.?BIKE.*|.*ELECTRIC.?BIKE.*',                     'E-BIKE'),
    (r'.*E.?SCOOT.*|.*ELECTRIC.?SCOOT.*',                   'E-SCOOTER'),
    (r'.*SCOOTER.*',                                        'SCOOTER'),
    (r'.*BICYCLE.*|\bBIKE\b',                               'BICYCLE'),
    (r'.*BACKHOE.*|.*EXCAVAT.*|.*BULLDOZ.*|.*FORKLIFT.*',   'CONSTRUCTION EQUIPMENT'),
    (r'.*UNKNOWN.*|^\s*$|^[0-9\.\-\?]+$|^[A-Z]{1,2}$',    'UNKNOWN'),
]

def consolidate_vehicle(vtype):
    vtype = str(vtype).strip().upper()
    for pattern, label in VEHICLE_MAP:
        if re.match(pattern, vtype):
            return label
    return 'OTHER'

# Appliquer AVANT de créer la dimension
crashes_clean['VEHICLE TYPE CODE 1'] = crashes_clean['VEHICLE TYPE CODE 1'].apply(consolidate_vehicle)
crashes_clean['VEHICLE TYPE CODE 2'] = crashes_clean['VEHICLE TYPE CODE 2'].apply(consolidate_vehicle)
vehicles_clean['VEHICLE_TYPE']        = vehicles_clean['VEHICLE_TYPE'].apply(consolidate_vehicle)

# Combiner types de CRASHES et VEHICLES
types_crashes = crashes_clean['VEHICLE TYPE CODE 1'].dropna().unique()
types_vehicles = vehicles_clean['VEHICLE_TYPE'].dropna().unique()
all_types = pd.Series(list(set(types_crashes) | set(types_vehicles)))

dim_vehicle_type = pd.DataFrame({
    'vehicle_type_id': range(1, len(all_types) + 1),
    'vehicle_type': sorted(all_types)
})

# Catégoriser
def categorize_vehicle(vtype):
    vtype = str(vtype).upper().strip()
    
    if vtype in ['', 'NAN', 'UNKNOWN', 'UNSPECIFIED']:
        return 'Unknown', 'Unknown'
    elif any(x in vtype for x in ['SEDAN', 'COUPE', 'WAGON', 'HATCHBACK', 'CONVERTIBLE']):
        return 'Light Vehicle', 'Light'
    elif any(x in vtype for x in ['SUV', 'SPORT UTILITY', 'VAN', 'MINIVAN']):
        return 'Light Vehicle', 'Medium'
    elif 'PICK-UP TRUCK' in vtype:
        return 'Light Vehicle', 'Medium'
    elif any(x in vtype for x in ['TAXI', 'LIVERY', 'UBER', 'LYFT']):
        return 'Commercial', 'Medium'
    elif any(x in vtype for x in ['AMBULANCE', 'FIRE', 'POLICE']):
        return 'Emergency', 'Heavy'
    elif any(x in vtype for x in ['TRUCK', 'BOX', 'DUMP', 'TRAILER', 'TRACTOR', 
                                    'FLAT BED', 'GARBAGE', 'CHASSIS', 'CONCRETE']):
        return 'Heavy Vehicle', 'Heavy'
    elif 'BUS' in vtype:
        return 'Heavy Vehicle', 'Heavy'
    elif any(x in vtype for x in ['MOTORCYCLE', 'MOPED', 'SCOOTER']):
        return 'Two-Wheeler', 'Light'
    elif any(x in vtype for x in ['BIKE', 'BICYCLE', 'E-BIKE', 'E-SCOOT']):
        return 'Two-Wheeler', 'Light'
    else:
        return 'Other', 'Unknown'

dim_vehicle_type[['vehicle_category', 'vehicle_size']] = dim_vehicle_type['vehicle_type'].apply(
    lambda x: pd.Series(categorize_vehicle(x))
)

dim_vehicle_type['is_commercial'] = dim_vehicle_type['vehicle_category'].isin([
    'Commercial', 
    'Emergency', 
])

print(f"✅ DIM_VEHICLE_TYPE créée: {len(dim_vehicle_type):,} types")
print("\nDistribution par catégorie:")
print(dim_vehicle_type['vehicle_category'].value_counts())
print("\nvoir exactement quels 25 types ont survécu et si SEDAN, SUV sont bien là.")
print(dim_vehicle_type[['vehicle_type','vehicle_category']].to_string())

# ============================================================================
# ÉTAPE 9: CRÉATION DIM_CONTRIBUTING_FACTOR
# ============================================================================

print("\n" + "=" * 80)
print("⚠️  CRÉATION DIM_CONTRIBUTING_FACTOR")
print("=" * 80)

# Combiner facteurs de CRASHES et VEHICLES
factors_crashes_1 = crashes_clean['CONTRIBUTING FACTOR VEHICLE 1'].dropna().unique()
factors_crashes_2 = crashes_clean['CONTRIBUTING FACTOR VEHICLE 2'].dropna().unique()
factors_vehicles = vehicles_clean['CONTRIBUTING_FACTOR_1'].dropna().unique()
all_factors = pd.Series(list(set(factors_crashes_1) | set(factors_crashes_2) | set(factors_vehicles)))

dim_factor = pd.DataFrame({
    'factor_id': range(1, len(all_factors) + 1),
    'factor_description': sorted(all_factors)
})

# Catégoriser
def categorize_factor(factor):
    factor = str(factor).upper()
    
    # DRIVER BEHAVIOR - High severity
    if any(x in factor for x in ['ALCOHOL', 'DRUG', 'IMPAIRED', 'INTOXICATED']):
        return 'Driver Behavior', 'High', True
    elif any(x in factor for x in ['UNSAFE SPEED', 'SPEED', 'RACING']):
        return 'Driver Behavior', 'High', True
    elif any(x in factor for x in ['AGGRESSIVE', 'ROAD RAGE']):
        return 'Driver Behavior', 'High', True
    elif any(x in factor for x in ['EATING', 'DRINKING']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['HEADPHONES', 'LISTENING']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['FAILURE TO KEEP RIGHT']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['PRESCRIPTION MEDICATION']):
        return 'Driver Behavior', 'High', True
    elif any(x in factor for x in ['ILLNESS', 'ILLNES']):
        return 'Driver Behavior', 'Medium', False  # pas vraiment évitable
    elif any(x in factor for x in ['REACTION TO', 'UNINVOLVED VEHICLE']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['DRIVERLESS', 'RUNAWAY']):
        return 'Vehicle Condition', 'High', False
    
    # DRIVER BEHAVIOR - Medium severity
    elif any(x in factor for x in ['DISTRACTION', 'INATTENTION', 'CELL PHONE', 
                                    'ELECTRONIC', 'TEXTING']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['YIELD', 'RIGHT-OF-WAY']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['UNSAFE LANE', 'LANE CHANGING', 'IMPROPER LANE']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['FOLLOWING TOO CLOSELY', 'FOLLOWING CLOSELY']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['BACKING UNSAFELY', 'BACKING']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['PASSING', 'OVERTAKING']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['TRAFFIC CONTROL', 'STOP SIGN', 'RED LIGHT', 
                                    'SIGNAL']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['TURNING IMPROPERLY', 'IMPROPER TURN']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['FATIGUED', 'DROWSY', 'FELL ASLEEP']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['INEXPERIENCE', 'INEXPERIENCED']):
        return 'Driver Behavior', 'Medium', True
    elif any(x in factor for x in ['PEDESTRIAN ERROR', 'BICYCLIST ERROR', 
                                    'CYCLIST ERROR']):
        return 'Driver Behavior', 'Medium', True
    
    # VEHICLE CONDITION
    elif any(x in factor for x in ['BRAKE', 'BRAKES']):
        return 'Vehicle Condition', 'Medium', True
    elif any(x in factor for x in ['TIRE', 'TYRE']):
        return 'Vehicle Condition', 'Medium', True
    elif any(x in factor for x in ['STEERING', 'ACCELERATOR', 'HEADLIGHT', 
                                    'VEHICLE DEFECT', 'DEFECTIVE']):
        return 'Vehicle Condition', 'Medium', True
    elif any(x in factor for x in ['OVERSIZED VEHICLE', 'LOST CONSCIOUSNESS',
                                    'PHYSICAL DISABILITY']):
        return 'Vehicle Condition', 'Medium', False
    elif any(x in factor for x in ['OTHER VEHICULAR', 'VEHICLE VANDALISM']):
        return 'Vehicle Condition', 'Medium', False

    
    # ENVIRONMENT
    elif any(x in factor for x in ['PAVEMENT SLIPPERY', 'SLIPPERY']):
        return 'Environment', 'Low', False
    elif any(x in factor for x in ['GLARE', 'FOG', 'RAIN', 'SNOW', 
                                    'ICE', 'WEATHER', 'WIND']):
        return 'Environment', 'Low', False
    elif any(x in factor for x in ['VIEW OBSTRUCTED', 'LIMITED VISIBILITY']):
        return 'Environment', 'Low', False
    elif any(x in factor for x in ['ANIMALS', 'ANIMAL']):
        return 'Environment', 'Low', False
    elif any(x in factor for x in ['OTHER LIGHTING', 'LIGHTING']):
        return 'Infrastructure', 'Low', False

    # INFRASTRUCTURE
    elif any(x in factor for x in ['PAVEMENT DEFECTIVE', 'PAVEMENT DEFECT']):
        return 'Infrastructure', 'Low', False
    elif any(x in factor for x in ['OBSTRUCTION', 'DEBRIS']):
        return 'Infrastructure', 'Low', False
    elif any(x in factor for x in ['LANE MARKING', 'IMPROPER MARKING']):
        return 'Infrastructure', 'Low', False
    elif any(x in factor for x in ['TRAFFIC DEVICE', 'TRAFFIC SIGN', 
                                    'IMPROPER SIGNAL']):
        return 'Infrastructure', 'Low', False
    
    # OTHER / UNSPECIFIED
    elif factor in ['1', '80']:
        return 'Other', 'Low', False
    elif any(x in factor for x in ['UNSPECIFIED', 'UNKNOWN', 'OTHER']):
        return 'Other', 'Low', False
    
    
    else:
        return 'Other', 'Low', False
dim_factor[['factor_category', 'severity_level', 'is_preventable']] = dim_factor['factor_description'].apply(
    lambda x: pd.Series(categorize_factor(x))
)

print(f"✅ DIM_CONTRIBUTING_FACTOR créée: {len(dim_factor):,} facteurs")
print("\nDistribution par catégorie:")
print(dim_factor['factor_category'].value_counts())
print("\nvoir exactement lesquels restent en Other et les catégoriser manuellement.")
print(dim_factor[dim_factor['factor_category'] == 'Other']['factor_description'].tolist())
# ============================================================================
# ÉTAPE 10: CRÉATION FAIT_ACCIDENTS (avec FKs)
# ============================================================================

print("\n" + "=" * 80)
print("🔴 CRÉATION FAIT_ACCIDENTS")
print("=" * 80)

fait_accidents = crashes_clean.copy()


# Ajouter date_id
fait_accidents = fait_accidents.merge(
    dim_date[['date_id', 'date_full']],
    left_on='CRASH_DATE',
    right_on='date_full',
    how='left'
)

# Ajouter time_id (extraire heure depuis CRASH_TIME_CLEAN)
# Méthode correcte pour extraire l'heure depuis un objet time
fait_accidents['hour'] = fait_accidents['CRASH_TIME_CLEAN'].apply(
    lambda t: t.hour if pd.notna(t) and hasattr(t, 'hour') else np.nan
)
fait_accidents = fait_accidents.merge(
    dim_time[['time_id', 'hour']],
    on='hour',
    how='left'
)

# Ajouter borough_id
fait_accidents = fait_accidents.merge(
    dim_borough[['borough_id', 'borough_name']],
    left_on='BOROUGH',
    right_on='borough_name',
    how='left'
)

# Ajouter location_id
fait_accidents = fait_accidents.merge(
    dim_location[['location_id', 'on_street_name', 'cross_street_name', 'zip_code']],
    left_on=['ON STREET NAME', 'CROSS STREET NAME', 'ZIP CODE'],
    right_on=['on_street_name', 'cross_street_name', 'zip_code'],
    how='left'
)

# Ajouter vehicle_type_id_1 et _2
fait_accidents = fait_accidents.merge(
    dim_vehicle_type[['vehicle_type_id', 'vehicle_type']].rename(columns={'vehicle_type_id': 'vehicle_type_id_1'}),
    left_on='VEHICLE TYPE CODE 1',
    right_on='vehicle_type',
    how='left'
).drop('vehicle_type', axis=1)

fait_accidents = fait_accidents.merge(
    dim_vehicle_type[['vehicle_type_id', 'vehicle_type']].rename(columns={'vehicle_type_id': 'vehicle_type_id_2'}),
    left_on='VEHICLE TYPE CODE 2',
    right_on='vehicle_type',
    how='left'
).drop('vehicle_type', axis=1)

# Ajouter factor_id_1 et _2
fait_accidents = fait_accidents.merge(
    dim_factor[['factor_id', 'factor_description']].rename(columns={'factor_id': 'factor_id_1'}),
    left_on='CONTRIBUTING FACTOR VEHICLE 1',
    right_on='factor_description',
    how='left'
).drop('factor_description', axis=1)

fait_accidents = fait_accidents.merge(
    dim_factor[['factor_id', 'factor_description']].rename(columns={'factor_id': 'factor_id_2'}),
    left_on='CONTRIBUTING FACTOR VEHICLE 2',
    right_on='factor_description',
    how='left'
).drop('factor_description', axis=1)

# Calculer nb_vehicles_involved depuis VEHICLES
vehicles_count = vehicles_clean.groupby('COLLISION_ID')['VEHICLE_ID'].nunique().reset_index()
vehicles_count.columns = ['COLLISION_ID', 'nb_vehicles_involved']

fait_accidents = fait_accidents.merge(vehicles_count, on='COLLISION_ID', how='left')
fait_accidents['nb_vehicles_involved'] = fait_accidents['nb_vehicles_involved'].fillna(1).astype(int)

# Calculer total_severity_score
fait_accidents['total_severity_score'] = (
    fait_accidents['NUMBER OF PERSONS KILLED'] * 10 +
    fait_accidents['NUMBER OF PERSONS INJURED'] * 1
)

# Sélectionner colonnes finales
fait_accidents_final = fait_accidents[[
    'COLLISION_ID',
    'date_id',
    'time_id',
    'borough_id',
    'location_id',
    'vehicle_type_id_1',
    'vehicle_type_id_2',
    'factor_id_1',
    'factor_id_2',
    'NUMBER OF PERSONS INJURED',
    'NUMBER OF PERSONS KILLED',
    'NUMBER OF PEDESTRIANS INJURED',
    'NUMBER OF PEDESTRIANS KILLED',
    'NUMBER OF CYCLIST INJURED',
    'NUMBER OF CYCLIST KILLED',
    'NUMBER OF MOTORIST INJURED',
    'NUMBER OF MOTORIST KILLED',
    'nb_vehicles_involved',
    'total_severity_score'
]].rename(columns={
    'COLLISION_ID': 'crash_id',
    'NUMBER OF PERSONS INJURED': 'nb_persons_injured',
    'NUMBER OF PERSONS KILLED': 'nb_persons_killed',
    'NUMBER OF PEDESTRIANS INJURED': 'nb_pedestrians_injured',
    'NUMBER OF PEDESTRIANS KILLED': 'nb_pedestrians_killed',
    'NUMBER OF CYCLIST INJURED': 'nb_cyclists_injured',
    'NUMBER OF CYCLIST KILLED': 'nb_cyclists_killed',
    'NUMBER OF MOTORIST INJURED': 'nb_motorists_injured',
    'NUMBER OF MOTORIST KILLED': 'nb_motorists_killed'
})

# Convertir toutes les colonnes ID en integer
id_cols = [
    'date_id', 'time_id', 'borough_id', 'location_id',
    'vehicle_type_id_1', 'vehicle_type_id_2',
    'factor_id_1', 'factor_id_2',
    'nb_vehicles_involved'
]

for col in id_cols:
    fait_accidents_final[col] = pd.to_numeric(
        fait_accidents_final[col], errors='coerce'
    ).astype('Int64')  # Int64 avec majuscule gère les NaN

print(f"✅ FAIT_ACCIDENTS créé: {len(fait_accidents_final):,} lignes")
print("\n🔍 VÉRIFICATION NULLS FAIT_ACCIDENTS:")
cols_to_check = ['date_id','time_id','borough_id','location_id',
                 'vehicle_type_id_1','factor_id_1']
for col in cols_to_check:
    null_pct = fait_accidents_final[col].isna().sum() / len(fait_accidents_final) * 100
    print(f"  {col:25s} : {null_pct:.1f}% NULL")

    # Vérifier les doublons
print(f"Doublons sur crash_id AVANT: {fait_accidents_final.duplicated(subset='crash_id').sum()}")

# Supprimer les doublons - garder la première occurrence
fait_accidents_final = fait_accidents_final.drop_duplicates(subset='crash_id', keep='first')

print(f"Doublons sur crash_id APRÈS: {fait_accidents_final.duplicated(subset='crash_id').sum()}")
print(f"Lignes finales: {len(fait_accidents_final):,}")


# ============================================================================
# ÉTAPE 11: EXPORT CSV POUR POSTGRESQL
# ============================================================================

# Verify all FKs exist before export
print("\n🔍 FK INTEGRITY CHECK:")
orphan_dates = ~fait_accidents_final['date_id'].isin(dim_date['date_id']) & fait_accidents_final['date_id'].notna()
print(f"  Orphan date_ids: {orphan_dates.sum()}")

orphan_times = ~fait_accidents_final['time_id'].isin(dim_time['time_id']) & fait_accidents_final['time_id'].notna()
print(f"  Orphan time_ids: {orphan_times.sum()}")

# Drop rows with invalid FKs (or set to NULL)
fait_accidents_final.loc[orphan_dates, 'date_id'] = pd.NA
fait_accidents_final.loc[orphan_times, 'time_id'] = pd.NA



print("\n" + "=" * 80)
print("💾 EXPORT CSV NETTOYÉS")
print("=" * 80)

# Export
dim_date.to_csv('DIM_DATE.csv', index=False)
dim_time.to_csv('DIM_TIME.csv', index=False)
dim_borough.to_csv('DIM_BOROUGH.csv', index=False)
dim_location[['location_id', 'on_street_name', 'cross_street_name', 'zip_code', 'latitude', 'longitude', 'location_type']].to_csv('DIM_LOCATION.csv', index=False)
dim_vehicle_type[['vehicle_type_id', 'vehicle_type', 'vehicle_size', 'vehicle_category', 'is_commercial']].to_csv('DIM_VEHICLE_TYPE.csv', index=False)
dim_factor.to_csv('DIM_CONTRIBUTING_FACTOR.csv', index=False)
# Export
fait_accidents_final[['crash_id', 'date_id', 'time_id', 'borough_id', 'location_id',
    'vehicle_type_id_1', 'vehicle_type_id_2', 'factor_id_1', 'factor_id_2',
    'nb_persons_injured', 'nb_persons_killed', 'nb_pedestrians_injured',
    'nb_pedestrians_killed', 'nb_cyclists_injured', 'nb_cyclists_killed',
    'nb_motorists_injured', 'nb_motorists_killed', 'nb_vehicles_involved',
    'total_severity_score']].to_csv('FAIT_ACCIDENTS.csv', index=False)

    
print("\n✅ Fichiers CSV exportés:")
print(f"  - DIM_DATE.csv ({len(dim_date):,} lignes)")
print(f"  - DIM_TIME.csv ({len(dim_time):,} lignes)")
print(f"  - DIM_BOROUGH.csv ({len(dim_borough):,} lignes)")
print(f"  - DIM_LOCATION.csv ({len(dim_location):,} lignes)")
print(f"  - DIM_VEHICLE_TYPE.csv ({len(dim_vehicle_type):,} lignes)")
print(f"  - DIM_CONTRIBUTING_FACTOR.csv ({len(dim_factor):,} lignes)")
print(f"  - FAIT_ACCIDENTS.csv ({len(fait_accidents_final):,} lignes)")

# ============================================================================
# ÉTAPE 12: STATISTIQUES FINALES
# ============================================================================

print("\n" + "=" * 80)
print("📊 STATISTIQUES FINALES")
print("=" * 80)

print(f"""
RÉSUMÉ DU DATAWAREHOUSE:

📅 TEMPOREL:
   - Période couverte: {dim_date['date_full'].min()} → {dim_date['date_full'].max()}
   - Nombre de dates: {len(dim_date):,}
   - Nombre de créneaux horaires: {len(dim_time):,}

🗺️  GÉOGRAPHIQUE:
   - Boroughs: {len(dim_borough):,}
   - Locations uniques: {len(dim_location):,}
   - Taux géolocalisation: {(fait_accidents_final['location_id'].notna().sum() / len(fait_accidents_final) * 100):.1f}%

🚗 VÉHICULES:
   - Types de véhicules: {len(dim_vehicle_type):,}
   - Véhicules totaux impliqués: {fait_accidents_final['nb_vehicles_involved'].sum():,}

⚠️  FACTEURS:
   - Facteurs contributifs: {len(dim_factor):,}
   - Accidents avec facteur identifié: {fait_accidents_final['factor_id_1'].notna().sum():,} ({fait_accidents_final['factor_id_1'].notna().sum() / len(fait_accidents_final) * 100:.1f}%)

🔴 ACCIDENTS (TABLE DE FAITS):
   - Total accidents: {len(fait_accidents_final):,}
   - Total blessés: {fait_accidents_final['nb_persons_injured'].sum():,}
   - Total tués: {fait_accidents_final['nb_persons_killed'].sum():,}
   - Score gravité total: {fait_accidents_final['total_severity_score'].sum():,}

""")

print("=" * 80)
print("✅ ETL TERMINÉ AVEC SUCCÈS!")
print("=" * 80) 