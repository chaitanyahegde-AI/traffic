"""Train and compare congestion-level classifiers with a chronological split.

Models compared
  1. Historical-average baseline: most frequent level for (location, hour, weekday/weekend) in training data.
  2. Random Forest (scikit-learn).
  3. XGBoost (falls back to scikit-learn HistGradientBoosting if xgboost is not installed).

The model with the best VALIDATION macro-F1 is saved as the deployed model. All models are
reported on the held-out TEST period, which is strictly later in time than train and validation.

Run directly:  python -m ml.train_model --csv data/traffic_india_synthetic.csv
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

import terminal_ui as ui

from .dataset import chronological_split, prepare_dataframe
from .locations import CONGESTION_LEVELS, LOCATION_BY_ID

CATEGORICAL = ["city", "location_id"]
NUMERIC = ["hour", "day_of_week", "month", "is_weekend", "is_holiday", "rain_mm", "vehicle_count", "vc_ratio"]
FEATURES = CATEGORICAL + NUMERIC


def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Volume/capacity ratio: vehicles per hour divided by the corridor's capacity.

    The standard traffic-engineering measure of loading. Without it a model must infer each
    corridor's capacity from its name, which gets harder as more corridors are added."""
    capacity = df["location_id"].map({k: v["capacity_vph"] for k, v in LOCATION_BY_ID.items()})
    return df.assign(vc_ratio=(df["vehicle_count"] / capacity).round(4))
LABEL_TO_INT = {lvl: i for i, lvl in enumerate(CONGESTION_LEVELS)}


class HistoricalBaseline:
    """Predicts the most common congestion level seen for the same location, hour and day type."""

    name = "Historical average (baseline)"

    def fit(self, X: pd.DataFrame, y: np.ndarray):
        frame = X[["location_id", "hour", "is_weekend"]].copy()
        frame["y"] = y
        self.lookup_ = frame.groupby(["location_id", "hour", "is_weekend"])["y"].agg(lambda s: s.mode().iloc[0]).to_dict()
        self.default_ = int(pd.Series(y).mode().iloc[0])
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        keys = zip(X["location_id"], X["hour"], X["is_weekend"])
        return np.array([self.lookup_.get(k, self.default_) for k in keys])


def _preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        [("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL)],
        remainder="passthrough", verbose_feature_names_out=False,
    )


def build_models(fast: bool = False) -> dict:
    n_trees = 40 if fast else 150
    models = {
        "Random Forest": Pipeline([
            ("prep", _preprocessor()),
            ("clf", RandomForestClassifier(n_estimators=n_trees, max_depth=22, min_samples_leaf=3,
                                           class_weight="balanced_subsample", n_jobs=-1, random_state=42)),
        ]),
    }
    try:
        from xgboost import XGBClassifier
        models["XGBoost"] = Pipeline([
            ("prep", _preprocessor()),
            ("clf", XGBClassifier(n_estimators=80 if fast else 350, max_depth=7, learning_rate=0.08,
                                  subsample=0.9, colsample_bytree=0.9, tree_method="hist",
                                  eval_metric="mlogloss", n_jobs=-1, random_state=42)),
        ])
    except ImportError:  # keeps the project runnable if xgboost cannot be installed
        models["Gradient Boosting (HistGB)"] = Pipeline([
            ("prep", _preprocessor()),
            ("clf", HistGradientBoostingClassifier(max_iter=80 if fast else 300, learning_rate=0.08, random_state=42)),
        ])
    return models


def _metrics(y_true, y_pred) -> dict:
    labels = list(range(len(CONGESTION_LEVELS)))
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", labels=labels, zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", labels=labels, zero_division=0)), 4),
        "macro_precision": round(float(np.mean(p)), 4),
        "macro_recall": round(float(np.mean(r)), 4),
        "per_class": {lvl: {"precision": round(float(p[i]), 4), "recall": round(float(r[i]), 4),
                            "f1": round(float(f[i]), 4), "support": int(s[i])}
                      for i, lvl in enumerate(CONGESTION_LEVELS)},
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }


