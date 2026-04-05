-- ============================================================================
-- PROJET SID — NYC Motor Vehicle Collisions
-- SCRIPT FINAL SEMAINE 3 : Toutes les vues Power BI
-- PostgreSQL compatible
-- 30 vues organisées en 8 blocs thématiques
-- ============================================================================
-- ORDRE D'EXÉCUTION : exécuter ce script entier dans pgAdmin Query Tool
-- sur la base : nyc_crashes_analysis
-- ============================================================================


-- ============================================================================
-- BLOC 1 : TEMPOREL — ÉVOLUTION ANNUELLE / MENSUELLE / JOURNALIÈRE
-- ============================================================================

-- 1.1 Évolution annuelle complète avec taux mortalité et Vision Zero
CREATE OR REPLACE VIEW vw_kpi_yearly AS
SELECT
    d.year,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.year
ORDER BY d.year;


-- 1.2 Évolution mensuelle détaillée (année × mois — pour drill-down Power BI)
CREATE OR REPLACE VIEW vw_kpi_monthly AS
SELECT
    d.year,
    d.month,
    d.month_name,
    d.season,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.year, d.month, d.month_name, d.season
ORDER BY d.year, d.month;


-- 1.3 Agrégation par mois (tous ans confondus) — pour saisonnalité
CREATE OR REPLACE VIEW vw_kpi_month_agg AS
SELECT
    d.month,
    d.month_name,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.month, d.month_name
ORDER BY d.month;


-- 1.4 Évolution journalière (pour time series Power BI)
CREATE OR REPLACE VIEW vw_kpi_daily AS
SELECT
    d.date_full,
    d.year,
    d.month,
    d.month_name,
    d.day_name,
    d.day_of_week,
    d.is_weekend,
    d.is_holiday,
    d.season,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.date_full, d.year, d.month, d.month_name,
         d.day_name, d.day_of_week, d.is_weekend, d.is_holiday, d.season
ORDER BY d.date_full;


-- ============================================================================
-- BLOC 2 : TEMPOREL — HEURES, JOURS, SAISONS, CONTEXTE
-- ============================================================================

-- 2.1 Distribution par heure de la journée
CREATE OR REPLACE VIEW vw_kpi_by_hour AS
SELECT
    t.hour,
    t.time_period,
    t.is_rush_hour,
    t.is_daylight,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total
FROM FAIT_ACCIDENTS f
JOIN DIM_TIME t ON f.time_id = t.time_id
GROUP BY t.hour, t.time_period, t.is_rush_hour, t.is_daylight
ORDER BY t.hour;


-- 2.2 Distribution par jour de la semaine
CREATE OR REPLACE VIEW vw_kpi_by_weekday AS
SELECT
    d.day_of_week,
    d.day_name,
    d.is_weekend,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.day_of_week, d.day_name, d.is_weekend
ORDER BY d.day_of_week;


-- 2.3 Heatmap heure × jour de semaine (Matrix Power BI)
CREATE OR REPLACE VIEW vw_kpi_heatmap_hour_weekday AS
SELECT
    d.day_of_week,
    d.day_name,
    d.is_weekend,
    t.hour,
    t.time_period,
    t.is_rush_hour,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
JOIN DIM_TIME t ON f.time_id = t.time_id
GROUP BY d.day_of_week, d.day_name, d.is_weekend,
         t.hour, t.time_period, t.is_rush_hour
ORDER BY d.day_of_week, t.hour;


-- 2.4 Weekend vs Semaine vs Jours fériés
CREATE OR REPLACE VIEW vw_kpi_time_context AS
SELECT
    d.is_weekend,
    d.is_holiday,
    d.season,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.is_weekend, d.is_holiday, d.season
ORDER BY nb_accidents DESC;


-- 2.5 Saisons (agrégé)
CREATE OR REPLACE VIEW vw_kpi_by_season AS
SELECT
    d.season,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
GROUP BY d.season
ORDER BY nb_accidents DESC;


-- ============================================================================
-- BLOC 3 : GÉOGRAPHIQUE — BOROUGHS ET ZIP CODES
-- ============================================================================

