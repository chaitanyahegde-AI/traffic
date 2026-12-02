from flask import Flask, render_template, request, jsonify
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime
from ml.predictor import predict_congestion

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "traffic.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                hour INTEGER NOT NULL,
                day_of_week INTEGER NOT NULL,
                vehicle_count REAL NOT NULL,
                predicted_level TEXT NOT NULL,
                predicted_at TEXT NOT NULL
            )
        """)

# Create the table at import time so both `python app.py` and `flask run` work.
init_db()

@app.route("/")
def dashboard():
    return render_template("index.html")

@app.route("/predict", methods=["POST"])
def predict():
    payload = request.get_json(silent=True) or request.form
    try:
        location = str(payload.get("location", "Central Avenue")).strip() or "Central Avenue"
        hour = int(payload.get("hour", datetime.now().hour))
        day = int(payload.get("day_of_week", datetime.now().weekday()))
        vehicles = float(payload.get("vehicle_count", 500))
        if not 0 <= hour <= 23 or not 0 <= day <= 6 or vehicles < 0:
            raise ValueError("Please enter valid hour, weekday and vehicle count.")
        result = predict_congestion(hour, day, vehicles)
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO predictions(location,hour,day_of_week,vehicle_count,predicted_level,predicted_at) VALUES(?,?,?,?,?,?)",
                (location, hour, day, vehicles, result["level"], datetime.now().isoformat(timespec="seconds"))
            )
        return jsonify({"location": location, **result})
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

@app.route("/api/history")
def history():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT location,hour,vehicle_count,predicted_level,predicted_at FROM predictions ORDER BY id DESC LIMIT 12"
        ).fetchall()
    return jsonify([
        {"location": r[0], "hour": r[1], "vehicle_count": r[2], "level": r[3], "predicted_at": r[4]}
        for r in rows
    ])

@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "Traffic Prediction Starter"})

if __name__ == "__main__":
    app.run(debug=True)
