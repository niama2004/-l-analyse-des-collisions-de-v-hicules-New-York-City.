# ============================================================================
# GEOCODING WRAPPER — remplace geocoding.py dans le pipeline auto_update.py
# Logique identique à geocoding.py, avec fix dtype ZIP CODE sur ligne 329
# Output : Motor_Vehicle_Collisions_Crashes_GEOCODED.csv (même fichier)
# ============================================================================

import pandas as pd
import geopandas as gpd
import numpy as np
from shapely.geometry import Point
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("🗺️  GEOCODING REVERSE - BOROUGH & ZIP CODE")
print("=" * 80)

# ============================================================================
# ÉTAPE 2: CHARGEMENT DES DONNÉES
# ============================================================================

print("\n📥 Chargement des données...")

# dtype={'ZIP CODE': object} — force pandas à ne PAS inférer float64
crashes = pd.read_csv(
    'Motor_Vehicle_Collisions_-_Crashes.csv',
    dtype={'ZIP CODE': object},
    low_memory=False
)
print(f"✅ CRASHES chargé: {len(crashes):,} lignes")

print("\nColonnes disponibles:")
print(crashes.columns.tolist())

crashes['BOROUGH'] = crashes['BOROUGH'].str.title()

print(crashes['BOROUGH'].value_counts(dropna=False))
print(crashes['ZIP CODE'].isna().sum())

# ============================================================================
# ÉTAPE 3: FILTRER LIGNES AVEC LAT/LONG MAIS SANS BOROUGH/ZIP
# ============================================================================

print("\n🔍 Identification des lignes à géocoder...")

total_rows   = len(crashes)
has_latlong  = crashes[['LATITUDE', 'LONGITUDE']].notna().all(axis=1).sum()
missing_borough = (crashes['BOROUGH'].isna() | (crashes['BOROUGH'].str.strip() == '')).sum()
missing_zip     = (crashes['ZIP CODE'].isna() | (crashes['ZIP CODE'].astype(str).str.strip().isin(['', 'nan']))).sum()

zip_no_coord = crashes[
    crashes['ZIP CODE'].notna() &
    crashes[['LATITUDE', 'LONGITUDE']].isna().any(axis=1)
].shape[0]
borough_no_coord = crashes[
    crashes['BOROUGH'].notna() &
    crashes[['LATITUDE', 'LONGITUDE']].isna().any(axis=1)
].shape[0]

print(f"\n📊 État initial:")
print(f"  Total lignes: {total_rows:,}")
print(f"  Avec LAT/LONG: {has_latlong:,} ({has_latlong/total_rows*100:.1f}%)")
print(f"  BOROUGH manquant: {missing_borough:,} ({missing_borough/total_rows*100:.1f}%)")
print(f"  ZIP CODE manquant: {missing_zip:,} ({missing_zip/total_rows*100:.1f}%)")
print(f"  ZIP CODE existant but coordonnées absants: {zip_no_coord:,}")
print(f"  BOROUGH CODE existant but coordonnées absants: {borough_no_coord:,}")

to_geocode = crashes[
    (crashes['LATITUDE'].notna()) &
    (crashes['LONGITUDE'].notna()) &
    (crashes['LATITUDE'] != 0) &
    (crashes['LONGITUDE'] != 0) &
    (
        crashes['BOROUGH'].isna() |
        (crashes['BOROUGH'].str.strip() == '') |
        crashes['ZIP CODE'].isna() |
        (crashes['ZIP CODE'].astype(str).str.strip().isin(['', 'nan']))
    )
].copy()

print(f"\n🎯 Lignes à géocoder: {len(to_geocode):,}")

if len(to_geocode) == 0:
    print("✅ Aucune ligne à géocoder!")
    crashes.to_csv('Motor_Vehicle_Collisions_Crashes_GEOCODED.csv', index=False)
    exit()

# ============================================================================
# ÉTAPE 4: CONVERTIR EN GEODATAFRAME
# ============================================================================

print("\n🌍 Conversion en GeoDataFrame...")

geometry = [Point(xy) for xy in zip(to_geocode['LONGITUDE'], to_geocode['LATITUDE'])]
gdf = gpd.GeoDataFrame(to_geocode, geometry=geometry, crs="EPSG:4326")

print(f"✅ GeoDataFrame créé: {len(gdf):,} points")

# ============================================================================
# ÉTAPE 5: CHARGER SHAPEFILES NYC
# ============================================================================

print("\n📂 Chargement des shapefiles...")

try:
    boroughs = gpd.read_file('C:/Users/dell/Desktop/nybb_25d/nybb.shp')
    print(f"✅ Boroughs chargé: {len(boroughs)} boroughs")
    print(f"   Colonnes: {boroughs.columns.tolist()}")

    borough_col = None
    for col in ['boro_name', 'BoroName', 'BORO_NAME', 'name', 'NAME']:
        if col in boroughs.columns:
            borough_col = col
            break

    print(f"   Utilisation colonne: {borough_col}")
    print(f"   Valeurs: {boroughs[borough_col].unique()}")