-- 3.1 KPIs complets par Borough (normalisés par population et superficie)
CREATE OR REPLACE VIEW vw_kpi_by_borough AS
SELECT
    b.borough_name,
    b.population,
    b.area_sq_miles,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_injured)                                   AS pedestrians_injured,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_injured)                                      AS cyclists_injured,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_injured)                                     AS motorists_injured,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / NULLIF(b.population, 0) * 100000, 2)                    AS accidents_per_100k_pop,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(b.population, 0) * 100000, 4)                    AS fatalities_per_100k_pop,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / NULLIF(b.area_sq_miles, 0), 2)                          AS accidents_per_sq_mile,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_BOROUGH b ON f.borough_id = b.borough_id
WHERE b.borough_name != 'UNKNOWN'
GROUP BY b.borough_name, b.population, b.area_sq_miles
ORDER BY nb_accidents DESC;


-- 3.2 Distribution par ZIP Code
CREATE OR REPLACE VIEW vw_kpi_by_zipcode AS
SELECT
    l.zip_code,
    b.borough_name,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_LOCATION l ON f.location_id = l.location_id
JOIN DIM_BOROUGH  b ON f.borough_id  = b.borough_id
WHERE l.zip_code IS NOT NULL
  AND l.zip_code NOT IN ('00000', '')
GROUP BY l.zip_code, b.borough_name
ORDER BY nb_accidents DESC;


-- 3.3 Corrélation type de lieu × gravité (Intersection vs Street vs Off-street)
CREATE OR REPLACE VIEW vw_kpi_location_type_severity AS
SELECT
    l.location_type,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total
FROM FAIT_ACCIDENTS f
JOIN DIM_LOCATION l ON f.location_id = l.location_id
GROUP BY l.location_type
ORDER BY fatality_rate_per_1000 DESC;


-- 3.4 Top 20 intersections les plus dangereuses
CREATE OR REPLACE VIEW vw_top20_dangerous_locations AS
SELECT
    l.on_street_name,
    l.cross_street_name,
    l.zip_code,
    l.latitude,
    l.longitude,
    b.borough_name,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.total_severity_score)                                     AS total_severity,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_LOCATION l ON f.location_id = l.location_id
JOIN DIM_BOROUGH  b ON f.borough_id  = b.borough_id
WHERE l.on_street_name    IS NOT NULL AND l.on_street_name    != ''
  AND l.cross_street_name IS NOT NULL AND l.cross_street_name != ''
GROUP BY l.on_street_name, l.cross_street_name,
         l.zip_code, l.latitude, l.longitude, b.borough_name
HAVING COUNT(f.crash_id) >= 10
ORDER BY total_severity DESC
LIMIT 20;


-- 3.5 Carte GPS accidents individuels (Bubble Map Power BI)
-- Filtrer par année dans Power BI pour éviter la surcharge
CREATE OR REPLACE VIEW vw_map_accidents AS
SELECT
    f.crash_id,
    l.latitude,
    l.longitude,
    b.borough_name,
    l.zip_code,
    d.year,
    d.month,
    d.season,
    t.hour,
    t.is_rush_hour,
    f.nb_persons_injured,
    f.nb_persons_killed,
    f.total_severity_score,
    CASE
        WHEN f.nb_persons_killed  > 0 THEN 'Fatal'
        WHEN f.nb_persons_injured > 0 THEN 'Injury'
        ELSE 'Property Only'
    END                                                             AS severity_class
FROM FAIT_ACCIDENTS f
JOIN DIM_LOCATION l ON f.location_id = l.location_id
JOIN DIM_BOROUGH  b ON f.borough_id  = b.borough_id
JOIN DIM_DATE     d ON f.date_id     = d.date_id
JOIN DIM_TIME     t ON f.time_id     = t.time_id
WHERE l.latitude  IS NOT NULL
  AND l.longitude IS NOT NULL;


-- ============================================================================
-- BLOC 4 : CARTE CHOROPLÈTHE GEOJSON
-- Borough et ZIP Code — pour Custom Shape Map Power BI
-- IMPORTANT : borough_name doit matcher EXACTEMENT le GeoJSON
-- GeoJSON boroughs : "Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"
-- GeoJSON ZIP      : champ "modzcta" (ex: "10001")
-- ============================================================================

