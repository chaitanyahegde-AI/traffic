"""Example training script for a real, labelled traffic dataset.

Expected CSV columns:
hour, day_of_week, vehicle_count, congestion_level
congestion_level labels: Low, Moderate, High, Severe

Run: python ml/train_model.py --csv data/traffic.csv
"""
import argparse
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from pathlib import Path

FEATURES = ["hour", "day_of_week", "vehicle_count"]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to labelled traffic CSV")
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    required = FEATURES + ["congestion_level"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns: {missing}")

    df = df[required].dropna()
    encoder = LabelEncoder()
    y = encoder.fit_transform(df["congestion_level"].astype(str))
    X = df[FEATURES]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    model = RandomForestClassifier(n_estimators=250, random_state=42, class_weight="balanced")
    model.fit(X_train, y_train)
    print(classification_report(y_test, model.predict(X_test), target_names=encoder.classes_))

    out = Path(__file__).resolve().parent / "traffic_model.joblib"
    joblib.dump({"model": model, "encoder": encoder, "features": FEATURES}, out)
    print(f"Saved model: {out}")

if __name__ == "__main__":
    main()
