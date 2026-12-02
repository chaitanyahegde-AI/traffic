# TrafficSense AI — Traffic Congestion Prediction Starter

A 100% software-only Flask + Tailwind CSS starter for an academic AI traffic-congestion project.

## Included
- Responsive Tailwind CSS dashboard
- Flask API for congestion predictions
- SQLite prediction history
- Illustrative baseline predictor so the app runs immediately
- Scikit-learn Random Forest training script
- Local SVG illustrations in `static/images/`

## Run on Windows (VS Code)
1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\\venv\\Scripts\\activate
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Start the app:

   ```powershell
   python app.py
   ```

6. Open `http://127.0.0.1:5000`.

## Important: demo vs real ML
The default predictor is a transparent rule-based placeholder, not a trained or validated AI model and not live traffic data. It exists so the UI and Flask workflow run immediately. For your final project:
1. Obtain a legitimate labelled traffic dataset (for example, METR-LA / PEMS-BAY / Caltrans PeMS where licensing and access permit).
2. Prepare a CSV with `hour`, `day_of_week`, `vehicle_count`, and `congestion_level`.
3. Train a model:

   ```powershell
   python ml/train_model.py --csv data/traffic.csv
   ```

4. Update `ml/predictor.py` to load `ml/traffic_model.joblib` and use the trained model.
5. Use chronological train/test splits for time-series evaluation; do not randomly mix future records into training.
6. Report metrics such as MAE/RMSE for numeric traffic flow or accuracy, precision, recall and F1 for congestion classes.

## Dataset CSV example
See `data/traffic_template.csv`. The rows in that file are illustrative placeholders only. Replace them with sourced data before reporting results.

## Tailwind note
This starter uses the Tailwind CDN for quick setup. For a production deployment or final polished submission, install Tailwind locally and compile a static CSS file.

## Suggested next modules
- User registration/login and role-based admin
- Location-wise comparison charts (Plotly.js)
- Forecasting for 1h/3h/6h/24h
- Weather data integration (only if matched by timestamp and location)
- PDF/CSV report export
- SHAP feature-importance explanation
