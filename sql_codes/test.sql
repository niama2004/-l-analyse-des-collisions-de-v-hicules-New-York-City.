/*SELECT COUNT(*) FROM vw_kpi_by_hour;*/
/*SELECT hour, nb_accidents 
FROM vw_kpi_by_hour 
ORDER BY hour;*/
SELECT t.hour, COUNT(f.crash_id) AS nb_accidents
FROM FAIT_ACCIDENTS f
JOIN DIM_TIME t ON f.time_id = t.time_id
GROUP BY t.hour
ORDER BY t.hour;