-- 4.1 Carte Borough (INITCAP pour matcher GeoJSON)
CREATE OR REPLACE VIEW vw_map_borough AS
SELECT
    INITCAP(b.borough_name)                                         AS borough_name,
    b.population,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / NULLIF(b.population, 0) * 100000, 2)                    AS accidents_per_100k,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(b.population, 0) * 100000, 4)                    AS fatalities_per_100k,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_BOROUGH b ON f.borough_id = b.borough_id
WHERE b.borough_name != 'UNKNOWN'
GROUP BY b.borough_name, b.population;


-- 4.2 Carte ZIP Code (pour Shape Map MODZCTA GeoJSON)
CREATE OR REPLACE VIEW vw_map_zipcode AS
SELECT
    l.zip_code,
    INITCAP(b.borough_name)                                         AS borough_name,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_LOCATION l ON f.location_id = l.location_id
JOIN DIM_BOROUGH  b ON f.borough_id  = b.borough_id
WHERE l.zip_code IS NOT NULL
  AND l.zip_code NOT IN ('00000', '')
GROUP BY l.zip_code, b.borough_name;


-- ============================================================================
-- BLOC 5 : FACTEURS CONTRIBUTIFS
-- ============================================================================

-- 5.1 Top facteurs par volume d'accidents
CREATE OR REPLACE VIEW vw_kpi_by_factor AS
SELECT
    cf.factor_description,
    cf.factor_category,
    cf.severity_level,
    cf.is_preventable,
    CASE WHEN cf.is_preventable THEN 'Evitable' ELSE 'Non evitable' END AS preventabilite,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
GROUP BY cf.factor_description, cf.factor_category,
         cf.severity_level, cf.is_preventable
ORDER BY nb_accidents DESC;


-- 5.2 KPIs par catégorie de facteur (camembert + % évitables)
CREATE OR REPLACE VIEW vw_kpi_by_factor_category AS
SELECT
    cf.factor_category,
    cf.is_preventable,
    CASE WHEN cf.is_preventable THEN 'Evitable' ELSE 'Non evitable' END AS preventabilite,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
GROUP BY cf.factor_category, cf.is_preventable
ORDER BY nb_accidents DESC;


-- 5.3 Nombre de véhicules impliqués × gravité (corrélation)
CREATE OR REPLACE VIEW vw_kpi_vehicles_involved_severity AS
SELECT
    f.nb_vehicles_involved,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(AVG(f.nb_persons_injured), 3)                             AS avg_injured_per_crash,
    ROUND(AVG(f.nb_persons_killed), 5)                              AS avg_killed_per_crash,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
WHERE f.nb_vehicles_involved BETWEEN 1 AND 10
GROUP BY f.nb_vehicles_involved
ORDER BY f.nb_vehicles_involved;


-- 5.4 Facteurs × Borough (quels facteurs dominent par arrondissement)
CREATE OR REPLACE VIEW vw_kpi_factor_by_borough AS
SELECT
    b.borough_name,
    cf.factor_category,
    cf.severity_level,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER (PARTITION BY b.borough_name) * 100, 2)
                                                                    AS pct_within_borough
FROM FAIT_ACCIDENTS f
JOIN DIM_BOROUGH             b  ON f.borough_id  = b.borough_id
JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
WHERE b.borough_name != 'UNKNOWN'
GROUP BY b.borough_name, cf.factor_category, cf.severity_level
ORDER BY b.borough_name, nb_accidents DESC;


-- ============================================================================
-- BLOC 6 : VÉHICULES & VICTIMES
-- ============================================================================

-- 6.1 KPIs complets par type de véhicule
CREATE OR REPLACE VIEW vw_kpi_by_vehicle_type AS
SELECT
    vt.vehicle_type,
    vt.vehicle_category,
    vt.is_commercial,
    CASE WHEN vt.is_commercial THEN 'Commercial' ELSE 'Particulier' END AS usage,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_injured)                                   AS pedestrians_injured,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_injured)                                      AS cyclists_injured,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_injured)                                     AS motorists_injured,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_VEHICLE_TYPE vt ON f.vehicle_type_id_1 = vt.vehicle_type_id
WHERE vt.vehicle_type != 'UNKNOWN'
GROUP BY vt.vehicle_type, vt.vehicle_category, vt.is_commercial
ORDER BY nb_accidents DESC;


