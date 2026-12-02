"""Baseline predictor.

This transparent rule-based baseline makes the starter runnable immediately.
Replace it with a trained scikit-learn/XGBoost model after preparing a real dataset.
"""
def predict_congestion(hour: int, day_of_week: int, vehicle_count: float):
    # Simple illustrative baseline only — not a validated traffic model.
    rush_hour = hour in range(7, 10) or hour in range(16, 20)
    weekend = day_of_week in (5, 6)
    adjusted = vehicle_count * (1.15 if rush_hour else 1.0) * (0.85 if weekend else 1.0)

    if adjusted < 250:
        level, score, advice = "Low", 0.22, "Traffic is expected to move freely."
    elif adjusted < 600:
        level, score, advice = "Moderate", 0.48, "Allow a little extra travel time."
    elif adjusted < 1000:
        level, score, advice = "High", 0.73, "Consider an alternate route or departure time."
    else:
        level, score, advice = "Severe", 0.91, "Expect significant delays; avoid this corridor if possible."

    return {
        "level": level,
        "congestion_index": round(min(score + (adjusted / 5000), 0.99), 2),
        "adjusted_vehicle_estimate": round(adjusted),
        "advice": advice,
        "model_note": "Illustrative baseline. Train and validate an ML model before real-world use."
    }
