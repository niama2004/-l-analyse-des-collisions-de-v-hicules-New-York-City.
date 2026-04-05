-- ============================================
-- TABLES DE DIMENSIONS
-- ============================================

-- =============================================================
-- PROJET SID - NYC Vehicle Accidents
-- Script SQL : Création des tables PostgreSQL
-- =============================================================
-- ORDRE D'EXÉCUTION OBLIGATOIRE:
--   1. Créer la base (une seule fois)
--   2. Ce script crée toutes les tables (dimensions D'ABORD, fait ENSUITE)
--   3. Importer les CSV 
-- =============================================================

-- -------------------------------------------------------------
-- 0. CRÉER LA BASE (à exécuter UNE SEULE FOIS dans psql ou pgAdmin)
-- -------------------------------------------------------------
-- CREATE DATABASE sid_nyc_accidents;
-- \c sid_nyc_accidents

-- -------------------------------------------------------------
-- 1. SUPPRESSION DES TABLES (pour relancer proprement)
-- -------------------------------------------------------------
DROP TABLE IF EXISTS FAIT_ACCIDENTS CASCADE;
DROP TABLE IF EXISTS DIM_DATE CASCADE;
DROP TABLE IF EXISTS DIM_TIME CASCADE;
DROP TABLE IF EXISTS DIM_BOROUGH CASCADE;
DROP TABLE IF EXISTS DIM_LOCATION CASCADE;
DROP TABLE IF EXISTS DIM_VEHICLE_TYPE CASCADE;
DROP TABLE IF EXISTS DIM_CONTRIBUTING_FACTOR CASCADE;


-- =============================================================
-- 2. DIMENSIONS (à créer AVANT la table de faits)
-- =============================================================

-- -------------------------------------------------------------
-- DIM_DATE
-- -------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_id      INTEGER       PRIMARY KEY,
    date_full    DATE          NOT NULL UNIQUE,
    year         SMALLINT      NOT NULL,
    month        SMALLINT      NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name   VARCHAR(20)   NOT NULL,
    day          SMALLINT      NOT NULL CHECK (day BETWEEN 1 AND 31),
    day_of_week  SMALLINT      NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    day_name     VARCHAR(20)   NOT NULL,
    quarter      SMALLINT      NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    is_weekend   BOOLEAN       NOT NULL DEFAULT FALSE,
    is_holiday   BOOLEAN       NOT NULL DEFAULT FALSE,
    season       VARCHAR(10)   NOT NULL CHECK (season IN ('Winter','Spring','Summer','Fall'))
);
COMMENT ON TABLE DIM_DATE IS 'Dimension calendaire - une ligne par date distincte dans le dataset';
COMMENT ON COLUMN DIM_DATE.day_of_week IS '1=Lundi, 7=Dimanche (norme ISO)';

-- -------------------------------------------------------------
-- DIM_TIME
-- -------------------------------------------------------------
CREATE TABLE DIM_TIME (
    time_id      INTEGER       PRIMARY KEY,   -- 0 à 1439 (minute de la journée)
    crash_time   TIME          NOT NULL UNIQUE,
    hour         SMALLINT      NOT NULL CHECK (hour BETWEEN 0 AND 23),
    time_period  VARCHAR(20)   NOT NULL CHECK (time_period IN ('Morning','Afternoon','Evening','Night')),
    is_rush_hour BOOLEAN       NOT NULL DEFAULT FALSE,
    is_daylight  BOOLEAN       NOT NULL DEFAULT FALSE
);
COMMENT ON TABLE DIM_TIME IS 'Dimension horaire - 1440 lignes (une par minute de la journée)';

-- -------------------------------------------------------------
-- DIM_BOROUGH
-- -------------------------------------------------------------
CREATE TABLE DIM_BOROUGH (
    borough_id    SMALLINT     PRIMARY KEY,
    borough_name  VARCHAR(50)  NOT NULL UNIQUE,
    population    INTEGER,
    area_sq_miles DECIMAL(8,2),
    density       DECIMAL(10,2)   -- habitants par mile²
);
COMMENT ON TABLE DIM_BOROUGH IS '5 arrondissements NYC + Unknown';

-- -------------------------------------------------------------
-- DIM_LOCATION
-- -------------------------------------------------------------
CREATE TABLE DIM_LOCATION (
    location_id        INTEGER      PRIMARY KEY,
    on_street_name     VARCHAR(500),
    cross_street_name  VARCHAR(500),
    zip_code           VARCHAR(10),
    latitude           DECIMAL(9,6),
    longitude          DECIMAL(9,6),
    location_type      VARCHAR(20)
);
COMMENT ON TABLE DIM_LOCATION IS 'Lieux précis des accidents (intersections, adresses, etc.)';
CREATE INDEX idx_location_zip  ON DIM_LOCATION(zip_code);
CREATE INDEX idx_location_gps  ON DIM_LOCATION(latitude, longitude);