-- 6.2 KPIs par catégorie de véhicule
CREATE OR REPLACE VIEW vw_kpi_by_vehicle_category AS
SELECT
    vt.vehicle_category,
    vt.is_commercial,
    CASE WHEN vt.is_commercial THEN 'Commercial' ELSE 'Particulier' END AS usage,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(COUNT(f.crash_id)::NUMERIC
          / SUM(COUNT(f.crash_id)) OVER () * 100, 2)                AS pct_of_total,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_VEHICLE_TYPE vt ON f.vehicle_type_id_1 = vt.vehicle_type_id
GROUP BY vt.vehicle_category, vt.is_commercial
ORDER BY nb_accidents DESC;


-- 6.3 Véhicules commerciaux : contribution spécifique
CREATE OR REPLACE VIEW vw_kpi_commercial_vehicles AS
SELECT
    vt.vehicle_type,
    vt.vehicle_category,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_VEHICLE_TYPE vt ON f.vehicle_type_id_1 = vt.vehicle_type_id
WHERE vt.is_commercial = TRUE
GROUP BY vt.vehicle_type, vt.vehicle_category
ORDER BY nb_accidents DESC;


-- 6.4 Qui sont les plus tués / blessés ? (Pedestrians vs Cyclists vs Motorists)
CREATE OR REPLACE VIEW vw_kpi_victim_type AS
SELECT 'Pedestrian'                                                 AS victim_type,
    SUM(nb_pedestrians_injured)                                     AS total_injured,
    SUM(nb_pedestrians_killed)                                      AS total_killed,
    ROUND(SUM(nb_pedestrians_killed)::NUMERIC
          / NULLIF(SUM(nb_pedestrians_injured + nb_pedestrians_killed), 0) * 100, 2)
                                                                    AS fatality_pct
FROM FAIT_ACCIDENTS
UNION ALL
SELECT 'Cyclist',
    SUM(nb_cyclists_injured), SUM(nb_cyclists_killed),
    ROUND(SUM(nb_cyclists_killed)::NUMERIC
          / NULLIF(SUM(nb_cyclists_injured + nb_cyclists_killed), 0) * 100, 2)
FROM FAIT_ACCIDENTS
UNION ALL
SELECT 'Motorist',
    SUM(nb_motorists_injured), SUM(nb_motorists_killed),
    ROUND(SUM(nb_motorists_killed)::NUMERIC
          / NULLIF(SUM(nb_motorists_injured + nb_motorists_killed), 0) * 100, 2)
FROM FAIT_ACCIDENTS
ORDER BY total_killed DESC;


-- 6.5 Quel véhicule tue le plus de piétons / cyclistes / motoristes ?
CREATE OR REPLACE VIEW vw_kpi_vehicle_vs_victim AS
SELECT
    vt.vehicle_category,
    vt.vehicle_type,
    CASE WHEN vt.is_commercial THEN 'Commercial' ELSE 'Particulier' END AS usage,
    COUNT(f.crash_id)                                               AS nb_accidents,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    SUM(f.nb_pedestrians_injured)                                   AS pedestrians_injured,
    SUM(f.nb_cyclists_injured)                                      AS cyclists_injured,
    SUM(f.nb_motorists_injured)                                     AS motorists_injured,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_VEHICLE_TYPE vt ON f.vehicle_type_id_1 = vt.vehicle_type_id
WHERE vt.vehicle_type != 'UNKNOWN'
GROUP BY vt.vehicle_category, vt.vehicle_type, vt.is_commercial
ORDER BY pedestrians_killed DESC;


-- ============================================================================
-- BLOC 7 : ACCIDENTS GRAVES (fatals uniquement — nb_persons_killed > 0)
-- Permet comparaison : accidents en général vs accidents graves
-- ============================================================================

-- 7.1 Accidents graves par heure
CREATE OR REPLACE VIEW vw_kpi_severe_by_hour AS
SELECT
    t.hour,
    t.time_period,
    t.is_rush_hour,
    t.is_daylight,
    COUNT(f.crash_id)                                               AS nb_fatal_crashes,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_persons_injured)                                       AS total_injured,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_TIME t ON f.time_id = t.time_id
WHERE f.nb_persons_killed > 0
GROUP BY t.hour, t.time_period, t.is_rush_hour, t.is_daylight
ORDER BY t.hour;


