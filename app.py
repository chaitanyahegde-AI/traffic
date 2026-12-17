"""NammaRoute - Flask web application.

Run:  python app.py   then open http://127.0.0.1:5000
On first start the app generates the dataset, trains the models and fills the SQLite
database automatically (about 30-60 seconds). See README.md.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request

from database import Database
import numpy as np

from ml.locations import CITIES, CONGESTION_LEVELS, LOCATION_BY_ID, LOCATIONS, is_holiday
from ml.predictor import CongestionPredictor
from routing.landmarks import search_landmarks
from reports import build_pdf, to_csv
import terminal_ui as ui
from setup_data import dataset_info, default_paths, ensure_ready


def paint_map(msg: str) -> str:
    return ui.paint("[road map] ", ui.VIOLET) + msg

PREDICTION_CSV_COLUMNS = ["id", "created_at", "city", "location_name", "travel_date", "hour", "day_of_week",
                          "vehicle_count", "rain_mm", "predicted_level", "confidence", "congestion_index", "model_name"]
LOCATION_CSV_COLUMNS = ["location_name", "city", "road_type", "avg_speed", "avg_vehicles", "pct_congested",
                        "pct_severe", "worst_hour", "worst_hour_speed"]


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False  # keep Low -> Severe ordering in JSON responses
    app.config.update(default_paths())
    app.config["ROADS_PATH"] = Path(__file__).resolve().parent / "data" / "roads" / "bengaluru_roads.npz"
    app.config.update(config or {})

    ensure_ready(app.config, synthetic_kwargs=app.config.get("SYNTHETIC_KWARGS"), fast=app.config.get("FAST_TRAINING", False))
    db = Database(app.config["DB_PATH"])
    predictor = CongestionPredictor(Path(app.config["MODEL_DIR"]) / "model.joblib")
    _router = {}

    def get_router():
        """Load the Bengaluru road network once, on first use (takes a few seconds)."""
        if "r" not in _router:
            path = Path(app.config["ROADS_PATH"])
            if not path.exists():
                return None
            from routing.router import Router
            _router["r"] = Router(path)
        return _router["r"]

    # ---- one-time road-map download (runs in a background thread on first visit) ----
    build_state = {"running": False, "done": 0, "total": 1, "message": "", "error": None, "started": None}

    def start_road_build():
        if build_state["running"] or Path(app.config["ROADS_PATH"]).exists():
            return
        import threading

        def run():
            try:
                from routing.build_graph import build_road_network
                def log(msg, done, total):
                    build_state.update(message=msg, done=done, total=total)
                    ui.info(paint_map(msg))  # also visible in the terminal

                build_road_network(Path(app.config["ROADS_PATH"]), log=log)
            except ImportError:
                build_state["error"] = "The osmnx package is missing. Run: pip install -r requirements.txt, then restart the app."
            except Exception as exc:  # shown on the page so the user knows what happened
                build_state["error"] = str(exc)
            finally:
                build_state["running"] = False

        build_state.update(running=True, error=None, done=0, total=1, message="Starting download ...", started=time.time())
        threading.Thread(target=run, daemon=True).start()

    def hotspot_ratios(travel_date: date, hours, rain_mm: float) -> tuple[dict, dict]:
        """ML-predicted speed ratio (and level) at each Bengaluru hotspot for the given hours."""
        weekend = int(travel_date.weekday() >= 5 or is_holiday(travel_date))
        volumes = db.typical_volumes("Bengaluru", weekend)
        locs = [l["location_id"] for l in LOCATIONS if l["city"] == "Bengaluru"]
        keys = [(h, loc) for h in hours for loc in locs if (loc, h) in volumes]
        if not keys:
            return {}, {}
        proba = predictor.predict_proba([predictor.feature_row(loc, travel_date, h, volumes[(loc, h)], rain_mm) for h, loc in keys])
        from routing.router import LEVEL_RATIO
        ratios, levels = {}, {}
        for (h, loc), p in zip(keys, proba):
            ratios.setdefault(h, {})[loc] = float(np.dot(p, LEVEL_RATIO))
            levels.setdefault(h, {})[loc] = CONGESTION_LEVELS[int(np.argmax(p))]
        return ratios, levels

    def load_metrics() -> dict | None:
        path = Path(app.config["MODEL_DIR"]) / "metrics.json"
        return json.loads(path.read_text()) if path.exists() else None

    def city_arg() -> str | None:
        city = request.args.get("city") or None
        if city and city not in CITIES:
            abort(400, f"Unknown city: {city}")
        return city

    def location_arg() -> str | None:
        loc = request.args.get("location") or None
        if loc and loc not in LOCATION_BY_ID:
            abort(400, f"Unknown location: {loc}")
        return loc

    @app.context_processor
    def inject_globals():
        return {"cities": CITIES, "levels": CONGESTION_LEVELS, "dataset": dataset_info(app.config),
                "active": request.endpoint}

    # ------------------------------------------------------------------ pages
    @app.route("/dashboard")
    def dashboard():
        return render_template("dashboard.html")

    @app.route("/predict", methods=["GET"])
    def predict_page():
        return render_template("predict.html", today=date.today().isoformat(), model_name=predictor.model_name)

    @app.route("/analysis")
    def analysis_page():
        return render_template("analysis.html")

    @app.route("/history")
    def history_page():
        return render_template("history.html")

    @app.route("/models")
    def models_page():
        return render_template("models.html", metrics=load_metrics())

    @app.route("/reports")
    def reports_page():
        return render_template("reports.html")

    @app.route("/")
    def route_page():
        router = get_router()
        if router is None:
            start_road_build()
        return render_template("route.html", today=date.today().isoformat(), now_hour=datetime.now().hour,
                               roads_ready=router is not None,
                               bounds=router.bounds if router else None,
                               road_stats={"nodes": router.n_nodes, "edges": router.n_edges} if router else None)

    @app.route("/about")
    def about_page():
        return render_template("about.html", locations=LOCATIONS)

    # -------------------------------------------------------------------- API
    @app.route("/api/locations")
    def api_locations():
        return jsonify({"cities": {k: v["label"] for k, v in CITIES.items()}, "locations": LOCATIONS})

    # Historical traffic data only changes when the dataset is rebuilt (on start-up), so the
    # aggregate views are computed once and kept in memory. This turns multi-second queries over
    # hundreds of thousands of rows into instant responses.
    _views: dict = {}
    _views_lock = threading.Lock()

    def dashboard_view(city):
        key = ("dashboard", city)
        if key not in _views:
            data = {"kpis": db.kpis(city), "hourly": db.hourly_profile(city), "levels": db.level_distribution(city),
                    "cities": db.city_comparison(), "top_locations": db.location_summary(city)[:6]}
            with _views_lock:
                _views[key] = data
        return _views[key]

    def analysis_view(city, loc):
        key = ("analysis", city, loc)
        if key not in _views:
            data = {"locations": db.location_summary(city), "heatmap": db.heatmap(city, loc),
                    "hourly": db.hourly_profile(city, loc), "monthly": db.monthly_trend(city, loc),
                    "rain": db.rain_impact(city, loc)}
            with _views_lock:
                _views[key] = data
        return _views[key]

    def warm_views():
        for city in [None, *CITIES]:
            dashboard_view(city)
            analysis_view(city, None)

    if not app.config.get("TESTING"):
        threading.Thread(target=warm_views, daemon=True).start()

    @app.route("/api/dashboard")
    def api_dashboard():
        return jsonify(dashboard_view(city_arg()))

    @app.route("/api/analysis")
    def api_analysis():
        return jsonify(analysis_view(city_arg(), location_arg()))

    @app.route("/api/predict", methods=["POST"])
    def api_predict():
        payload = request.get_json(silent=True) or request.form

        def parse(field, cast, message):
            try:
                return cast(str(payload.get(field, "")).strip())
            except (TypeError, ValueError):
                raise ValueError(message) from None

        try:
            location_id = str(payload.get("location_id", "")).strip()
            if location_id not in LOCATION_BY_ID:
                raise ValueError("Please choose a valid location.")
            travel_date = parse("travel_date", date.fromisoformat, "Please enter a valid travel date (YYYY-MM-DD).")
            hour = parse("hour", int, "Please choose an hour between 0 and 23.")
            vehicles = parse("vehicle_count", lambda v: int(float(v)), "Please enter the number of vehicles per hour.")
            rain = parse("rain_mm", lambda v: float(v or 0), "Rainfall must be a number (mm/hour).")
            if not 0 <= hour <= 23:
                raise ValueError("Hour must be between 0 and 23.")
            if not 0 <= vehicles <= 25000:
                raise ValueError("Vehicle count must be between 0 and 25,000 per hour.")
            if not 0 <= rain <= 200:
                raise ValueError("Rainfall must be between 0 and 200 mm/hour.")
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        loc = LOCATION_BY_ID[location_id]
        result = predictor.predict(location_id, travel_date, hour, vehicles, rain)
        pred_id = db.add_prediction({
            "created_at": datetime.now().isoformat(timespec="seconds"), "city": loc["city"],
            "location_id": location_id, "location_name": loc["name"], "travel_date": travel_date.isoformat(),
            "hour": hour, "day_of_week": travel_date.weekday(), "vehicle_count": vehicles, "rain_mm": rain,
            "predicted_level": result["level"], "confidence": result["confidence"],
            "congestion_index": result["congestion_index"], "model_name": result["model_name"],
        })
        typical = db.typical_slot(location_id, hour, int(travel_date.weekday() >= 5))
        return jsonify({"id": pred_id, "location": loc, "travel_date": travel_date.isoformat(), "hour": hour,
                        "typical": typical, **result})

    @app.route("/api/predict/day")
    def api_predict_day():
        """Congestion forecast for all 24 hours of one day on one corridor, using typical volumes."""
        loc = location_arg()
        if not loc:
            abort(400, "location is required")
        try:
            travel_date = date.fromisoformat(request.args.get("date", ""))
            rain = float(request.args.get("rain", 0) or 0)
        except ValueError:
            abort(400, "date must be YYYY-MM-DD and rain a number")
        weekend_like = int(travel_date.weekday() >= 5 or is_holiday(travel_date))
        volumes = db.typical_volumes(LOCATION_BY_ID[loc]["city"], weekend_like)
        hours = [h for h in range(24) if (loc, h) in volumes]
        if not hours:
            return jsonify({"error": "No historical data for this corridor"}), 404
        proba = predictor.predict_proba([predictor.feature_row(loc, travel_date, h, volumes[(loc, h)], rain) for h in hours])
        severity = np.array([0.1, 0.4, 0.7, 0.95])
        rows = [{"hour": h, "vehicles": volumes[(loc, h)], "level": CONGESTION_LEVELS[int(np.argmax(p))],
                 "congestion_index": round(float(np.dot(p, severity)), 3)} for h, p in zip(hours, proba)]
        daytime = [r for r in rows if 6 <= r["hour"] <= 22]
        best = min(daytime, key=lambda r: r["congestion_index"])
        worst = max(rows, key=lambda r: r["congestion_index"])
        return jsonify({"location": LOCATION_BY_ID[loc]["name"], "date": travel_date.isoformat(),
                        "hours": rows, "best_hour": best["hour"], "worst_hour": worst["hour"],
                        "congested_hours": sum(r["level"] in ("High", "Severe") for r in rows)})

    @app.route("/api/typical")
    def api_typical():
        loc = location_arg()
        if not loc:
            abort(400, "location is required")
        hour = request.args.get("hour", type=int)
        if hour is None or not 0 <= hour <= 23:
            abort(400, "hour must be 0-23")
        weekend = 1 if request.args.get("weekend") in ("1", "true") else 0
        return jsonify(db.typical_slot(loc, hour, weekend) or {})

    @app.route("/api/history")
    def api_history():
        level = request.args.get("level") or None
        if level and level not in CONGESTION_LEVELS:
            abort(400, "Unknown level")
        limit = request.args.get("limit", 200, type=int)
        return jsonify(db.list_predictions(city_arg(), level, limit))

    @app.route("/api/history/<int:pred_id>", methods=["DELETE"])
    def api_delete_prediction(pred_id: int):
        if not db.delete_prediction(pred_id):
            return jsonify({"error": "Not found"}), 404
        return jsonify({"deleted": pred_id})

    @app.route("/api/history", methods=["DELETE"])
    def api_clear_history():
        return jsonify({"deleted": db.clear_predictions()})

    @app.route("/api/route/build", methods=["GET", "POST"])
    def api_route_build():
        if request.method == "POST":
            start_road_build()
        elapsed = int(time.time() - build_state["started"]) if build_state["started"] else 0
        return jsonify({**build_state, "elapsed_s": elapsed, "ready": Path(app.config["ROADS_PATH"]).exists()})

    @app.route("/api/route/places")
    def api_route_places():
        q = request.args.get("q", "")
        router = get_router()
        roads = [{**r, "kind": "road"} for r in router.search_roads(q)] if router and q else []
        return jsonify(search_landmarks(q) + roads)

    @app.route("/api/route", methods=["POST"])
    def api_route():
        router = get_router()
        if router is None:
            return jsonify({"error": "Road network file is missing. Run: python -m routing.build_graph"}), 503
        payload = request.get_json(silent=True) or {}
        try:
            orig = (float(payload["from"]["lat"]), float(payload["from"]["lon"]))
            dest = (float(payload["to"]["lat"]), float(payload["to"]["lon"]))
            travel_date = date.fromisoformat(str(payload.get("travel_date", "")))
            hour = int(payload.get("hour", -1))
            rain = float(payload.get("rain_mm", 0) or 0)
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Please choose a start, a destination, a date and an hour."}), 400
        if not 0 <= hour <= 23 or not 0 <= rain <= 200:
            return jsonify({"error": "Hour must be 0-23 and rainfall 0-200 mm."}), 400
        (s_lat, s_lon), (e_lat, e_lon) = router.bounds
        for lat, lon in (orig, dest):
            if not (s_lat - 0.01 <= lat <= e_lat + 0.01 and s_lon - 0.01 <= lon <= e_lon + 0.01):
                return jsonify({"error": "Both points must be inside the Bengaluru map area."}), 400

        weekend = travel_date.weekday() >= 5 or is_holiday(travel_date)
        ratios, levels = hotspot_ratios(travel_date, range(24), rain)
        try:
            result = router.route(orig, dest, hour, weekend, rain, ratios.get(hour))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        for key in ("fastest", "shortest"):
            result[key]["minutes_by_hour"] = router.minutes_by_hour(result.pop(f"{key}_edges"), weekend, rain, ratios)
            result[key]["hotspots"] = [{"name": LOCATION_BY_ID[h]["name"], "level": levels.get(hour, {}).get(h)}
                                       for h in result[key]["hotspots"]]
        result.update({"travel_date": travel_date.isoformat(), "hour": hour, "weekend": weekend, "rain_mm": rain})
        return jsonify(result)

    @app.route("/api/models")
    def api_models():
        metrics = load_metrics()
        return jsonify(metrics) if metrics else (jsonify({"error": "Model not trained"}), 404)

    # ---------------------------------------------------------------- reports
    def download(body, mimetype: str, filename: str) -> Response:
        return Response(body, mimetype=mimetype, headers={"Content-Disposition": f"attachment; filename={filename}"})

    @app.route("/reports/predictions.csv")
    def report_predictions_csv():
        rows = db.list_predictions(city_arg(), None, limit=None)
        return download(to_csv(rows, PREDICTION_CSV_COLUMNS), "text/csv", "prediction_history.csv")

    @app.route("/reports/locations.csv")
    def report_locations_csv():
        return download(to_csv(db.location_summary(city_arg()), LOCATION_CSV_COLUMNS), "text/csv", "corridor_summary.csv")

    @app.route("/reports/model_comparison.csv")
    def report_models_csv():
        metrics = load_metrics() or {"models": []}
        rows = [{"model": m["name"], "split": split, **{k: m[split][k] for k in
                 ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")}}
                for m in metrics["models"] for split in ("validation", "test")]
        return download(to_csv(rows, ["model", "split", "accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1"]),
                        "text/csv", "model_comparison.csv")

    @app.route("/reports/report.pdf")
    def report_pdf():
        city = city_arg()
        pdf = build_pdf(db.kpis(city), db.city_comparison(), db.location_summary(city), load_metrics(),
                        db.list_predictions(city, None, limit=25), dataset_info(app.config))
        return download(pdf, "application/pdf", f"traffic_report{'_' + city.lower() if city else ''}.pdf")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "app": "NammaRoute", "model": predictor.model_name,
                        "records": db.record_count()})

    @app.errorhandler(400)
    def bad_request(err):
        if request.path.startswith(("/api/", "/reports/")):
            return jsonify({"error": err.description}), 400
        return err

    return app


if __name__ == "__main__":
    import logging

    ui.enable()
    ui.banner()
    application = create_app()
    logging.getLogger("werkzeug").setLevel(logging.WARNING)  # keep the console clean; errors still show
    import flask.cli
    flask.cli.show_server_banner = lambda *args, **kwargs: None
    ui.ready("http://127.0.0.1:5000", ["Route planner · Predict · Dashboard · Analysis · Models · Reports"])
    application.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
