# Database schema

SQLite file `traffic.db`, created by `database.py` (`Database.init_schema`). The DDL lives in the `SCHEMA` constant in that file.

## `locations`: corridor metadata (15 rows)

| Column | Type | Notes |
|---|---|---|
| location_id | TEXT PK | e.g. `blr-silk-board` |
| city | TEXT | Bengaluru / Mumbai / Delhi |
| name | TEXT | e.g. "Silk Board Junction" |
| road_type | TEXT | Junction, Arterial, Highway, Flyover, Expressway |
| capacity_vph | INTEGER | approximate vehicles/hour before breakdown (planning value) |
| free_flow_kmph | REAL | uncongested speed, used to label congestion |
| lat, lon | REAL | approximate coordinates |

## `traffic_records`: hourly historical observations (≈197k rows)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| timestamp | TEXT | `YYYY-MM-DD HH:MM:SS`, start of the hour |
| city, location_id, location_name, road_type | TEXT | denormalised for fast analytics |
| hour | INTEGER | 0–23 (CHECK) |
| day_of_week | INTEGER | 0 = Monday … 6 = Sunday (CHECK) |
| month | INTEGER | 1–12 |
| is_weekend | INTEGER | 0/1 |
| is_holiday | INTEGER | 0/1, from `ml/locations.py` holiday list |
| rain_mm | REAL | rainfall in that city during that hour |
| vehicle_count | INTEGER | vehicles in the hour |
| avg_speed_kmph | REAL | average speed |
| congestion_level | TEXT | Low / Moderate / High / Severe |

Indexes: `idx_records_loc_time (location_id, timestamp)` and `idx_records_city_hour (city, hour)`.

## `predictions`: every prediction made in the app

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| created_at | TEXT | ISO timestamp when the prediction was made |
| city, location_id, location_name | TEXT | |
| travel_date | TEXT | `YYYY-MM-DD` chosen by the user |
| hour, day_of_week | INTEGER | |
| vehicle_count | INTEGER | user input |
| rain_mm | REAL | user input |
| predicted_level | TEXT | model output |
| confidence | REAL | probability of the predicted class (0–1) |
| congestion_index | REAL | probability-weighted severity (0–1) |
| model_name | TEXT | e.g. XGBoost |

## ER overview

```
locations (1) ──< traffic_records (many)      via location_id
locations (1) ──< predictions (many)          via location_id (logical)
```

## Switching to MySQL

All SQL is standard apart from `INSERT OR REPLACE` and `AUTOINCREMENT`. To use MySQL, replace `sqlite3` in `database.py` with `mysql-connector-python` or SQLAlchemy, then change `AUTOINCREMENT` → `AUTO_INCREMENT`, `INSERT OR REPLACE` → `REPLACE INTO` and `substr()` → `SUBSTRING()`.
