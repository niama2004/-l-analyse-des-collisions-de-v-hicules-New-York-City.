-- ============================================================================
-- SECTION B : RÉÉCRITURE DES VUES COMPLEXES EN CTE
-- Objectif : meilleure lisibilité + optimisation par le planificateur PostgreSQL
-- ============================================================================

-- ----------------------------------------------------------------------------
-- B1 — Vue accidents graves par borough (CTE version)
-- Avant : sous-requête imbriquée — Après : CTE claire et optimisée
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_severe_by_borough_v2 AS
WITH
-- CTE 1 : compter les accidents fatals par borough
fatal_by_borough AS (
    SELECT
        f.borough_id,
        COUNT(f.crash_id)                   AS nb_fatal_crashes,
        SUM(f.nb_persons_killed)            AS total_killed,
        SUM(f.nb_pedestrians_killed)        AS pedestrians_killed,
        SUM(f.nb_cyclists_killed)           AS cyclists_killed,
        SUM(f.nb_motorists_killed)          AS motorists_killed,
        ROUND(AVG(f.total_severity_score), 2) AS avg_severity
    FROM FAIT_ACCIDENTS f
    WHERE f.nb_persons_killed > 0
    GROUP BY f.borough_id
),
-- CTE 2 : joindre avec les infos borough
borough_info AS (
    SELECT
        b.borough_id,
        INITCAP(b.borough_name)             AS borough_name,
        b.population
    FROM DIM_BOROUGH b
    WHERE b.borough_name != 'UNKNOWN'
)
SELECT
    bi.borough_name,
    bi.population,
    fb.nb_fatal_crashes,
    fb.total_killed,
    fb.pedestrians_killed,
    fb.cyclists_killed,
    fb.motorists_killed,
    fb.avg_severity,
    ROUND(fb.total_killed::NUMERIC
          / NULLIF(bi.population, 0) * 100000, 4) AS fatalities_per_100k
FROM fatal_by_borough fb
JOIN borough_info bi ON fb.borough_id = bi.borough_id
ORDER BY fb.total_killed DESC;


-- ----------------------------------------------------------------------------
-- B2 — Vue Top 20 intersections dangereuses (CTE version)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_top20_dangerous_locations_v2 AS
WITH
-- CTE 1 : agréger les accidents par location
accidents_par_location AS (
    SELECT
        f.location_id,
        f.borough_id,
        COUNT(f.crash_id)                       AS nb_accidents,
        SUM(f.nb_persons_killed)                AS total_killed,
        SUM(f.nb_persons_injured)               AS total_injured,
        SUM(f.nb_pedestrians_killed)            AS pedestrians_killed,
        SUM(f.nb_cyclists_killed)               AS cyclists_killed,
        SUM(f.total_severity_score)             AS total_severity,
        ROUND(AVG(f.total_severity_score), 2)   AS avg_severity
    FROM FAIT_ACCIDENTS f
    GROUP BY f.location_id, f.borough_id
    HAVING COUNT(f.crash_id) >= 10
),
-- CTE 2 : infos de localisation
location_info AS (
    SELECT
        l.location_id,
        l.on_street_name,
        l.cross_street_name,
        l.zip_code,
        l.latitude,
        l.longitude
    FROM DIM_LOCATION l
    WHERE l.on_street_name    IS NOT NULL AND l.on_street_name    != ''
      AND l.cross_street_name IS NOT NULL AND l.cross_street_name != ''
)
SELECT
    li.on_street_name,
    li.cross_street_name,
    li.zip_code,
    li.latitude,
    li.longitude,
    INITCAP(b.borough_name)                     AS borough_name,
    al.nb_accidents,
    al.total_killed,
    al.total_injured,
    al.pedestrians_killed,
    al.cyclists_killed,
    al.total_severity,
    al.avg_severity