def _feature_importance(pipeline: Pipeline) -> dict:
    clf = pipeline.named_steps["clf"]
    if not hasattr(clf, "feature_importances_"):
        return {}
    names = pipeline.named_steps["prep"].get_feature_names_out()
    grouped: dict[str, float] = {}
    for name, value in zip(names, clf.feature_importances_):
        base = next((c for c in CATEGORICAL if name.startswith(c + "_")), name)  # fold one-hot columns back
        grouped[base] = grouped.get(base, 0.0) + float(value)
    total = sum(grouped.values()) or 1.0
    return {k: round(v / total, 4) for k, v in sorted(grouped.items(), key=lambda kv: -kv[1])}


def train_and_evaluate(df: pd.DataFrame, model_dir: Path, fast: bool = False, dataset_note: str = "") -> dict:
    """Train all models, pick the best on validation, save model + metrics. Returns the metrics dict."""
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    train, val, test = chronological_split(add_engineered_features(df))
    y = {name: part["congestion_level"].map(LABEL_TO_INT).to_numpy() for name, part in
         (("train", train), ("val", val), ("test", test))}

    ui.info(f"Chronological split · train {len(train):,} · validation {len(val):,} · test {len(test):,} rows")
    results, fitted = [], {}
    candidates = {"Historical average (baseline)": HistoricalBaseline(), **build_models(fast)}
    for name, model in candidates.items():
        with ui.task(f"Training {name}") as step:
            t0 = time.perf_counter()
            model.fit(train[FEATURES], y["train"])
            fit_seconds = time.perf_counter() - t0
            val_pred = model.predict(val[FEATURES])
            step["detail"] = f"validation macro-F1 {f1_score(y['val'], val_pred, average='macro'):.3f}"
        t0 = time.perf_counter()
        test_pred = model.predict(test[FEATURES])
        predict_ms = (time.perf_counter() - t0) / max(len(test), 1) * 1000
        fitted[name] = model
        results.append({
            "name": name,
            "is_baseline": isinstance(model, HistoricalBaseline),
            "fit_seconds": round(fit_seconds, 2),
            "predict_ms_per_row": round(predict_ms, 4),
            "validation": _metrics(y["val"], val_pred),
            "test": _metrics(y["test"], test_pred),
            "feature_importance": _feature_importance(model) if isinstance(model, Pipeline) else {},
        })

    ml_results = [r for r in results if not r["is_baseline"]]
    best = max(ml_results, key=lambda r: r["validation"]["macro_f1"])
    joblib.dump({"model": fitted[best["name"]], "model_name": best["name"], "features": FEATURES,
                 "levels": CONGESTION_LEVELS}, model_dir / "model.joblib")

    def span(part):
        return {"start": str(part["timestamp"].min()), "end": str(part["timestamp"].max()), "rows": int(len(part))}

    metrics = {
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "selected_model": best["name"],
        "selection_rule": "Highest macro-F1 on the validation period",
        "dataset_note": dataset_note,
        "features": FEATURES,
        "levels": CONGESTION_LEVELS,
        "split": {"train": span(train), "validation": span(val), "test": span(test)},
        "test_class_distribution": test["congestion_level"].value_counts().reindex(CONGESTION_LEVELS, fill_value=0).to_dict(),
        "models": results,
    }
    (model_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    ui.rule("Test-period macro-F1 (unseen future data)")
    for r in results:
        ui.metric_bar(r["name"], r["test"]["macro_f1"], best=r["name"] == best["name"])
    ui.ok(f"Deployed {best['name']}", f"accuracy {best['test']['accuracy']:.3f} · macro-F1 {best['test']['macro_f1']:.3f}")
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", required=True, help="Dataset CSV (see docs/DATASET.md for columns)")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "artifacts"))
    parser.add_argument("--fast", action="store_true", help="Fewer trees, for quick experiments")
    args = parser.parse_args()
    ui.enable()
    df = prepare_dataframe(pd.read_csv(args.csv))
    train_and_evaluate(df, Path(args.out), fast=args.fast, dataset_note=f"Trained from {args.csv}")


if __name__ == "__main__":
    main()
