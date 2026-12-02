"""Loads the trained model and turns a user scenario into a congestion prediction."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .locations import CITIES, CONGESTION_LEVELS, LOCATION_BY_ID, is_holiday

# Severity weight per class, used to turn class probabilities into a 0-1 congestion index.
_SEVERITY = np.array([0.1, 0.4, 0.7, 0.95])

_ADVICE = {
    "Low": "Traffic is expected to move freely.",
    "Moderate": "Expect slower stretches; allow 10-15 minutes extra.",
    "High": "Heavy traffic likely. Consider leaving earlier/later or using {transit}.",
    "Severe": "Gridlock-level delays likely. Avoid this corridor if possible and prefer {transit}.",
}


class CongestionPredictor:
    def __init__(self, model_path: Path):
        bundle = joblib.load(model_path)
        self.model = bundle["model"]
        self.model_name = bundle["model_name"]
        self.features = bundle["features"]

    def predict(self, location_id: str, travel_date: date, hour: int, vehicle_count: int, rain_mm: float = 0.0) -> dict:
        loc = LOCATION_BY_ID[location_id]
        dow = travel_date.weekday()
        holiday = is_holiday(travel_date)
        row = pd.DataFrame([{
            "city": loc["city"], "location_id": location_id, "hour": hour, "day_of_week": dow,
            "month": travel_date.month, "is_weekend": int(dow >= 5), "is_holiday": int(holiday),
            "rain_mm": float(rain_mm), "vehicle_count": int(vehicle_count),
        }])[self.features]
        proba = self.model.predict_proba(row)[0]
        idx = int(np.argmax(proba))
        level = CONGESTION_LEVELS[idx]
        return {
            "level": level,
            "confidence": round(float(proba[idx]), 3),
            "probabilities": {lvl: round(float(p), 3) for lvl, p in zip(CONGESTION_LEVELS, proba)},
            "congestion_index": round(float(np.dot(proba, _SEVERITY)), 3),
            "volume_capacity_ratio": round(vehicle_count / loc["capacity_vph"], 2),
            "is_holiday": holiday,
            "advice": _ADVICE[level].format(transit=CITIES[loc["city"]]["transit"]),
            "model_name": self.model_name,
        }