-- 7.2 Accidents graves par borough
CREATE OR REPLACE VIEW vw_kpi_severe_by_borough AS
SELECT
    INITCAP(b.borough_name)                                         AS borough_name,
    b.population,
    COUNT(f.crash_id)                                               AS nb_fatal_crashes,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(b.population, 0) * 100000, 4)                    AS fatalities_per_100k
FROM FAIT_ACCIDENTS f
JOIN DIM_BOROUGH b ON f.borough_id = b.borough_id
WHERE f.nb_persons_killed > 0
  AND b.borough_name != 'UNKNOWN'
GROUP BY b.borough_name, b.population
ORDER BY total_killed DESC;


-- 7.3 Accidents graves × contexte temporel (saison / weekend / holiday)
CREATE OR REPLACE VIEW vw_kpi_severe_by_time_context AS
SELECT
    d.season,
    d.is_weekend,
    d.is_holiday,
    d.day_name,
    COUNT(f.crash_id)                                               AS nb_fatal_crashes,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_DATE d ON f.date_id = d.date_id
WHERE f.nb_persons_killed > 0
GROUP BY d.season, d.is_weekend, d.is_holiday, d.day_name
ORDER BY total_killed DESC;


-- 7.4 Accidents graves × facteur contributif
CREATE OR REPLACE VIEW vw_kpi_severe_by_factor AS
SELECT
    cf.factor_description,
    cf.factor_category,
    cf.severity_level,
    cf.is_preventable,
    COUNT(f.crash_id)                                               AS nb_fatal_crashes,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    ROUND(SUM(f.nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(f.crash_id), 0) * 1000, 4)                 AS fatality_rate_per_1000
FROM FAIT_ACCIDENTS f
JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
WHERE f.nb_persons_killed > 0
GROUP BY cf.factor_description, cf.factor_category,
         cf.severity_level, cf.is_preventable
ORDER BY total_killed DESC;


-- 7.5 Accidents graves × type de véhicule
CREATE OR REPLACE VIEW vw_kpi_severe_by_vehicle AS
SELECT
    vt.vehicle_category,
    vt.vehicle_type,
    CASE WHEN vt.is_commercial THEN 'Commercial' ELSE 'Particulier' END AS usage,
    COUNT(f.crash_id)                                               AS nb_fatal_crashes,
    SUM(f.nb_persons_killed)                                        AS total_killed,
    SUM(f.nb_pedestrians_killed)                                    AS pedestrians_killed,
    SUM(f.nb_cyclists_killed)                                       AS cyclists_killed,
    SUM(f.nb_motorists_killed)                                      AS motorists_killed,
    ROUND(AVG(f.total_severity_score), 2)                           AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_VEHICLE_TYPE vt ON f.vehicle_type_id_1 = vt.vehicle_type_id
WHERE f.nb_persons_killed > 0
  AND vt.vehicle_type != 'UNKNOWN'
GROUP BY vt.vehicle_category, vt.vehicle_type, vt.is_commercial
ORDER BY total_killed DESC;


-- ============================================================================
-- BLOC 8 : KPIs GLOBAUX (Cards Power BI — visibles sur toutes les pages)
-- ============================================================================

CREATE OR REPLACE VIEW vw_kpi_global AS
SELECT
    COUNT(crash_id)                                                 AS total_accidents,
    SUM(nb_persons_injured)                                         AS total_injured,
    SUM(nb_persons_killed)                                          AS total_killed,
    SUM(nb_pedestrians_killed)                                      AS total_pedestrians_killed,
    SUM(nb_cyclists_killed)                                         AS total_cyclists_killed,
    SUM(nb_motorists_killed)                                        AS total_motorists_killed,
    ROUND(AVG(total_severity_score), 2)                             AS avg_severity_score,
    ROUND(SUM(nb_persons_killed)::NUMERIC
          / NULLIF(COUNT(crash_id), 0) * 1000, 4)                   AS global_fatality_rate_per_1000,
    ROUND(AVG(nb_vehicles_involved), 2)                             AS avg_vehicles_per_crash,
    SUM(nb_vehicles_involved)                                       AS total_vehicles_involved
FROM FAIT_ACCIDENTS;


