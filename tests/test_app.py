"""Automated tests. Run from the project root:  python -m pytest -q

They build a small 60-day synthetic dataset in a temporary folder, so they never touch
your real traffic.db, dataset or trained model.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402
from ml.dataset import chronological_split, generate_synthetic_dataset, prepare_dataframe  # noqa: E402
from ml.locations import CONGESTION_LEVELS, LOCATIONS, is_holiday, level_from_speed_ratio  # noqa: E402


@pytest.fixture(scope="session")
def grid_path(tmp_path_factory):
    from fake_roads import make_grid
    return make_grid(tmp_path_factory.mktemp("roads") / "grid.npz")


@pytest.fixture(scope="session")
def client(tmp_path_factory, grid_path):
    tmp = tmp_path_factory.mktemp("traffic")
    app = create_app({
        "DATA_CSV": tmp / "data.csv", "MODEL_DIR": tmp / "model", "DB_PATH": tmp / "test.db",
        "ROADS_PATH": grid_path,
        "SYNTHETIC_KWARGS": {"start": "2024-01-01", "end": "2024-03-01 23:00"}, "FAST_TRAINING": True,
        "TESTING": True,
    })
    return app.test_client()


# ----------------------------------------------------------------- data & ML
def test_synthetic_dataset_schema_and_labels():
    df = generate_synthetic_dataset("2024-01-01", "2024-01-07 23:00")
    assert len(df) == 7 * 24 * len(LOCATIONS)
    assert set(df["congestion_level"]) <= set(CONGESTION_LEVELS)
    assert df["vehicle_count"].min() >= 0 and df["avg_speed_kmph"].gt(0).all()
    assert set(df["city"]) == {"Bengaluru", "Mumbai", "Delhi"}


def test_label_thresholds():
    assert level_from_speed_ratio(0.9) == "Low"
    assert level_from_speed_ratio(0.6) == "Moderate"
    assert level_from_speed_ratio(0.4) == "High"
    assert level_from_speed_ratio(0.1) == "Severe"


def test_holidays():
    from datetime import date
    assert is_holiday(date(2025, 1, 26)) and is_holiday(date(2024, 11, 1))
    assert not is_holiday(date(2025, 1, 27))


def test_chronological_split_has_no_overlap():
    df = generate_synthetic_dataset("2024-01-01", "2024-01-20 23:00")
    train, val, test = chronological_split(df)
    assert train["timestamp"].max() < val["timestamp"].min()
    assert val["timestamp"].max() < test["timestamp"].min()
    assert len(train) + len(val) + len(test) == len(df)


def test_prepare_dataframe_accepts_real_style_csv():
    raw = pd.DataFrame({"timestamp": ["2025-02-03 09:00", "2025-02-03 03:00"],
                        "location_id": ["del-ito", "del-ito"], "vehicle_count": [7000, 500],
                        "avg_speed_kmph": [10.0, 44.0]})
    out = prepare_dataframe(raw)
    assert list(out["congestion_level"]) == ["Low", "Severe"]  # sorted by time: 03:00 first
    assert out["rain_mm"].eq(0).all()
    with pytest.raises(ValueError):
        prepare_dataframe(raw.drop(columns=["avg_speed_kmph"]))


# ----------------------------------------------------------------------- web
@pytest.mark.parametrize("url", ["/", "/dashboard", "/predict", "/analysis", "/history", "/models", "/reports", "/about"])
def test_pages_render(client, url):
    assert client.get(url).status_code == 200


def test_dashboard_and_analysis_api(client):
    d = client.get("/api/dashboard?city=Mumbai").get_json()
    assert d["kpis"]["locations"] == 5 and list(d["levels"]) == CONGESTION_LEVELS
    a = client.get("/api/analysis?location=blr-silk-board").get_json()
    assert len(a["heatmap"]) == 7 * 24
    assert client.get("/api/dashboard?city=Chennai").status_code == 400


def test_predict_and_history_flow(client):
    client.delete("/api/history")
    r = client.post("/api/predict", json={"location_id": "blr-silk-board", "travel_date": "2026-12-03",
                                          "hour": 18, "vehicle_count": 7500, "rain_mm": 4})
    assert r.status_code == 200
    body = r.get_json()
    assert body["level"] in CONGESTION_LEVELS
    assert abs(sum(body["probabilities"].values()) - 1) < 0.01
    assert 0 <= body["congestion_index"] <= 1

    rows = client.get("/api/history").get_json()
    assert len(rows) == 1 and rows[0]["location_id"] == "blr-silk-board"
    assert client.delete(f"/api/history/{rows[0]['id']}").status_code == 200
    assert client.get("/api/history").get_json() == []


@pytest.mark.parametrize("payload", [
    {"location_id": "nowhere", "travel_date": "2026-01-01", "hour": 9, "vehicle_count": 100},
    {"location_id": "del-ito", "travel_date": "not-a-date", "hour": 9, "vehicle_count": 100},
    {"location_id": "del-ito", "travel_date": "2026-01-01", "hour": 24, "vehicle_count": 100},
    {"location_id": "del-ito", "travel_date": "2026-01-01", "hour": 9, "vehicle_count": -5},
    {"location_id": "del-ito", "travel_date": "2026-01-01", "hour": 9, "vehicle_count": 100, "rain_mm": "lots"},
])
def test_predict_rejects_bad_input(client, payload):
    r = client.post("/api/predict", json=payload)
    assert r.status_code == 400 and "error" in r.get_json()


def test_reports(client):
    client.post("/api/predict", json={"location_id": "mum-weh-andheri", "travel_date": "2026-12-05",
                                      "hour": 9, "vehicle_count": 9000})
    csv = client.get("/reports/predictions.csv")
    assert csv.mimetype == "text/csv" and b"Western Express Highway" in csv.data
    assert client.get("/reports/locations.csv?city=Delhi").data.count(b"\n") == 6  # header + 5 corridors
    assert b"Random Forest" in client.get("/reports/model_comparison.csv").data
    pdf = client.get("/reports/report.pdf")
    assert pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF")


def test_metrics_file(client):
    m = client.get("/api/models").get_json()
    names = [x["name"] for x in m["models"]]
    assert "Random Forest" in names and len(names) == 3
    assert m["selected_model"] in names
    json.dumps(m)  # serialisable


# ------------------------------------------------------------------- routing
def test_fastest_differs_from_shortest_at_night(grid_path):
    """Row 3 is a residential street (straight, slow); row 0 is a primary road (detour, fast)."""
    from routing.router import Router
    r = Router(grid_path)
    res = r.route((12.9025, 77.53), (12.9025, 77.71), hour=3, weekend=False)
    fast, short = res["fastest"], res["shortest"]
    assert not res["same_route"]
    assert fast["minutes"] < short["minutes"]
    assert fast["distance_km"] > short["distance_km"]
    assert any(step["name"] in ("Cross Road 0", "Cross Road 6") for step in fast["steps"])  # uses a primary road


def test_rush_hour_and_rain_are_slower(grid_path):
    from routing.router import Router
    r = Router(grid_path)
    night = r.route((12.90, 77.53), (13.04, 77.70), 3, False)["fastest"]["minutes"]
    peak = r.route((12.90, 77.53), (13.04, 77.70), 9, False)["fastest"]["minutes"]
    rainy = r.route((12.90, 77.53), (13.04, 77.70), 9, False, rain_mm=20)["fastest"]["minutes"]
    assert night < peak < rainy


def test_route_api(client):
    body = {"from": {"lat": 12.9025, "lon": 77.53}, "to": {"lat": 12.9025, "lon": 77.71},
            "travel_date": "2026-12-03", "hour": 18, "rain_mm": 0}
    r = client.post("/api/route", json=body)
    assert r.status_code == 200
    d = r.get_json()
    for key in ("fastest", "shortest"):
        assert len(d[key]["minutes_by_hour"]) == 24
        assert d[key]["segments"] and d[key]["segments"][0]["level"] in CONGESTION_LEVELS
    assert d["fastest"]["minutes"] <= d["shortest"]["minutes"]
    assert client.post("/api/route", json={**body, "to": {"lat": 15.0, "lon": 75.0}}).status_code == 400
    assert client.post("/api/route", json={"from": body["from"]}).status_code == 400


def test_place_search(client):
    places = client.get("/api/route/places?q=silk").get_json()
    assert any(p["name"] == "Silk Board Junction" for p in places)
    roads = client.get("/api/route/places?q=Main Road 1").get_json()
    assert any(p["kind"] == "road" for p in roads)


def test_road_build_status(client):
    st = client.get("/api/route/build").get_json()
    assert st["ready"] is True and st["running"] is False


def test_day_outlook(client):
    d = client.get("/api/predict/day?location=blr-silk-board&date=2026-12-16").get_json()
    assert len(d["hours"]) == 24
    assert 6 <= d["best_hour"] <= 22 and 0 <= d["worst_hour"] <= 23
    assert all(h["level"] in CONGESTION_LEVELS for h in d["hours"])
    assert client.get("/api/predict/day?location=blr-silk-board&date=bad").status_code == 400


def test_volume_capacity_feature():
    from ml.train_model import FEATURES, add_engineered_features
    import pandas as pd
    df = add_engineered_features(pd.DataFrame({"location_id": ["blr-silk-board"], "vehicle_count": [3250]}))
    assert "vc_ratio" in FEATURES and df["vc_ratio"].iloc[0] == 0.5  # Silk Board capacity is 6,500 veh/hr