-- -------------------------------------------------------------
-- DIM_CONTRIBUTING_FACTOR
-- -------------------------------------------------------------
CREATE TABLE DIM_CONTRIBUTING_FACTOR (
    factor_id          INTEGER      PRIMARY KEY,
    factor_description VARCHAR(200) NOT NULL UNIQUE,
    factor_category    VARCHAR(30)  NOT NULL,
    severity_level     VARCHAR(10)  CHECK (severity_level IN ('High','Medium','Low')),
    is_preventable     BOOLEAN      DEFAULT TRUE
);
COMMENT ON TABLE DIM_CONTRIBUTING_FACTOR IS 'Facteurs contributifs aux accidents (~60 valeurs distinctes)';

-- -------------------------------------------------------------
-- DIM_VEHICLE_TYPE
-- -------------------------------------------------------------
CREATE TABLE DIM_VEHICLE_TYPE (
    vehicle_type_id  INTEGER       PRIMARY KEY,
    vehicle_type     VARCHAR(200)  NOT NULL UNIQUE,
	vehicle_size    VARCHAR(50),
    vehicle_category VARCHAR(50),
    is_commercial    BOOLEAN       DEFAULT FALSE
);
COMMENT ON TABLE DIM_VEHICLE_TYPE IS 'Types de véhicules impliqués dans les accidents';


-- =============================================================
-- 3. TABLE DE FAITS (créée EN DERNIER - références vers les dimensions)
-- =============================================================
CREATE TABLE FAIT_ACCIDENTS (
    crash_id              INTEGER        PRIMARY KEY,

    -- Clés étrangères temporelles
    date_id               INTEGER        REFERENCES DIM_DATE(date_id),
    time_id               INTEGER        REFERENCES DIM_TIME(time_id),

    -- Clés étrangères géographiques
    borough_id            SMALLINT       REFERENCES DIM_BOROUGH(borough_id),
    location_id           INTEGER        REFERENCES DIM_LOCATION(location_id),

    -- Clés étrangères véhicules (nullable car un accident peut n'avoir qu'1 véhicule identifié)
    vehicle_type_id_1     INTEGER        REFERENCES DIM_VEHICLE_TYPE(vehicle_type_id),
    vehicle_type_id_2     INTEGER        REFERENCES DIM_VEHICLE_TYPE(vehicle_type_id),

    -- Clés étrangères facteurs
    factor_id_1           INTEGER        REFERENCES DIM_CONTRIBUTING_FACTOR(factor_id),
    factor_id_2           INTEGER        REFERENCES DIM_CONTRIBUTING_FACTOR(factor_id),

    -- Mesures globales
    nb_persons_injured    SMALLINT       NOT NULL DEFAULT 0,
    nb_persons_killed     SMALLINT       NOT NULL DEFAULT 0,

    -- Mesures par type de victime
    nb_pedestrians_injured SMALLINT      NOT NULL DEFAULT 0,
    nb_pedestrians_killed  SMALLINT      NOT NULL DEFAULT 0,
    nb_cyclists_injured   SMALLINT       NOT NULL DEFAULT 0,
    nb_cyclists_killed    SMALLINT       NOT NULL DEFAULT 0,
    nb_motorists_injured  SMALLINT       NOT NULL DEFAULT 0,
    nb_motorists_killed   SMALLINT       NOT NULL DEFAULT 0,

   -- APRÈS (reçoit la valeur directement depuis le CSV)
	nb_vehicles_involved   SMALLINT  DEFAULT 1,
    total_severity_score   INTEGER   DEFAULT 0
);
COMMENT ON TABLE FAIT_ACCIDENTS IS 'Table centrale : 1 ligne = 1 accident. ~2.2M lignes.';
COMMENT ON COLUMN FAIT_ACCIDENTS.total_severity_score IS 'tués × 10 + blessés × 1';

CREATE INDEX idx_fait_date     ON FAIT_ACCIDENTS(date_id);
CREATE INDEX idx_fait_borough  ON FAIT_ACCIDENTS(borough_id);
CREATE INDEX idx_fait_factor1  ON FAIT_ACCIDENTS(factor_id_1);
CREATE INDEX idx_fait_severity ON FAIT_ACCIDENTS(total_severity_score DESC);


-- =============================================================
-- 4. IMPORT DES CSV (depuis le dossier clean_data)
-- ADAPTEZ LE CHEMIN selon votre machine
-- =============================================================


--  avec pgAdmin (Import/Export Tool):
-- Clic droit sur la table → Import/Export Data → choisir le CSV → cocher "Header"
-- Pour la table de faits : dans "Options", mettre NULL string = '' (chaîne vide)