except Exception as e:
    print(f"❌ Erreur chargement boroughs: {e}")
    boroughs = None

try:
    zipcodes = gpd.read_file('C:/Users/dell/Desktop/Modified Zip Code Tabulation Areas (MODZCTA)/geo_export_7bafd3ae-ea8b-4f7d-98dc-524af927dcf4.shp')
    print(f"\n✅ ZIP codes chargé: {len(zipcodes)} zones")
    print(f"   Colonnes: {zipcodes.columns.tolist()}")

    zip_col = None
    for col in ['MODZCTA', 'modzcta', 'ZIPCODE', 'zipcode', 'ZIP', 'zcta']:
        if col in zipcodes.columns:
            zip_col = col
            break

    print(f"   Utilisation colonne: {zip_col}")

except Exception as e:
    print(f"❌ Erreur chargement ZIP codes: {e}")
    zipcodes = None

# ============================================================================
# ÉTAPE 6: HARMONISER CRS
# ============================================================================

print("\n🔄 Harmonisation CRS...")

if boroughs is not None:
    boroughs = boroughs.to_crs(gdf.crs)
    print(f"✅ Boroughs CRS: {boroughs.crs}")

if zipcodes is not None:
    zipcodes = zipcodes.to_crs(gdf.crs)
    print(f"✅ ZIP codes CRS: {zipcodes.crs}")

# ============================================================================
# ÉTAPE 7: SPATIAL JOIN - BOROUGH
# ============================================================================

if boroughs is not None:
    print("\n🗺️  Spatial Join - BOROUGH...")

    boroughs_simple = boroughs[['geometry', borough_col]].copy()
    boroughs_simple = boroughs_simple.rename(columns={borough_col: 'borough_geocoded'})

    gdf = gpd.sjoin(gdf, boroughs_simple, how="left", predicate="within")

    still_missing = gdf[gdf['borough_geocoded'].isna()]
    if len(still_missing) > 0:
        gdf_missing = gpd.sjoin_nearest(
            still_missing.drop(columns=['borough_geocoded', 'index_right'], errors='ignore'),
            boroughs_simple,
            how="left"
        )
        gdf_missing = gdf_missing[~gdf_missing.index.duplicated(keep='first')]
        gdf.loc[gdf['borough_geocoded'].isna(), 'borough_geocoded'] = gdf_missing['borough_geocoded'].values

    borough_found = gdf['borough_geocoded'].notna().sum()
    print(f"✅ Boroughs trouvés: {borough_found:,} / {len(gdf):,} ({borough_found/len(gdf)*100:.1f}%)")

    gdf['BOROUGH_ORIGINAL'] = gdf['BOROUGH']
    gdf['BOROUGH'] = gdf['BOROUGH'].fillna(gdf['borough_geocoded'])

    filled_borough = (gdf['BOROUGH_ORIGINAL'].isna() & gdf['BOROUGH'].notna()).sum()
    print(f"📝 BOROUGH remplis: {filled_borough:,}")

# ============================================================================
# ÉTAPE 8: SPATIAL JOIN - ZIP CODE
# ============================================================================

if zipcodes is not None:
    print("\n📮 Spatial Join - ZIP CODE...")

    zipcodes_simple = zipcodes[['geometry', zip_col]].copy()
    zipcodes_simple = zipcodes_simple.rename(columns={zip_col: 'zip_geocoded'})

    if 'index_right' in gdf.columns:
        gdf = gdf.drop(columns=['index_right'])

    gdf = gpd.sjoin(gdf, zipcodes_simple, how="left", predicate="within")

    still_missing_zip = gdf[gdf['zip_geocoded'].isna()].copy()
    if len(still_missing_zip) > 0:
        gdf_missing_zip = gpd.sjoin_nearest(
            still_missing_zip.drop(columns=['zip_geocoded', 'index_right'], errors='ignore'),
            zipcodes_simple,
            how="left"
        )
        gdf_missing_zip = gdf_missing_zip[~gdf_missing_zip.index.duplicated(keep='first')]
        gdf.loc[gdf['zip_geocoded'].isna(), 'zip_geocoded'] = gdf_missing_zip['zip_geocoded']

    zip_found = gdf['zip_geocoded'].notna().sum()
    print(f"✅ ZIP codes trouvés: {zip_found:,} / {len(gdf):,} ({zip_found/len(gdf)*100:.1f}%)")

    gdf['ZIP_CODE_ORIGINAL'] = gdf['ZIP CODE']

    # *** FIX *** : convertir zip_geocoded en string propre AVANT le fillna
    # pour éviter le TypeError: Invalid value float64 → object
    gdf['zip_geocoded'] = gdf['zip_geocoded'].apply(
        lambda x: str(int(float(str(x)))) if pd.notna(x) and str(x).strip() not in ('', 'nan') else np.nan
    )
    gdf['ZIP CODE'] = gdf['ZIP CODE'].fillna(gdf['zip_geocoded'])

    filled_zip = (gdf['ZIP_CODE_ORIGINAL'].isna() & gdf['ZIP CODE'].notna()).sum()
    print(f"📝 ZIP CODE remplis: {filled_zip:,}")

