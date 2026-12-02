# Testing

## Automated tests (pytest)

```powershell
python -m pytest -q
```

The 27 tests build a small 60-day dataset in a temporary folder, so your real `traffic.db` and model are untouched. They take about 5 seconds.

| Area | What is checked |
|---|---|
| Dataset | row count, label set, positive speeds, all 3 cities present |
| Labels | speed-ratio thresholds map to the right level |
| Holidays | Republic Day / Diwali detected, ordinary days not |
| Leakage | train ends before validation starts, validation ends before test starts |
| Real CSV | `prepare_dataframe` derives labels and rejects missing columns |
| Pages | all 8 pages return HTTP 200 |
| API | dashboard/analysis JSON shape, unknown city → 400 |
| Prediction | valid request → level + probabilities summing to 1, saved to history, deletable |
| Validation | bad location / date / hour / vehicles / rain → HTTP 400 with message |
| Reports | CSV content, corridor count per city, PDF starts with `%PDF` |
| Models | 3 models in metrics, deployed model is one of them |
| Routing | on a synthetic road grid: fastest ≠ shortest when a main road detour is quicker; rush hour and rain are slower; route API and place search |

## Manual test checklist

| # | Steps | Expected |
|---|---|---|
| 0 | First run: open `/` | Road-map download progress bar; planner opens by itself when done |
| 1 | Open `/dashboard` | KPIs, 3 charts and hotspot list load; amber synthetic-data banner visible |
| 2 | Click **Mumbai** chip | KPIs show 5 corridors; hourly chart shows only Mumbai |
| 3 | `/predict` → Bengaluru, Silk Board, today, 18:00, keep typical volume → Predict | Result is High/Severe with Namma Metro advice |
| 4 | Same, but hour 03:00 | Result is Low |
| 5 | Silk Board, 12:00, 5200 vehicles: predict with 0 mm, then with 25 mm rainfall | Moderate at 0 mm becomes High at 25 mm (index rises) |
| 6 | Pick 26 January | Result shows "public holiday" |
| 7 | Clear vehicles field → Predict | Red error message, nothing saved |
| 8 | `/history` | Predictions listed newest first; level filter and city chips work; Delete removes a row |
| 9 | `/analysis` → click a corridor name in the ranking | Heatmap/charts update for that corridor |
| 10 | `/models` | Split bar shows dates; XGBoost/RF clearly beat the baseline; confusion matrices shown |
| 11 | `/reports` → each download | PDF opens with 5 sections; CSVs open in Excel |
| 12 | Resize browser to phone width | No horizontal page scroll; nav scrolls sideways |
| 13 | `python setup_data.py --rebuild` | Completes and app still works |
| 14 | `/` → Start "Majestic", Destination "Whitefield", leave 18:00 → Find | Two routes drawn; fastest is coloured by congestion; cards show time and distance |
| 15 | Same trip at 03:00 | Travel time much lower; "best time to leave" chart dips at night |
| 16 | Click the map twice / drag a pin | Start and destination set; route recalculates |
| 17 | Search "100 Feet" | Road-name suggestions appear (offline); address results also appear when online |
