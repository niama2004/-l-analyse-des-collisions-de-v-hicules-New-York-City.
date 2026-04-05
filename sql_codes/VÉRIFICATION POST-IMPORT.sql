-- -------------------------------------------------------------
-- 5. VÉRIFICATION POST-IMPORT
-- -------------------------------------------------------------
-- Vérifiez que les lignes ont bien été importées:



SELECT 'DIM_DATE'                AS table_name, COUNT(*) AS nb_lignes FROM DIM_DATE
UNION ALL SELECT 'DIM_TIME',                COUNT(*) FROM DIM_TIME
UNION ALL SELECT 'DIM_BOROUGH',             COUNT(*) FROM DIM_BOROUGH
UNION ALL SELECT 'DIM_LOCATION',            COUNT(*) FROM DIM_LOCATION
UNION ALL SELECT 'DIM_CONTRIBUTING_FACTOR', COUNT(*) FROM DIM_CONTRIBUTING_FACTOR
UNION ALL SELECT 'DIM_VEHICLE_TYPE',        COUNT(*) FROM DIM_VEHICLE_TYPE
UNION ALL SELECT 'FAIT_ACCIDENTS',          COUNT(*) FROM FAIT_ACCIDENTS
ORDER BY table_name;