FROM accidents_par_location al
JOIN location_info  li ON al.location_id = li.location_id
JOIN DIM_BOROUGH     b ON al.borough_id  = b.borough_id
ORDER BY al.total_severity DESC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- B3 — Vue facteurs × borough (CTE version avec % dans borough)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_factor_by_borough_v2 AS
WITH
-- CTE 1 : total accidents par borough (pour calcul %)
total_par_borough AS (
    SELECT
        borough_id,
        COUNT(crash_id) AS total_accidents_borough
    FROM FAIT_ACCIDENTS
    GROUP BY borough_id
),
-- CTE 2 : accidents par borough × catégorie facteur
accidents_par_factor_borough AS (
    SELECT
        f.borough_id,
        cf.factor_category,
        cf.severity_level,
        COUNT(f.crash_id)                       AS nb_accidents,
        SUM(f.nb_persons_killed)                AS total_killed,
        ROUND(AVG(f.total_severity_score), 2)   AS avg_severity
    FROM FAIT_ACCIDENTS f
    JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
    GROUP BY f.borough_id, cf.factor_category, cf.severity_level
)
SELECT
    INITCAP(b.borough_name)                     AS borough_name,
    af.factor_category,
    af.severity_level,
    af.nb_accidents,
    af.total_killed,
    af.avg_severity,
    ROUND(af.nb_accidents::NUMERIC
          / NULLIF(tb.total_accidents_borough, 0) * 100, 2) AS pct_within_borough
FROM accidents_par_factor_borough af
JOIN total_par_borough tb ON af.borough_id = tb.borough_id
JOIN DIM_BOROUGH        b ON af.borough_id = b.borough_id
WHERE b.borough_name != 'UNKNOWN'
ORDER BY b.borough_name, af.nb_accidents DESC;


-- ----------------------------------------------------------------------------
-- B4 — KPI global annuel avec comparaison Vision Zero (CTE version)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_kpi_yearly_vision_zero AS
WITH
-- CTE 1 : stats annuelles brutes
stats_annuelles AS (
    SELECT
        d.year,
        COUNT(f.crash_id)               AS nb_accidents,
        SUM(f.nb_persons_killed)        AS total_killed,
        SUM(f.nb_persons_injured)       AS total_injured,
        ROUND(AVG(f.total_severity_score), 2) AS avg_severity,
        ROUND(SUM(f.nb_persons_killed)::NUMERIC
              / NULLIF(COUNT(f.crash_id), 0) * 1000, 4) AS fatality_rate
    FROM FAIT_ACCIDENTS f
    JOIN DIM_DATE d ON f.date_id = d.date_id
    GROUP BY d.year
),
-- CTE 2 : valeur de référence Vision Zero (année 2014)
reference_2014 AS (
    SELECT nb_accidents AS ref_accidents,
           total_killed AS ref_killed,
           fatality_rate AS ref_fatality_rate
    FROM stats_annuelles
    WHERE year = 2014
)
SELECT
    sa.year,
    sa.nb_accidents,
    sa.total_killed,
    sa.total_injured,
    sa.avg_severity,
    sa.fatality_rate,
    -- % évolution vs 2014 (lancement Vision Zero)
    ROUND((sa.nb_accidents - r.ref_accidents)::NUMERIC
          / NULLIF(r.ref_accidents, 0) * 100, 1) AS pct_change_vs_2014_accidents,
    ROUND((sa.total_killed - r.ref_killed)::NUMERIC
          / NULLIF(r.ref_killed, 0) * 100, 1)    AS pct_change_vs_2014_killed,
    ROUND((sa.fatality_rate - r.ref_fatality_rate)::NUMERIC
          / NULLIF(r.ref_fatality_rate, 0) * 100, 1) AS pct_change_vs_2014_rate,
    -- Flag Vision Zero : amélioration ou dégradation
    CASE
        WHEN sa.fatality_rate < r.ref_fatality_rate THEN 'Amélioration'
        WHEN sa.fatality_rate > r.ref_fatality_rate THEN 'Dégradation'
        ELSE 'Stable'
    END AS vision_zero_status
FROM stats_annuelles sa
CROSS JOIN reference_2014 r
ORDER BY sa.year;
