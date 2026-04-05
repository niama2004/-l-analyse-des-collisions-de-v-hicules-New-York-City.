-- ============================================================================
-- SECTION C : EXPLAIN ANALYZE — AUDIT DES PERFORMANCES
-- Objectif : mesurer le gain avant/après indexation
-- Décommenter et exécuter une requête à la fois dans pgAdmin
-- ============================================================================

-- ----------------------------------------------------------------------------
-- C1 — Test performance : requête la plus lourde (4 tables jointes)
-- ----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT
    b.borough_name,
    cf.factor_category,
    t.hour,
    COUNT(f.crash_id)               AS nb_accidents,
    SUM(f.nb_persons_killed)        AS total_killed,
    ROUND(AVG(f.total_severity_score), 2) AS avg_severity
FROM FAIT_ACCIDENTS f
JOIN DIM_BOROUGH             b  ON f.borough_id  = b.borough_id
JOIN DIM_CONTRIBUTING_FACTOR cf ON f.factor_id_1 = cf.factor_id
JOIN DIM_TIME                t  ON f.time_id     = t.time_id
JOIN DIM_DATE                d  ON f.date_id     = d.date_id
WHERE b.borough_name != 'UNKNOWN'
  AND d.year = 2022
GROUP BY b.borough_name, cf.factor_category, t.hour
ORDER BY nb_accidents DESC;
-- Chercher dans le résultat : "Seq Scan" → mauvais, "Index Scan" → bon
-- Comparer "Planning Time" et "Execution Time" avant/après index


-- ----------------------------------------------------------------------------
-- C2 — Test performance : vue accidents graves (WHERE nb_persons_killed > 0)
-- ----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT * FROM vw_severe_by_borough_v2;
-- Execution Time attendue après index : < 500ms


-- ----------------------------------------------------------------------------
-- C3 — Test performance : vue heatmap (3 tables jointes)
-- ----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT * FROM vw_kpi_heatmap_hour_weekday;
-- Attendu : 168 lignes, Execution Time < 2s