# ============================================================================
# ÉTAPE 9: NETTOYER COLONNES TEMPORAIRES
# ============================================================================

print("\n🧹 Nettoyage colonnes temporaires...")

cols_to_drop = [
    'geometry', 'index_right', 'borough_geocoded', 'zip_geocoded',
    'BOROUGH_ORIGINAL', 'ZIP_CODE_ORIGINAL'
]
gdf = gdf.drop(columns=[col for col in cols_to_drop if col in gdf.columns], errors='ignore')
gdf = gdf.loc[:, ~gdf.columns.duplicated()]

print(f"✅ Colonnes nettoyées: {len(gdf.columns)} colonnes restantes")

# ============================================================================
# ÉTAPE 10: FUSIONNER AVEC DATASET ORIGINAL
# ============================================================================

print("\n🔄 Fusion avec dataset original...")

geocoded_indices = to_geocode.index

# *** FIX *** : forcer object dtype sur crashes avant l'assignation
crashes['BOROUGH'] = crashes['BOROUGH'].astype(object)
crashes['ZIP CODE'] = crashes['ZIP CODE'].astype(object)

crashes.loc[geocoded_indices, 'BOROUGH'] = gdf.loc[geocoded_indices, 'BOROUGH'].values
crashes.loc[geocoded_indices, 'ZIP CODE'] = gdf.loc[geocoded_indices, 'ZIP CODE'].values

print(f"✅ Dataset original mis à jour")

# ============================================================================
# ÉTAPE 11: STATISTIQUES FINALES
# ============================================================================

print("\n" + "=" * 80)
print("📊 STATISTIQUES FINALES")
print("=" * 80)

missing_borough_after = crashes['BOROUGH'].isna().sum()
missing_zip_after     = crashes['ZIP CODE'].isna().sum()

print(f"""
AVANT GEOCODING:
  BOROUGH manquant: {missing_borough:,} ({missing_borough/total_rows*100:.1f}%)
  ZIP CODE manquant: {missing_zip:,} ({missing_zip/total_rows*100:.1f}%)

APRÈS GEOCODING:
  BOROUGH manquant: {missing_borough_after:,} ({missing_borough_after/total_rows*100:.1f}%)
  ZIP CODE manquant: {missing_zip_after:,} ({missing_zip_after/total_rows*100:.1f}%)

AMÉLIORATION:
  BOROUGH récupérés: {missing_borough - missing_borough_after:,}
  ZIP CODE récupérés: {missing_zip - missing_zip_after:,}

TAUX DE COMPLÉTUDE:
  BOROUGH: {(1 - missing_borough_after/total_rows)*100:.1f}%
  ZIP CODE: {(1 - missing_zip_after/total_rows)*100:.1f}%
""")

print("\nDistribution BOROUGH après geocoding:")
print(crashes['BOROUGH'].value_counts(dropna=False))

# ============================================================================
# ÉTAPE 12: EXPORT RÉSULTAT
# ============================================================================

print("\n💾 Export dataset nettoyé...")

crashes.to_csv('Motor_Vehicle_Collisions_Crashes_GEOCODED.csv', index=False)

print("✅ Fichier exporté: Motor_Vehicle_Collisions_Crashes_GEOCODED.csv")

print("\n" + "=" * 80)
print("✅ GEOCODING TERMINÉ AVEC SUCCÈS!")
print("=" * 80)

# ============================================================================
# ÉTAPE 13: VALIDATION
# ============================================================================

print("\n🔍 Validation échantillon...")

sample = crashes[
    (crashes.index.isin(geocoded_indices)) &
    (crashes['BOROUGH'].notna())
].head(10)

sample2 = crashes[
    (crashes.index.isin(geocoded_indices)) &
    (crashes['BOROUGH'].isna())
].head(10)

if len(sample) > 0:
    print("\nExemples de lignes géocodées:")
    print(sample[['COLLISION_ID', 'LATITUDE', 'LONGITUDE', 'BOROUGH', 'ZIP CODE']])
else:
    print("Aucun exemple à afficher")

if len(sample2) > 0:
    print("\nExemples de lignes géocodées but didn't work:")
    print(sample2[['COLLISION_ID', 'LATITUDE', 'LONGITUDE', 'BOROUGH', 'ZIP CODE']])
else:
    print("Aucun exemple à afficher")

print("\n" + "=" * 80)