"""SQLite schema, data loading and analytics queries.

Tables (see docs/DATABASE_SCHEMA.md):
  locations        - corridor metadata
  traffic_records  - hourly historical observations (the dataset)
  predictions      - every prediction made through the web app
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from ml.locations import CONGESTION_LEVELS, LOCATIONS

SCHEMA = """
CREATE TABLE IF NOT EXISTS locations (
    location_id     TEXT PRIMARY KEY,
    city            TEXT NOT NULL,
    name            TEXT NOT NULL,
    road_type       TEXT NOT NULL,
    capacity_vph    INTEGER NOT NULL,
    free_flow_kmph  REAL NOT NULL,
    lat             REAL,
    lon             REAL
);
CREATE TABLE IF NOT EXISTS traffic_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp        TEXT NOT NULL,
    city             TEXT NOT NULL,
    location_id      TEXT NOT NULL REFERENCES locations(location_id),
    location_name    TEXT NOT NULL,
    road_type        TEXT NOT NULL,
    hour             INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    day_of_week      INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    month            INTEGER NOT NULL,
    is_weekend       INTEGER NOT NULL,
    is_holiday       INTEGER NOT NULL,
    rain_mm          REAL NOT NULL DEFAULT 0,
    vehicle_count    INTEGER NOT NULL,
    avg_speed_kmph   REAL NOT NULL,
    congestion_level TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_records_loc_time ON traffic_records(location_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_records_city_hour ON traffic_records(city, hour);
CREATE TABLE IF NOT EXISTS predictions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at       TEXT NOT NULL,
    city             TEXT NOT NULL,
    location_id      TEXT NOT NULL,
    location_name    TEXT NOT NULL,
    travel_date      TEXT NOT NULL,
    hour             INTEGER NOT NULL,
    day_of_week      INTEGER NOT NULL,
    vehicle_count    INTEGER NOT NULL,
    rain_mm          REAL NOT NULL,
    predicted_level  TEXT NOT NULL,
    confidence       REAL NOT NULL,
    congestion_index REAL NOT NULL,
    model_name       TEXT NOT NULL
);
"""

CONGESTED = "congestion_level IN ('High','Severe')"


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------ setup
    def init_schema(self):
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.executemany(
                "INSERT OR REPLACE INTO locations VALUES (:location_id,:city,:name,:road_type,:capacity_vph,:free_flow_kmph,:lat,:lon)",
                LOCATIONS,
            )

    def record_count(self) -> int:
        with self.connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM traffic_records").fetchone()[0]

    def load_records(self, df: pd.DataFrame):
        """Replace the traffic_records table contents with the given (prepared) dataframe."""
        out = df.copy()
        out["timestamp"] = pd.to_datetime(out["timestamp"]).dt.strftime("%Y-%m-%d %H:%M:%S")
        with self.connect() as conn:
            conn.execute("DELETE FROM traffic_records")
            out.to_sql("traffic_records", conn, if_exists="append", index=False, chunksize=20000)

    # ------------------------------------------------------------ predictions
    def add_prediction(self, row: dict) -> int:
        cols = ["created_at", "city", "location_id", "location_name", "travel_date", "hour", "day_of_week",
                "vehicle_count", "rain_mm", "predicted_level", "confidence", "congestion_index", "model_name"]
        with self.connect() as conn:
            cur = conn.execute(
                f"INSERT INTO predictions({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                [row[c] for c in cols],
            )
            return cur.lastrowid

    def list_predictions(self, city: str | None = None, level: str | None = None, limit: int | None = 200) -> list[dict]:
        sql, args = "SELECT * FROM predictions WHERE 1=1", []
        if city:
            sql += " AND city = ?"; args.append(city)
        if level:
            sql += " AND predicted_level = ?"; args.append(level)
        sql += " ORDER BY id DESC"
        if limit:
            sql += " LIMIT ?"; args.append(int(limit))
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(sql, args)]

    def delete_prediction(self, pred_id: int) -> bool:
        with self.connect() as conn:
            return conn.execute("DELETE FROM predictions WHERE id = ?", (pred_id,)).rowcount > 0

    def clear_predictions(self) -> int:
        with self.connect() as conn:
            return conn.execute("DELETE FROM predictions").rowcount

    # -------------------------------------------------------------- analytics
    def _rows(self, sql: str, args=()) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(sql, args)]

    @staticmethod
    def _where(city: str | None = None, location_id: str | None = None, prefix: str = "WHERE"):
        clauses, args = [], []
        if city:
            clauses.append("city = ?"); args.append(city)
        if location_id:
            clauses.append("location_id = ?"); args.append(location_id)
        return (f"{prefix} " + " AND ".join(clauses)) if clauses else "", args

    def kpis(self, city: str | None = None) -> dict:
        where, args = self._where(city)
        base = self._rows(f"""
            SELECT COUNT(*) AS records, MIN(timestamp) AS start, MAX(timestamp) AS end,
                   COUNT(DISTINCT location_id) AS locations, ROUND(AVG(avg_speed_kmph),1) AS avg_speed,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested,
                   CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS avg_vehicles
            FROM traffic_records {where}""", args)[0]
        worst = self._rows(f"""
            SELECT location_name, city, ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct
            FROM traffic_records {where} GROUP BY location_id ORDER BY pct DESC LIMIT 1""", args)
        where_wd, args_wd = self._where(city, prefix="AND")
        peak = self._rows(f"""
            SELECT hour, CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS vehicles FROM traffic_records
            WHERE is_weekend = 0 {where_wd} GROUP BY hour ORDER BY vehicles DESC LIMIT 1""", args_wd)
        base["worst_location"] = worst[0] if worst else None
        base["peak_hour"] = peak[0] if peak else None
        return base

    def hourly_profile(self, city: str | None = None, location_id: str | None = None) -> list[dict]:
        """Average weekday and weekend volume/speed by hour, per city (or for one location)."""
        where, args = self._where(city, location_id)
        return self._rows(f"""
            SELECT city, hour, is_weekend, CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS vehicles, ROUND(AVG(avg_speed_kmph),1) AS speed,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested
            FROM traffic_records {where} GROUP BY city, hour, is_weekend ORDER BY city, is_weekend, hour""", args)

    def level_distribution(self, city: str | None = None, location_id: str | None = None) -> dict:
        where, args = self._where(city, location_id)
        rows = self._rows(f"SELECT congestion_level AS level, COUNT(*) AS n FROM traffic_records {where} GROUP BY congestion_level", args)
        counts = {r["level"]: r["n"] for r in rows}
        return {lvl: counts.get(lvl, 0) for lvl in CONGESTION_LEVELS}

    def city_comparison(self) -> list[dict]:
        return self._rows(f"""
            SELECT city, ROUND(AVG(avg_speed_kmph),1) AS avg_speed, CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS avg_vehicles,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested,
                   ROUND(100.0*AVG(CASE WHEN congestion_level='Severe' THEN 1 ELSE 0 END),1) AS pct_severe
            FROM traffic_records GROUP BY city ORDER BY pct_congested DESC""")

    def location_summary(self, city: str | None = None) -> list[dict]:
        where, args = self._where(city)
        rows = self._rows(f"""
            SELECT location_id, location_name, city, road_type, ROUND(AVG(avg_speed_kmph),1) AS avg_speed,
                   CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS avg_vehicles,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested,
                   ROUND(100.0*AVG(CASE WHEN congestion_level='Severe' THEN 1 ELSE 0 END),1) AS pct_severe
            FROM traffic_records {where} GROUP BY location_id ORDER BY pct_congested DESC""", args)
        peaks = self._rows(f"""
            SELECT location_id, hour, AVG(avg_speed_kmph) AS s FROM traffic_records
            WHERE is_weekend = 0 {self._where(city, prefix='AND')[0]} GROUP BY location_id, hour""", args)
        slowest: dict[str, tuple] = {}
        for p in peaks:
            if p["location_id"] not in slowest or p["s"] < slowest[p["location_id"]][1]:
                slowest[p["location_id"]] = (p["hour"], p["s"])
        for r in rows:
            hour, speed = slowest.get(r["location_id"], (None, None))
            r["worst_hour"], r["worst_hour_speed"] = hour, round(speed, 1) if speed is not None else None
        return rows

    def heatmap(self, city: str | None = None, location_id: str | None = None) -> list[dict]:
        """% of congested hours for every (day_of_week, hour) cell."""
        where, args = self._where(city, location_id)
        return self._rows(f"""
            SELECT day_of_week, hour, ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct,
                   ROUND(AVG(avg_speed_kmph),1) AS speed
            FROM traffic_records {where} GROUP BY day_of_week, hour""", args)

    def monthly_trend(self, city: str | None = None, location_id: str | None = None) -> list[dict]:
        where, args = self._where(city, location_id)
        return self._rows(f"""
            SELECT city, substr(timestamp,1,7) AS year_month, ROUND(AVG(avg_speed_kmph),1) AS speed,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested
            FROM traffic_records {where} GROUP BY city, year_month ORDER BY year_month""", args)

    def rain_impact(self, city: str | None = None, location_id: str | None = None) -> list[dict]:
        """Speed and congestion by rainfall band, daytime hours (07-21) only to limit time-of-day confounding."""
        where, args = self._where(city, location_id, prefix="AND")
        return self._rows(f"""
            SELECT CASE WHEN rain_mm = 0 THEN '0 Dry'
                        WHEN rain_mm < 2.5 THEN '1 Light (<2.5 mm)'
                        WHEN rain_mm < 7.6 THEN '2 Moderate (2.5-7.6 mm)'
                        ELSE '3 Heavy (>=7.6 mm)' END AS band,
                   COUNT(*) AS hours, ROUND(AVG(avg_speed_kmph),1) AS speed,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested
            FROM traffic_records WHERE hour BETWEEN 7 AND 21 {where} GROUP BY band ORDER BY band""", args)

    def typical_volumes(self, city: str, is_weekend: int) -> dict:
        """{(location_id, hour): average vehicles/hour} for one city and day type."""
        rows = self._rows("""
            SELECT location_id, hour, CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS vehicles FROM traffic_records
            WHERE city = ? AND is_weekend = ? GROUP BY location_id, hour""", (city, is_weekend))
        return {(r["location_id"], r["hour"]): r["vehicles"] for r in rows}

    def typical_slot(self, location_id: str, hour: int, is_weekend: int) -> dict | None:
        rows = self._rows(f"""
            SELECT COUNT(*) AS n, CAST(ROUND(AVG(vehicle_count)) AS INTEGER) AS vehicles, ROUND(AVG(avg_speed_kmph),1) AS speed,
                   ROUND(100.0*AVG(CASE WHEN {CONGESTED} THEN 1 ELSE 0 END),1) AS pct_congested
            FROM traffic_records WHERE location_id = ? AND hour = ? AND is_weekend = ?""", (location_id, hour, is_weekend))
        return rows[0] if rows and rows[0]["n"] else None
