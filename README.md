# NammaRoute — AI Traffic Congestion Prediction & Fastest-Route Planning for Indian Cities

A 100% software-only Flask web application that predicts traffic congestion (Low / Moderate / High / Severe) and analyses peak-hour patterns for **50 major corridors (40 in Bengaluru, 5 each in Mumbai and Delhi)**, such as Silk Board Junction, Outer Ring Road, the Western Express Highway, ITO and the DND Flyway.

> **Data notice.** The app ships with a **synthetic** dataset: the corridor names are real, the traffic numbers are simulated. Every page shows this. To use a real dataset, see [docs/DATASET.md](docs/DATASET.md).

## Features

| Module | Where |
|---|---|
| Dashboard: KPIs, hourly volume by city, congestion distribution, city comparison, hotspots | `/dashboard` |
| Congestion prediction by corridor, date, hour, vehicle volume and rainfall, with class probabilities, advice and a **24-hour outlook** naming the best and worst time to travel | `/predict` |
| **Route planner (Bengaluru):** any start → any destination on every drivable road, **fastest vs shortest** route, best time to leave | `/` (home page) |
| Location-wise ranking, day × hour peak heatmap, weekday vs weekend, monthly trend | `/analysis` |
| Weather impact: rainfall band vs speed and congestion | `/analysis` |
| Historical prediction records: filter, delete, export | `/history` |
| Model evaluation: baseline vs Random Forest vs XGBoost, chronological split, confusion matrices, feature importance | `/models` |
| CSV and PDF reports | `/reports` |

**Tech:** Python · Flask · SQLite · pandas · scikit-learn · XGBoost · ReportLab · Tailwind CSS (pre-compiled) · Chart.js (bundled). It needs no internet once the packages are installed.

## Run on Windows (VS Code)

1. Install **Python 3.10 or newer** from python.org. Tick "Add Python to PATH" during install.
2. Open this folder in VS Code, then open a terminal (**Terminal → New Terminal**).
3. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\venv\Scripts\activate
   ```
   If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again.

4. Install the dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Start the app:

   ```powershell
   python app.py
   ```
   The terminal shows the NammaRoute banner and animated training steps. **The first start takes about 1–2 minutes.** In that time the app generates the dataset (≈656k hourly rows), trains the three models and fills `traffic.db`. Later starts are instant.

6. Open **http://127.0.0.1:5000**. The route planner opens first. The first time, it downloads the Bengaluru road map (5–10 minutes, progress bar shown).

On macOS/Linux, use `python3 -m venv venv` and `source venv/bin/activate` instead.

### Useful commands

```powershell
python setup_data.py --rebuild          # regenerate data, retrain models, reload the database
python setup_data.py --csv my_data.csv  # use a REAL dataset (see docs/DATASET.md)
python -m pytest -q                     # run the automated tests
```

## Project structure

```
app.py               Flask routes (pages, JSON API, report downloads)
database.py          SQLite schema + analytics SQL queries
reports.py           CSV and PDF (ReportLab) report builders
setup_data.py        Builds dataset -> model -> database (runs automatically on first start)
routing/
  build_graph.py     Downloads Bengaluru roads from OpenStreetMap -> data/roads/bengaluru_roads.npz
  router.py          Fastest/shortest path (Dijkstra), time-of-day speeds, hotspot ML integration
  landmarks.py       Well-known Bengaluru places for quick search
ml/
  locations.py       Cities, 50 corridors, holidays, congestion thresholds
  dataset.py         Synthetic data generator, real-data preparation, chronological split
  train_model.py     Baseline vs Random Forest vs XGBoost training and evaluation
  predictor.py       Loads the deployed model and makes predictions
  artifacts/         model.joblib + metrics.json (generated)
templates/           Jinja2 pages (Tailwind CSS)
static/              CSS, JavaScript, bundled Chart.js, SVG illustrations
tests/               Pytest suite (27 tests) + synthetic road grid for routing tests
docs/                Database schema, dataset, testing and report-outline documents
```

## Route planner: fastest vs shortest

The home page (`/`) finds routes between **any two points in Bengaluru**: search a landmark, a road name, or an address, or click on the map. It uses every drivable road in Bengaluru from OpenStreetMap, including Electronic City, Whitefield, Yelahanka and the airport.

**First time only:** when you open the app, it downloads the Bengaluru road map by itself (about 5–10 minutes, needs internet) and shows a progress bar. The map is saved to `data/roads/bengaluru_roads.npz` and reused after that.

- **Shortest route** = least distance (Dijkstra on road length).
- **Fastest route** = least *estimated travel time at your departure hour* (Dijkstra on time). Each road's speed comes from its class (main road vs side street), the hour's congestion level, and rainfall. Around the five monitored hotspots (Silk Board, ORR Marathahalli, Hebbal, KR Puram, Hosur Road), the trained ML model's prediction sets the speed on the main roads.
- A chart shows how long the trip takes for every departure hour, so you can see the best time to leave.
- Travel times are **estimates, not live traffic**. Map tiles and address search need internet. Landmark and road-name search works offline.

To rebuild the road map by hand (for example to refresh it), delete that file and run `python -m routing.build_graph`.

## How the ML works (short version)

- **Target:** congestion level from speed ÷ free-flow speed (≥0.75 Low, ≥0.50 Moderate, ≥0.30 High, otherwise Severe).
- **Features:** city, corridor, hour, day of week, month, weekend flag, public-holiday flag, rainfall (mm), vehicles per hour.
- **Split:** chronological, 70% train / 15% validation / 15% test. Nothing is shuffled, so every model is evaluated on a future period it never saw.
- **Models:** historical-average baseline, Random Forest and XGBoost. The model with the best validation macro-F1 is deployed.
- **Current results (synthetic data, test period Apr–Jun 2025):** baseline macro-F1 0.67, Random Forest 0.90, XGBoost 0.91. See `/models` for the full table and the limitations.

## Documentation

- [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md): tables, columns and indexes
- [docs/DATASET.md](docs/DATASET.md): how the synthetic data is built, and how to plug in a real dataset
- [docs/TESTING.md](docs/TESTING.md): automated and manual test steps
- [docs/PROJECT_REPORT_OUTLINE.md](docs/PROJECT_REPORT_OUTLINE.md): chapter outline for the project report

## Customising the styles

`static/css/tailwind.css` is pre-built, so you do **not** need Node.js to run the project. If you add new Tailwind classes to the templates, rebuild it (requires Node.js):

```powershell
npx tailwindcss@3 -i static/src/input.css -o static/css/tailwind.css --minify
```
