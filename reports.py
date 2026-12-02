"""CSV and PDF report builders."""
from __future__ import annotations

import csv
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ml.locations import CONGESTION_LEVELS


def to_csv(rows: list[dict], columns: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _table(data: list[list], col_widths=None) -> Table:
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def build_pdf(kpis: dict, cities: list[dict], locations: list[dict], metrics: dict | None,
              predictions: list[dict], dataset: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title="TrafficSense India Report")
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=8, leading=10, textColor=colors.HexColor("#475569"))
    story = [
        Paragraph("TrafficSense India - Traffic Congestion Analytics Report", styles["Title"]),
        Paragraph(f"Generated {datetime.now():%d %b %Y, %H:%M}", small),
        Spacer(1, 4 * mm),
        Paragraph(f"<b>Data source:</b> {dataset.get('note', '')}", small),
        Spacer(1, 5 * mm),
        Paragraph("1. Key indicators", styles["Heading2"]),
        _table([
            ["Records", "Period", "Corridors", "Avg speed", "Congested hours", "Busiest corridor"],
            [f"{kpis['records']:,}", f"{kpis['start'][:10]} to {kpis['end'][:10]}", kpis["locations"],
             f"{kpis['avg_speed']} km/h", f"{kpis['pct_congested']}%",
             f"{kpis['worst_location']['location_name']} ({kpis['worst_location']['pct']}%)" if kpis.get("worst_location") else "-"],
        ]),
        Spacer(1, 5 * mm),
        Paragraph("2. City comparison", styles["Heading2"]),
        _table([["City", "Avg speed (km/h)", "Avg vehicles/hr", "% High+Severe", "% Severe"]] +
               [[c["city"], c["avg_speed"], f"{int(c['avg_vehicles']):,}", c["pct_congested"], c["pct_severe"]] for c in cities]),
        Spacer(1, 5 * mm),
        Paragraph("3. Corridor ranking (by % congested hours)", styles["Heading2"]),
        _table([["Corridor", "City", "Avg speed", "% congested", "Slowest weekday hour"]] +
               [[l["location_name"], l["city"], l["avg_speed"], l["pct_congested"],
                 f"{l['worst_hour']:02d}:00 ({l['worst_hour_speed']} km/h)" if l["worst_hour"] is not None else "-"]
                for l in locations], col_widths=[62 * mm, 22 * mm, 22 * mm, 24 * mm, 40 * mm]),
    ]
    if metrics:
        sp = metrics["split"]
        story += [
            Spacer(1, 5 * mm),
            Paragraph("4. Model evaluation (held-out test period)", styles["Heading2"]),
            Paragraph(f"Chronological split - train {sp['train']['start'][:10]} to {sp['train']['end'][:10]}, "
                      f"validation {sp['validation']['start'][:10]} to {sp['validation']['end'][:10]}, "
                      f"test {sp['test']['start'][:10]} to {sp['test']['end'][:10]}. "
                      f"Deployed model: <b>{metrics['selected_model']}</b> (highest validation macro-F1).", small),
            Spacer(1, 2 * mm),
            _table([["Model", "Accuracy", "Macro P", "Macro R", "Macro F1", "Weighted F1"]] +
                   [[m["name"], m["test"]["accuracy"], m["test"]["macro_precision"], m["test"]["macro_recall"],
                     m["test"]["macro_f1"], m["test"]["weighted_f1"]] for m in metrics["models"]]),
        ]
    story += [
        Spacer(1, 5 * mm),
        Paragraph(f"5. Recent predictions ({len(predictions)})", styles["Heading2"]),
        _table([["When", "Corridor", "Travel date", "Hour", "Vehicles/hr", "Rain mm", "Level", "Conf."]] +
               [[p["created_at"][:16].replace("T", " "), p["location_name"], p["travel_date"], f"{p['hour']:02d}:00",
                 p["vehicle_count"], p["rain_mm"], p["predicted_level"], f"{p['confidence']:.0%}"] for p in predictions]
               if predictions else [["No predictions recorded yet."]]),
        Spacer(1, 6 * mm),
        Paragraph("Limitations: congestion levels are derived from speed relative to free-flow speed "
                  f"({', '.join(CONGESTION_LEVELS)}). Results apply to the dataset above only and are not live traffic "
                  "conditions. Synthetic data produces optimistic model scores compared with real sensor data.", small),
    ]
    doc.build(story)
    return buf.getvalue()
