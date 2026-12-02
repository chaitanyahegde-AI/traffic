"""Dataset generation and preparation.

IMPORTANT — DATA PROVENANCE
---------------------------
`generate_synthetic_dataset()` creates a SYNTHETIC hourly traffic dataset for 15 real
corridors in Bengaluru, Mumbai and Delhi. Its patterns (weekday AM/PM peaks, weekend
dips, monsoon rain slowdowns, Delhi winter fog, festival holidays, random incidents) are
modelled on widely reported urban traffic behaviour, but the numbers are simulated. They are
NOT measurements and must be labelled as synthetic in any report.

`prepare_dataframe()` accepts either that synthetic data or a REAL dataset with the same
columns (see docs/DATASET.md), and derives the calendar/label columns the model needs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .locations import CITIES, LOCATIONS, LOCATION_BY_ID, is_holiday, level_from_speed_ratio

COLUMNS = [
    "timestamp", "city", "location_id", "location_name", "road_type", "hour", "day_of_week",
    "month", "is_weekend", "is_holiday", "rain_mm", "vehicle_count", "avg_speed_kmph",
    "congestion_level",
]


def _demand_profile(hours: np.ndarray, weekend: np.ndarray, friday: np.ndarray, am: float, pm: float) -> np.ndarray:
    """Volume/capacity ratio by hour of day: night trough, daytime plateau, AM and PM peaks."""
    day = 1 / (1 + np.exp(-(hours - 6.5) * 1.5)) * 1 / (1 + np.exp((hours - 22.5) * 1.2))
    am_amp = np.where(weekend, 0.05, 0.42)
    pm_amp = np.where(weekend, 0.30, 0.48) + np.where(friday, 0.07, 0.0)
    plateau = np.where(weekend, 0.52, 0.62)
    return (0.05 + plateau * day
            + am_amp * np.exp(-((hours - am) / 1.8) ** 2)
            + pm_amp * np.exp(-((hours - (pm + np.where(weekend, 0.5, 0.0))) / 2.2) ** 2))


def _city_rain(city: str, index: pd.DatetimeIndex, rng: np.random.Generator) -> np.ndarray:
    """City-level hourly rainfall (mm). Same value for every corridor in the city at a given hour."""
    cfg = CITIES[city]
    days = pd.DatetimeIndex(index.normalize().unique())
    monsoon = days.month.isin(cfg["monsoon_months"])
    rainy_day = rng.random(len(days)) < np.where(monsoon, cfg["rain_day_prob"], cfg["dry_rain_day_prob"])
    day_lookup = pd.Series(rainy_day, index=days)
    is_rainy = day_lookup.reindex(index.normalize()).to_numpy()
    # Afternoon/evening convective bias
    hour_bias = 0.25 + 0.25 * np.exp(-((index.hour.to_numpy() - 17) / 4.0) ** 2)
    raining = is_rainy & (rng.random(len(index)) < hour_bias)
    amount = rng.gamma(1.4, cfg["rain_mean_mm"] / 1.4, len(index))
    return np.round(np.where(raining, amount, 0.0), 1)


def generate_synthetic_dataset(start: str = "2024-01-01", end: str = "2025-06-30 23:00", seed: int = 42) -> pd.DataFrame:
    """Simulate hourly traffic for every corridor between `start` and `end` (inclusive)."""
    rng = np.random.default_rng(seed)
    index = pd.date_range(start, end, freq="h")
    hours = index.hour.to_numpy()
    dow = index.day_of_week.to_numpy()
    months = index.month.to_numpy()
    holiday = np.array([is_holiday(d) for d in index.date])
    weekend_like = (dow >= 5) | holiday
    friday = (dow == 4) & ~holiday
    years_elapsed = (index - index[0]).days.to_numpy() / 365.0
    # Seasonal demand: festive Oct–Dec busier, school-vacation May lighter.
    season = np.select([np.isin(months, [10, 11, 12]), months == 5], [1.05, 0.93], 1.0)

    rain_by_city = {city: _city_rain(city, index, rng) for city in CITIES}
    frames = []
    for loc in LOCATIONS:
        cfg = CITIES[loc["city"]]
        rain = rain_by_city[loc["city"]]
        ratio = _demand_profile(hours, weekend_like, friday, cfg["am_peak"], cfg["pm_peak"])
        ratio = ratio * loc["demand_factor"] * season * (1 + 0.04 * years_elapsed) * np.where(holiday, 0.85, 1.0)
        ratio *= rng.lognormal(0, 0.09, len(index))
        vehicles = np.round(loc["capacity_vph"] * ratio).astype(int)

        vc = vehicles / loc["capacity_vph"]
        speed_ratio = 1.0 / (1.0 + 1.0 * vc ** 4)                   # BPR-style volume-delay curve
        speed_ratio /= 1.0 + 0.025 * rain                             # rain slowdown
        if loc["city"] == "Delhi":                                    # winter morning fog
            fog = np.isin(months, [12, 1]) & (hours >= 5) & (hours <= 10) & (rng.random(len(index)) < 0.35)
            speed_ratio *= np.where(fog, 0.8, 1.0)
        incident = rng.random(len(index)) < 0.015                     # breakdowns, waterlogging, VIP movement
        speed_ratio *= np.where(incident, rng.uniform(0.45, 0.8, len(index)), 1.0)
        speed_ratio *= rng.normal(1.0, 0.05, len(index))
        speed_ratio = np.clip(speed_ratio, 0.05, 1.0)

        frames.append(pd.DataFrame({
            "timestamp": index,
            "location_id": loc["location_id"],
            "rain_mm": rain,
            "vehicle_count": vehicles,
            "avg_speed_kmph": np.round(loc["free_flow_kmph"] * speed_ratio, 1),
        }))
    return prepare_dataframe(pd.concat(frames, ignore_index=True))


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Validate a raw dataset and derive calendar features and congestion labels.

    Required columns: timestamp, location_id, vehicle_count, avg_speed_kmph.
    Optional: rain_mm (defaults to 0), congestion_level (derived from speed if absent).
    """
    required = ["timestamp", "location_id", "vehicle_count", "avg_speed_kmph"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    unknown = sorted(set(df["location_id"]) - set(LOCATION_BY_ID))
    if unknown:
        raise ValueError(f"Unknown location_id values (add them to ml/locations.py): {unknown[:5]}")

    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.dropna(subset=required).sort_values(["timestamp", "location_id"]).reset_index(drop=True)
    meta = pd.DataFrame(LOCATIONS).set_index("location_id")
    df["city"] = df["location_id"].map(meta["city"])
    df["location_name"] = df["location_id"].map(meta["name"])
    df["road_type"] = df["location_id"].map(meta["road_type"])
    df["hour"] = df["timestamp"].dt.hour
    df["day_of_week"] = df["timestamp"].dt.day_of_week
    df["month"] = df["timestamp"].dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    dates = df["timestamp"].dt.date
    holiday_map = {d: int(is_holiday(d)) for d in dates.unique()}
    df["is_holiday"] = dates.map(holiday_map).astype(int)
    df["rain_mm"] = df["rain_mm"].fillna(0.0) if "rain_mm" in df.columns else 0.0
    if "congestion_level" not in df.columns:
        ratio = df["avg_speed_kmph"] / df["location_id"].map(meta["free_flow_kmph"])
        df["congestion_level"] = ratio.map(level_from_speed_ratio)
    return df[COLUMNS]


def chronological_split(df: pd.DataFrame, train_frac: float = 0.70, val_frac: float = 0.15):
    """Split by time (never shuffled) so the model is always evaluated on the future."""
    times = np.sort(df["timestamp"].unique())
    t_val = times[int(len(times) * train_frac)]
    t_test = times[int(len(times) * (train_frac + val_frac))]
    train = df[df["timestamp"] < t_val]
    val = df[(df["timestamp"] >= t_val) & (df["timestamp"] < t_test)]
    test = df[df["timestamp"] >= t_test]
    return train, val, test
