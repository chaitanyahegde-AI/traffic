"""Find start/destination pairs where the FASTEST route differs from the SHORTEST route.

Handy for picking good demo examples. It runs the exact same route planner the web app uses,
on the Bengaluru road map you have downloaded, and prints the pairs where the fastest route
saves the most time.

    python -m routing.find_demo_pairs                 # suggested pairs at 08:00, 13:00 and 22:00
    python -m routing.find_demo_pairs --hours 18      # only 6 PM departures
    python -m routing.find_demo_pairs --all           # every pair of landmarks (takes ~10-20 minutes)

The road map must already exist (open the app's Route planner once, or run python -m routing.build_graph).
"""
from __future__ import annotations

import argparse
import itertools
from datetime import date, timedelta
from pathlib import Path

from routing.landmarks import LANDMARKS

# Pairs likely to show a difference: the shortest line cuts through local streets while
# faster arterials, flyovers or the elevated expressway run nearby.
SUGGESTED = [
    ("Jayanagar 4th Block", "Electronic City"),
    ("Majestic (Kempegowda Bus Station)", "Kempegowda International Airport"),
    ("Koramangala", "Indiranagar 100 Feet Road"),
    ("HSR Layout", "Marathahalli"),
    ("BTM Layout", "Bellandur"),
    ("Malleshwaram", "Whitefield"),
    ("Banashankari", "Whitefield"),
    ("Yeshwanthpur", "Koramangala"),
    ("Rajajinagar", "HSR Layout"),
    ("Hebbal Flyover", "Silk Board Junction"),
    ("MG Road", "Electronic City"),
    ("Basavanagudi", "KR Puram"),
    ("Kengeri", "Majestic (Kempegowda Bus Station)"),
    ("Yelahanka", "MG Road"),
    ("Manyata Tech Park", "Koramangala"),
]


def next_weekday(d: date, weekday: int = 2) -> date:
    """The next given weekday (default Wednesday) on or after d, so results are not a weekend."""
    return d + timedelta(days=(weekday - d.weekday()) % 7)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hours", type=int, nargs="+", default=[8, 13, 22], help="Departure hours to try (0-23)")
    parser.add_argument("--date", help="Travel date YYYY-MM-DD (default: next Wednesday)")
    parser.add_argument("--all", action="store_true", help="Try every pair of landmarks, not just the suggested ones")
    parser.add_argument("--top", type=int, default=10, help="How many results to print")
    parser.add_argument("--roads", help="Road map file (default: data/roads/bengaluru_roads.npz)")
    args = parser.parse_args()

    from app import create_app  # imported here so --help works instantly

    config = {"ROADS_PATH": Path(args.roads)} if args.roads else {}
    app = create_app(config)
    if not Path(app.config["ROADS_PATH"]).exists():
        raise SystemExit("Road map not found. Open the Route planner in the app once (or run: python -m routing.build_graph).")

    places = {name: (lat, lon) for name, lat, lon in LANDMARKS}
    pairs = list(itertools.combinations(places, 2)) if args.all else SUGGESTED
    travel_date = date.fromisoformat(args.date) if args.date else next_weekday(date.today())
    client = app.test_client()

    results, tried = [], 0
    total = len(pairs) * len(args.hours)
    print(f"Trying {total} routes on {travel_date:%A %d %b %Y} ...")
    for a, b in pairs:
        for hour in args.hours:
            tried += 1
            r = client.post("/api/route", json={
                "from": {"lat": places[a][0], "lon": places[a][1]},
                "to": {"lat": places[b][0], "lon": places[b][1]},
                "travel_date": travel_date.isoformat(), "hour": hour, "rain_mm": 0,
            })
            if r.status_code != 200:
                continue
            d = r.get_json()
            if d["same_route"]:
                continue
            f, s = d["fastest"], d["shortest"]
            results.append({"from": a, "to": b, "hour": hour,
                            "saved": round(s["minutes"] - f["minutes"], 1),
                            "fast_min": f["minutes"], "fast_km": f["distance_km"],
                            "short_min": s["minutes"], "short_km": s["distance_km"]})
            if tried % 10 == 0:
                print(f"  {tried}/{total} done, {len(results)} differing so far", flush=True)

    results.sort(key=lambda x: -x["saved"])
    if not results:
        print("No pair gave different fastest and shortest routes. Try other hours, e.g. --hours 11 23")
        return
    print(f"\nBest demo pairs (fastest route differs from shortest), {travel_date:%A}:\n")
    print(f"{'Start':34} {'Destination':34} {'Leave':>5}  {'Fastest':>15}  {'Shortest':>15}  {'Saves':>6}")
    for x in results[:args.top]:
        print(f"{x['from'][:34]:34} {x['to'][:34]:34} {x['hour']:>3}:00  "
              f"{x['fast_min']:>5.0f} min {x['fast_km']:>4.1f} km  {x['short_min']:>5.0f} min {x['short_km']:>4.1f} km  "
              f"{x['saved']:>4.1f} min")
    print("\nIn the app: type the Start and Destination names, pick the same date and hour, then Find fastest route.")


if __name__ == "__main__":
    main()
