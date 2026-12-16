# Dataset documentation

## 1. Default: synthetic dataset (clearly labelled)

No open, downloadable, hourly speed-and-volume dataset exists for Bengaluru, Mumbai and Delhi that a student project can freely redistribute. The project therefore generates a **synthetic** dataset (`ml/dataset.py → generate_synthetic_dataset`), and every page of the app says so.

**Do not present these numbers as real measurements in your report.** Describe them as "simulated data modelled on typical Indian urban traffic patterns".

### What it contains

- 30 real corridors (20 in Bengaluru, 5 each in Mumbai and Delhi, listed in `ml/locations.py`)
- Hourly records from 1 Jan 2024 to 30 Jun 2025, ≈393,840 rows
- Columns: see `docs/DATABASE_SCHEMA.md` → `traffic_records`

### How values are simulated

| Effect | Model |
|---|---|
| Daily demand | Night trough + daytime plateau + AM peak (~9:00–9:30) + PM peak (~18:30–19:00), as volume/capacity ratio |
| Weekends & holidays | Much smaller AM peak, smaller PM peak; holidays scale demand by 0.85 |
| Friday evening | Slightly heavier PM peak |
| Season | Oct–Dec festive season +5%, May (school vacation) −7% |
| Growth | +4% demand per year |
| Corridor load | Per-corridor `demand_factor` (e.g. Silk Board 1.16, DND Flyway 0.86) |
| Speed | BPR-style volume-delay curve: `speed = free_flow / (1 + (v/c)^4)` |
| Rain | City-specific monsoon months (Mumbai Jun–Sep, Bengaluru Jun–Oct, Delhi Jul–Sep). Speed ÷ (1 + 0.025 × rain_mm) |
| Delhi fog | Dec–Jan, 05:00–10:00, 35% chance of −20% speed |
| Incidents | 1.5% of hours, random 20–55% speed drop |
| Noise | Log-normal volume noise (σ = 0.09), 5% speed noise |

Congestion labels come from speed ÷ free-flow speed: **≥0.75 Low, ≥0.50 Moderate, ≥0.30 High, <0.30 Severe**.

The generator uses a fixed random seed (42), so every run produces the same data.

## 2. Using a real dataset

Prepare a CSV with at least these columns:

| Column | Required | Example |
|---|---|---|
| timestamp | yes | `2025-02-03 09:00` |
| location_id | yes | `blr-silk-board` (must exist in `ml/locations.py`) |
| vehicle_count | yes | `6120` |
| avg_speed_kmph | yes | `14.5` |
| rain_mm | optional | `3.2` (0 if missing) |
| congestion_level | optional | derived from speed if missing |

Then run:

```powershell
python setup_data.py --csv path\to\real_data.csv
```

This validates the file, derives the calendar features and labels, retrains all models with the chronological split, and reloads the database. The amber "synthetic data" banner disappears automatically.

To add new corridors, add entries to `LOCATIONS` in `ml/locations.py`. Use measured capacity and free-flow speed if you have them.

### Possible real sources (check licence and access terms yourself)

- **Uber Movement** (historical speeds for Bengaluru, Mumbai, New Delhi; the service closed in 2023, but archived copies circulate, so check the licence)
- **City traffic police / Smart City open data portals** (e.g. data.gov.in, Bengaluru/Pune smart-city dashboards)
- **TomTom / HERE traffic APIs** (commercial; free developer tiers exist)
- **Google Maps Distance Matrix API** (travel times you collect yourself over several weeks)
- **METR-LA / PEMS-BAY** (open US loop-detector datasets) if you only need to show the method works on real sensor data

Rainfall for real data: **IMD** (India Meteorological Department) or **Open-Meteo** historical hourly weather. Rainfall must be aligned to the same city and hour as the traffic records.
