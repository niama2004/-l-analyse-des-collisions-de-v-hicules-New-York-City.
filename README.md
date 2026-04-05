# 🚗 NYC Motor Vehicle Collisions — Data Warehouse & Analytics (Projet SID)

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%2B-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Analytics-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)
![GeoPandas](https://img.shields.io/badge/GeoPandas-GIS-139C5A?style=for-the-badge&logo=python&logoColor=white)
![NYC Open Data](https://img.shields.io/badge/NYC%20Open%20Data-Live%20API-003087?style=for-the-badge)

**An end-to-end data warehouse project analyzing 2.2M+ NYC motor vehicle collisions (2012–2026).
From raw NYC Open Data → geospatial enrichment → dimensional star schema → Power BI dashboards.**

</div>

---

## 📚 Table of Contents

1. [Project Overview](#-project-overview)
2. [Architecture](#-architecture)
3. [Data Sources](#-data-sources)
4. [Project Structure](#-project-structure)
5. [Data Model (Star Schema)](#-data-model-star-schema)
6. [ETL Pipeline](#-etl-pipeline)
7. [Geocoding Module](#-geocoding-module)
8. [SQL Layer — Views & Indexes](#-sql-layer--views--indexes)
9. [Automated Update Pipeline](#-automated-update-pipeline)
10. [Setup & Installation](#-setup--installation)
11. [Usage](#-usage)
12. [Configuration](#-configuration)
13. [Analytics Coverage](#-analytics-coverage)
14. [Contributing](#-contributing)

---

## 🎯 Project Overview

This project (**Projet SID**) implements a **production-grade data warehouse** for analyzing NYC motor vehicle collision data. It processes over **2.2 million crash records** spanning 14 years and turns them into structured, queryable dimensional data ready for analytics and BI dashboards.

### Key Capabilities

| Capability | Details |
|---|---|
| **Scale** | ~2.2M crash records, ~3.7M vehicle records |
| **Time Range** | 2012 → Present (live incremental updates) |
| **Geospatial** | Reverse geocoding via NYC shapefiles (GeoPandas) |
| **Database** | PostgreSQL star schema with FK integrity |
| **Analytics** | 30 SQL views across 8 analytical themes |
| **Automation** | Windows Task Scheduler via `run_etl.bat` |
| **Visualization** | Power BI dashboards via direct PostgreSQL connection |

### Problem Statement

NYC's open crash dataset contains significant data quality issues:
- ~30% of records missing **BOROUGH** or **ZIP CODE**
- Inconsistent vehicle type labels (700+ raw categories → 25 clean categories)
- 60+ raw contributing factor strings requiring categorization
- No temporal dimension enrichment (holidays, seasons, rush hours)

This project solves all of the above through a robust ETL and geospatial enrichment pipeline.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         AUTO_UPDATE.PY                              │
│                    (Pipeline Orchestrator)                          │
└──────────┬──────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────┐    ┌────────────────────────────────────────┐
│   NYC Open Data API  │───►│  STEP 1: Download Crashes + Vehicles   │
│  data.cityofnewyork  │    │         (paginated JSON → CSV)         │
│       .us            │    └───────────────┬────────────────────────┘
└──────────────────────┘                    │
                                            ▼
                             ┌──────────────────────────────────────┐
                             │  STEP 2: GEOCODING_WRAPPER.PY        │
                             │  Reverse geocode missing BOROUGH      │
                             │  and ZIP CODE via NYC shapefiles      │
                             │  (GeoPandas spatial join)            │
                             └───────────────┬──────────────────────┘
                                             │
                                             ▼
                             ┌──────────────────────────────────────┐
                             │  STEP 3: TRAITEMENT.PY (ETL)         │
                             │  • Clean & normalize raw data         │
                             │  • Build 6 dimension tables           │
                             │  • Build FAIT_ACCIDENTS (fact table)  │
                             │  • Export 7 CSVs                      │
                             └───────────────┬──────────────────────┘
                                             │
                                             ▼
                             ┌──────────────────────────────────────┐
                             │  STEP 4: PostgreSQL Import           │
                             │  ON CONFLICT DO NOTHING              │
                             │  (idempotent upsert)                 │
                             └───────────────┬──────────────────────┘
                                             │
                                             ▼
                             ┌──────────────────────────────────────┐
                             │  STEP 5: Stored Procedures           │
                             │  sp_refresh_stats()                  │
                             │  sp_detect_anomalies()               │
                             │  sp_log_update()                     │
                             └───────────────┬──────────────────────┘
                                             │
                                             ▼
                             ┌──────────────────────────────────────┐
                             │  Power BI Dashboard                  │
                             │  30 SQL Views → 8 analytical themes  │
                             └──────────────────────────────────────┘
```

---

## 📊 Data Sources

### Primary Sources — NYC Open Data

| Dataset | API Endpoint | Description |
|---|---|---|
| **Motor Vehicle Collisions — Crashes** | `h9gi-nx95` | One row per collision event |
| **Motor Vehicle Collisions — Vehicles** | `bm4k-52h4` | One row per vehicle involved |

> Both datasets are pulled via the Socrata Open Data API (SODA) with pagination support (50,000 rows per request).

### Geospatial Reference Data

| File | Source | Usage |
|---|---|---|
| `nybb.shp` | [NYC Planning Borough Boundaries](https://www.nyc.gov/content/planning/pages/resources/datasets/borough-boundaries) | Impute missing BOROUGH via spatial join |
| `geo_export_*.shp` | [MODZCTA ZIP Codes](https://data.cityofnewyork.us/Health/Modified-Zip-Code-Tabulation-Areas-MODZCTA-/pri4-ifjk) | Impute missing ZIP CODE via spatial join |

### Raw Crash CSV Fields Used

```
COLLISION_ID, CRASH DATE, CRASH TIME, BOROUGH, ZIP CODE,
LATITUDE, LONGITUDE, ON STREET NAME, CROSS STREET NAME,
NUMBER OF PERSONS INJURED/KILLED, NUMBER OF PEDESTRIANS INJURED/KILLED,
NUMBER OF CYCLIST INJURED/KILLED, NUMBER OF MOTORIST INJURED/KILLED,
CONTRIBUTING FACTOR VEHICLE 1/2, VEHICLE TYPE CODE 1/2
```

---

## 📁 Project Structure

```
SID/
├── 📄 traitement.py               # ETL core: cleans data, builds all 7 CSVs
├── 📄 geocoding_wrapper.py        # Production geocoding (fixes ZIP dtype bug)
├── 📄 geocoding.py                # Exploratory geocoding script (reference)
├── 📄 auto_update.py              # Pipeline orchestrator (download→geocode→ETL→import)
├── 📄 run_etl.bat                 # Windows Task Scheduler launcher
├── 📄 explore.ipynb               # Exploratory data analysis notebook
├── 📄 check_col.py                # Column inspection utility
├── 📄 check_cols.py               # Extended column check utility
├── 📄 .env                        # Environment variables (DB password)
├── 📄 last_update.txt             # Timestamp of last successful pipeline run
│
├── 📂 sql_codes/                  # All SQL definitions
│   ├── TABLES DE DIMENSIONS.sql           # CREATE TABLE statements for all tables
│   ├── 30 vues organisées en 8 blocs thématiques.sql  # 30 analytical views
│   ├── RÉÉCRITURE DES VUES COMPLEXES EN CTE.sql       # CTE-optimized views
│   ├── EXPLAIN ANALYZE — AUDIT DES PERFORMANCES.sql   # Query performance audit
│   ├── VÉRIFICATION POST-IMPORT.sql                   # Post-import data checks
│   └── test.sql                                       # Ad-hoc test queries
│
├── 📂 logs/                       # Auto-generated pipeline execution logs
│   └── update_YYYYMMDD_HHMMSS.log
│
├── 📂 docs/                       # Project documentation & reports
│   ├── rapport_final_SID.docx
│   ├── analyzing NYC motor vehicle collisions (2).pdf
│   ├── *.png                      # Dashboard screenshots
│   └── demo-Trim.mp4              # Demo video
│
├── 📂 data/                       # (empty — data lives at project root)
├── 📂 env/                        # Python virtual environment
│
│   ── Generated CSVs (outputs of traitement.py) ──
├── 📄 DIM_DATE.csv
├── 📄 DIM_TIME.csv
├── 📄 DIM_BOROUGH.csv
├── 📄 DIM_LOCATION.csv
├── 📄 DIM_VEHICLE_TYPE.csv
├── 📄 DIM_CONTRIBUTING_FACTOR.csv
├── 📄 FAIT_ACCIDENTS.csv
│
│   ── Raw Data (not tracked in git due to size) ──
├── 📄 Motor_Vehicle_Collisions_-_Crashes.csv         (~1.6 MB sample)
├── 📄 Motor_Vehicle_Collisions_-_Vehicles.csv        (~867 KB sample)
├── 📄 Motor_Vehicle_Collisions_Crashes_GEOCODED.csv  (geocoded output)
└── 📄 Motor_Vehicle_Collisions_-_Person.csv          (~984 MB — excluded)
```

---

## 🗃️ Data Model (Star Schema)

```
                        ┌──────────────────┐
                        │   DIM_DATE       │
                        │──────────────────│
                        │ date_id (PK)     │
                        │ date_full        │
                        │ year, month, day │
                        │ day_of_week      │
                        │ quarter, season  │
                        │ is_weekend       │
                        │ is_holiday       │
                        └────────┬─────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
┌───────┴────────┐    ┌──────────┴──────────┐   ┌────────┴───────────┐
│   DIM_TIME     │    │   FAIT_ACCIDENTS    │   │   DIM_BOROUGH      │
│────────────────│    │─────────────────────│   │────────────────────│
│ time_id (PK)   │◄───│ crash_id (PK)       │──►│ borough_id (PK)    │
│ crash_time     │    │ date_id (FK)        │   │ borough_name       │
│ hour           │    │ time_id (FK)        │   │ population         │
│ time_period    │    │ borough_id (FK)     │   │ area_sq_miles      │
│ is_rush_hour   │    │ location_id (FK)    │   │ density            │
│ is_daylight    │    │ vehicle_type_id_1   │   └────────────────────┘
└────────────────┘    │ vehicle_type_id_2   │
                      │ factor_id_1 (FK)    │   ┌────────────────────┐
                      │ factor_id_2 (FK)    │──►│  DIM_LOCATION      │
                      │ nb_persons_injured  │   │────────────────────│
                      │ nb_persons_killed   │   │ location_id (PK)   │
                      │ nb_pedestrians_*    │   │ on_street_name     │
                      │ nb_cyclists_*       │   │ cross_street_name  │
                      │ nb_motorists_*      │   │ zip_code           │
                      │ nb_vehicles_involved│   │ latitude/longitude │
                      │ total_severity_score│   │ location_type      │
                      └──────────┬──────────┘   └────────────────────┘
                                 │
              ┌──────────────────┴──────────────────┐
              │                                     │
┌─────────────┴──────────────┐    ┌─────────────────┴──────────────┐
│  DIM_VEHICLE_TYPE          │    │  DIM_CONTRIBUTING_FACTOR       │
│────────────────────────────│    │────────────────────────────────│
│ vehicle_type_id (PK)       │    │ factor_id (PK)                 │
│ vehicle_type               │    │ factor_description             │
│ vehicle_category           │    │ factor_category                │
│ vehicle_size               │    │ severity_level (High/Med/Low)  │
│ is_commercial              │    │ is_preventable                 │
└────────────────────────────┘    └────────────────────────────────┘
```

### Dimension Details

| Table | Rows | Description |
|---|---|---|
| `DIM_DATE` | ~5,000 | One row per unique crash date (2012–2026) |
| `DIM_TIME` | 24 | One row per hour (0–23) |
| `DIM_BOROUGH` | 6 | NYC's 5 boroughs + UNKNOWN |
| `DIM_LOCATION` | ~200,000+ | Unique street intersections with GPS coords |
| `DIM_VEHICLE_TYPE` | 25 | Consolidated from 700+ raw categories |
| `DIM_CONTRIBUTING_FACTOR` | ~60 | Categorized into 5 categories |
| `FAIT_ACCIDENTS` | ~2.2M | Central fact table with all FK references |

### Severity Score Formula
```
total_severity_score = (nb_persons_killed × 10) + (nb_persons_injured × 1)
```

---

## ⚙️ ETL Pipeline

### `traitement.py` — Core ETL Script

The ETL script runs 11 sequential steps:

| Step | Description |
|---|---|
| **1** | Load raw CSVs (Crashes + Vehicles) |
| **2** | Clean Crashes: select columns, parse dates, normalize text |
| **3** | Validate GPS coordinates (NYC bounds: lat 40.4–41.0, lon −74.3–−73.7) |
| **4** | Normalize contributing factors and vehicle type labels |
| **5** | Build `DIM_DATE` with US public holidays and seasons |
| **6** | Build `DIM_TIME` (24 hourly slots with period + rush hour flags) |
| **7** | Build `DIM_BOROUGH` (manual — US Census 2023 data) |
| **8** | Build `DIM_LOCATION` from unique street/intersection combinations |
| **9** | Build `DIM_VEHICLE_TYPE` via regex consolidation (700+ → 25 types) |
| **10** | Build `DIM_CONTRIBUTING_FACTOR` with category + severity + preventability |
| **11** | Build `FAIT_ACCIDENTS` by joining all FK lookups, then export 7 CSVs |

### Vehicle Type Consolidation

Raw labels like `"4 DR SEDAN"`, `"STATION WAGON/SPORT TRUCK"`, `"SPORT UTILITY / STATION WAGON"` are normalized using regex patterns:

```python
(r'.*SEDAN.*|.*4\s?DR.*|.*2\s?DR.*|.*SALOON.*',  'SEDAN'),
(r'.*SPORT.?UTIL.*|.*\bSUV\b.*',                  'SUV'),
(r'.*PICK.?UP.*',                                  'PICK-UP TRUCK'),
# ... 25 total categories
```

### Contributing Factor Categories

| Category | Severity | Preventable |
|---|---|---|
| Driver Behavior | High / Medium | Yes |
| Vehicle Condition | Medium | Yes |
| Environment | Low | No |
| Infrastructure | Low | No |
| Other | Low | No |

---

## 🗺️ Geocoding Module

### Problem
Approximately **30% of crash records** have missing BOROUGH or ZIP CODE but have valid GPS coordinates.

### Solution (`geocoding_wrapper.py`)

1. Filter crashes with valid GPS but missing BOROUGH/ZIP
2. Convert to GeoDataFrame (GeoPandas, EPSG:4326)
3. Load NYC Borough shapefiles → spatial join (`within` predicate)
4. Load MODZCTA ZIP code shapefiles → spatial join
5. For border cases: fallback `sjoin_nearest` join
6. Update original DataFrame and export `GEOCODED.csv`

### Key Fix (vs `geocoding.py`)
The wrapper fixes a critical dtype bug: `zip_geocoded` must be cast to string **before** the `fillna()` call to avoid `TypeError: Invalid value float64 → object`.

```python
gdf['zip_geocoded'] = gdf['zip_geocoded'].apply(
    lambda x: str(int(float(str(x)))) if pd.notna(x) else np.nan
)
```

---

## 🔍 SQL Layer — Views & Indexes

30 analytical views are organized into **8 thematic blocks**:

| Block | Views | Topic |
|---|---|---|
| **1** | 4 | Temporal — Yearly / Monthly / Daily evolution |
| **2** | 5 | Temporal — Hours, weekdays, seasons, holidays |
| **3** | 5 | Geographic — Borough & ZIP code KPIs |
| **4** | 2 | Choropleth maps — Borough & ZIP (GeoJSON matching) |
| **5** | 4 | Contributing factors — categories, preventability |
| **6** | 5 | Vehicles & victims — by type, category, commercial |
| **7** | 5 | Fatal crashes only — granular severity analysis |
| **8** | 1 | Global KPI cards (for Power BI report headers) |

### Key Performance Indexes

```sql
CREATE INDEX idx_fait_date     ON FAIT_ACCIDENTS(date_id);
CREATE INDEX idx_fait_borough  ON FAIT_ACCIDENTS(borough_id);
CREATE INDEX idx_fait_factor1  ON FAIT_ACCIDENTS(factor_id_1);
CREATE INDEX idx_fait_severity ON FAIT_ACCIDENTS(total_severity_score DESC);
CREATE INDEX idx_location_zip  ON DIM_LOCATION(zip_code);
CREATE INDEX idx_location_gps  ON DIM_LOCATION(latitude, longitude);
```

---

## 🔄 Automated Update Pipeline

### `auto_update.py` — Pipeline Modes

```bash
# Incremental update (since last run date)
python auto_update.py

# Full reload (all data from 2012)
python auto_update.py --full-reload

# Audit only (no data modification)
python auto_update.py --check-only
```

### Execution Steps

```
Step 1: Download Crashes + Vehicles from NYC Open Data API (paginated)
Step 2: Run geocoding_wrapper.py → fill missing BOROUGH and ZIP CODE
Step 3: Run traitement.py → clean data, generate 7 CSVs
Step 4: Import 7 CSVs into PostgreSQL (ON CONFLICT DO NOTHING)
Step 5: Call stored procedures (refresh_stats, detect_anomalies, log)
```

### Windows Task Scheduler (`run_etl.bat`)

```batch
# Schedule daily automatic runs
# Logs saved to: logs/task_scheduler_YYYYMMDD_HHMMSS.log
```

The `.bat` file activates the virtual environment and launches `auto_update.py` with timestamped log output, ready to be registered as a Windows scheduled task.

---

## 🛠️ Setup & Installation

### Prerequisites

- Python 3.10+
- PostgreSQL 15+
- Git
- Active internet connection (for NYC Open Data API)

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/SID.git
cd SID
```

### 2. Create & Activate Virtual Environment

```bash
python -m venv env

# Windows
env\Scripts\activate

# Linux/macOS
source env/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file at the project root:

```env
your_password=YOUR_POSTGRESQL_PASSWORD
```

> ⚠️ **Never commit your `.env` file.** It is listed in `.gitignore`.

### 5. Download Geospatial Shapefiles

You need two shapefile sets for the geocoding module:

**Borough Boundaries:**
```
https://www.nyc.gov/content/planning/pages/resources/datasets/borough-boundaries
→ Extract to: C:/Users/<you>/Desktop/nybb_25d/nybb.shp
```

**Modified ZIP Code Tabulation Areas (MODZCTA):**
```
https://data.cityofnewyork.us/Health/Modified-Zip-Code-Tabulation-Areas-MODZCTA-/pri4-ifjk
→ Extract shapefile to: C:/Users/<you>/Desktop/Modified Zip Code Tabulation Areas (MODZCTA)/
```

> ⚙️ Update the hardcoded paths in `geocoding.py` and `geocoding_wrapper.py` to match your local directory.

### 6. Initialize PostgreSQL Database

```bash
# Connect to PostgreSQL
psql -U postgres

# Create the database
CREATE DATABASE nyc_crashes_analysis;
\c nyc_crashes_analysis

# Run the schema creation script
\i sql_codes/TABLES\ DE\ DIMENSIONS.sql

# Run the views creation script
\i sql_codes/30\ vues\ organisées\ en\ 8\ blocs\ thématiques.sql
```

### 7. First-Time Data Load

```bash
# Full reload — downloads all data and populates the database
python auto_update.py --full-reload
```

---

## 🚀 Usage

### Manual ETL Run (Step by Step)

```bash
# Step 1: Download raw data from NYC Open Data
# (auto_update.py handles this — or download manually from:
# https://data.cityofnewyork.us/Public-Safety/Motor-Vehicle-Collisions-Crashes/h9gi-nx95)

# Step 2: Run geocoding to fill missing BOROUGH and ZIP CODE
python geocoding_wrapper.py

# Step 3: Run ETL to clean data and generate dimension/fact CSVs
python traitement.py

# Step 4: Import CSVs into PostgreSQL
# Use pgAdmin Import/Export tool, or run auto_update.py which handles this automatically
```

### Automated Pipeline

```bash
# Incremental (only new records since last run)
python auto_update.py

# Full fresh reload
python auto_update.py --full-reload
```

### Exploratory Analysis

```bash
jupyter notebook explore.ipynb
```

---

## ⚙️ Configuration

### Database Connection (`auto_update.py`)

```python
DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "database": "nyc_crashes_analysis",
    "user":     "postgres",
    "password": os.getenv("your_password")   # from .env file
}
```

### NYC Open Data API

```python
CRASHES_ENDPOINT  = "https://data.cityofnewyork.us/resource/h9gi-nx95.json"
VEHICLES_ENDPOINT = "https://data.cityofnewyork.us/resource/bm4k-52h4.json"
API_LIMIT = 50000   # rows per page
```

### GPS Validation Bounds (NYC)

```python
LATITUDE:  between 40.4 and 41.0
LONGITUDE: between -74.3 and -73.7
```

---

## 📈 Analytics Coverage

### Temporal Analysis
- Yearly accident evolution (2012→2026) with Vision Zero fatality rate
- Monthly seasonality patterns
- Rush hour (7–10am, 4–7pm) vs off-peak analysis
- Weekend vs weekday vs public holiday comparison
- Full hour × weekday heatmap

### Geographic Analysis
- Borough-level KPIs normalized by population and area (accidents/100k, km²)
- ZIP code choropleth map (MODZCTA GeoJSON compatible)
- Top 20 most dangerous intersections (minimum 10 crashes)
- GPS bubble map for individual crash visualization
- Location type breakdown: Intersection / Mid-Block / Highway / Off-Street

### Vehicle & Victim Analysis
- 25 consolidated vehicle types → 5 categories (Light, Heavy, Commercial, Emergency, Two-Wheeler)
- Pedestrian vs Cyclist vs Motorist fatality comparison
- Commercial vehicles' disproportionate contribution to fatalities
- Multi-vehicle crash severity scaling

### Contributing Factor Analysis
- 60+ factors → 5 categories (Driver Behavior, Vehicle Condition, Environment, Infrastructure, Other)
- Preventability flag per factor
- High / Medium / Low severity classification
- Factor × Borough breakdown (what causes accidents where)

### Fatal Crash Deep Dive (7 dedicated views)
- Fatal crashes only: by hour, borough, season, factor, vehicle type
- Fatality rate per 1,000 crashes across all dimensions

---

## 🤝 Contributing

Contributions, issues, and feature requests are welcome.

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-improvement`
3. Commit your changes: `git commit -m 'feat: add X improvement'`
4. Push to the branch: `git push origin feature/my-improvement`
5. Open a Pull Request

---

## 📄 License

This project is for academic purposes (Projet SID). Data is sourced from [NYC Open Data](https://opendata.cityofnewyork.us/) under the public domain.

---

<div align="center">


*Data sourced from NYC Open Data · Powered by Python, PostgreSQL & Power BI*

</div>
