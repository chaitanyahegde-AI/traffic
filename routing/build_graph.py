"""Download Bengaluru's drivable road network from OpenStreetMap and save it as a compact file.

    python -m routing.build_graph            # writes data/roads/bengaluru_roads.npz

The web app runs this automatically the first time you open the Route planner (needs internet,
about 5-10 minutes). You can also run it by hand to refresh the map.

Road data (c) OpenStreetMap contributors, available under the Open Database License (ODbL).

File format (numpy .npz, all arrays):
  node_lat, node_lon            float32 [N]   intersection coordinates
  edge_u, edge_v                int32   [E]   directed edge from node u to node v (one-way streets respected)
  edge_len                      float32 [E]   length in metres
  edge_class                    uint8   [E]   index into `classes` (OSM highway=* value)
  edge_name                     int32   [E]   index into `names` (-1 = unnamed)
  geom_offset                   int32   [E+1] slice of geom_lat/geom_lon holding the edge's inner points
  geom_lat, geom_lon            float32 [G]
  classes, names                str arrays
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

# Covers BBMP Bengaluru plus Electronic City, Whitefield, Yelahanka and the airport (KIA).
BBOX = {"north": 13.23, "south": 12.78, "east": 77.80, "west": 77.45}
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "roads" / "bengaluru_roads.npz"


def _tiles(n: int) -> list[tuple]:
    """Split BBOX into n x n (west, south, east, north) tiles."""
    lats = np.linspace(BBOX["south"], BBOX["north"], n + 1)
    lons = np.linspace(BBOX["west"], BBOX["east"], n + 1)
    return [(float(lons[j]), float(lats[i]), float(lons[j + 1]), float(lats[i + 1])) for i in range(n) for j in range(n)]


def _first(value):
    return value[0] if isinstance(value, list) else value


def graph_to_arrays(G) -> dict:
    """Convert an osmnx MultiDiGraph into the compact array format described above."""
    nodes = list(G.nodes)
    index = {n: i for i, n in enumerate(nodes)}
    node_lat = np.array([G.nodes[n]["y"] for n in nodes], dtype=np.float32)
    node_lon = np.array([G.nodes[n]["x"] for n in nodes], dtype=np.float32)

    # Keep only the shortest of any parallel edges between the same two nodes.
    best = {}
    for u, v, data in G.edges(data=True):
        if u == v:
            continue
        key = (index[u], index[v])
        if key not in best or data["length"] < best[key]["length"]:
            best[key] = data

    classes, names = {}, {}
    eu, ev, elen, ecls, ename, offsets, glat, glon = [], [], [], [], [], [0], [], []
    for (u, v), data in best.items():
        eu.append(u); ev.append(v); elen.append(data["length"])
        cls = str(_first(data.get("highway", "unclassified")))
        ecls.append(classes.setdefault(cls, len(classes)))
        name = _first(data.get("name"))
        ename.append(names.setdefault(str(name), len(names)) if isinstance(name, str) and name else -1)
        geom = data.get("geometry")
        if geom is not None:
            coords = list(geom.coords)[1:-1]  # endpoints are the nodes themselves; osmnx orders points u -> v
            glon.extend(c[0] for c in coords); glat.extend(c[1] for c in coords)
        offsets.append(len(glat))

    return {
        "node_lat": node_lat, "node_lon": node_lon,
        "edge_u": np.array(eu, dtype=np.int32), "edge_v": np.array(ev, dtype=np.int32),
        "edge_len": np.array(elen, dtype=np.float32), "edge_class": np.array(ecls, dtype=np.uint8),
        "edge_name": np.array(ename, dtype=np.int32), "geom_offset": np.array(offsets, dtype=np.int32),
        "geom_lat": np.array(glat, dtype=np.float32), "geom_lon": np.array(glon, dtype=np.float32),
        "classes": np.array(list(classes), dtype=str), "names": np.array(list(names), dtype=str),
    }


def save_arrays(arrays: dict, out: Path) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **arrays)


# Public Overpass servers; on a failed/slow tile the next one is tried.
OVERPASS_SERVERS = [
    "https://overpass-api.de/api",
    "https://overpass.kumi.systems/api",
    "https://maps.mail.ru/osm/tools/overpass/api",
]


def build_road_network(out: Path = DEFAULT_OUT, tiles: int = 3, log=print) -> Path:
    """Download all tiles (with retries), merge, simplify and save. `log(message, done, total)` reports progress."""
    import networkx as nx
    import osmnx as ox  # imported here so the rest of the app does not need osmnx

    ox.settings.requests_timeout = 600
    ox.settings.overpass_settings = "[out:json][timeout:{timeout}]{maxsize}"
    ox.settings.overpass_rate_limit = False  # mirrors do not all offer /status; servers still throttle us fairly
    ox.settings.use_cache = True             # finished tiles are cached in ./cache, so a re-run resumes quickly
    ox.settings.http_user_agent = "TrafficSense-India-student-project (osmnx)"
    boxes = _tiles(tiles)
    total = len(boxes) + 1
    graphs, server = [], 0
    for k, bbox in enumerate(boxes, 1):
        for attempt in range(1, 7):
            ox.settings.overpass_url = OVERPASS_SERVERS[server % len(OVERPASS_SERVERS)]
            host = ox.settings.overpass_url.split("/")[2]
            log(f"Downloading part {k} of {len(boxes)} from {host} (each part can take 1-3 minutes) ...", k - 1, total)
            try:
                g = ox.graph_from_bbox(bbox, network_type="drive", simplify=False, retain_all=True, truncate_by_edge=True)
                graphs.append(g)
                log(f"Part {k} of {len(boxes)} done ({g.number_of_nodes():,} road points)", k, total)
                break
            except Exception as exc:  # network hiccup, busy server or an empty tile
                if type(exc).__name__ == "InsufficientResponseError" and "no data" in str(exc).lower():
                    log(f"Part {k} of {len(boxes)} has no roads, skipped", k, total)
                    break
                server += 1  # try the next server
                wait = 10 * attempt
                log(f"Part {k} failed on {host} ({type(exc).__name__}); trying another server in {wait}s "
                    f"(attempt {attempt}/6)", k - 1, total)
                time.sleep(wait)
        else:
            raise RuntimeError("Could not download the road map. Check your internet connection and try again.")

    log("Joining tiles and building the road graph (1-3 minutes) ...", len(boxes), total)
    G = nx.compose_all(graphs)
    G = ox.simplify_graph(G)
    G = ox.truncate.largest_component(G, strongly=True)  # every node can reach every other node
    arrays = graph_to_arrays(G)
    out = Path(out)
    tmp = out.with_name(out.stem + ".partial.npz")
    save_arrays(arrays, tmp)
    tmp.replace(out)  # only a complete file ever appears at the final path
    log(f"Done: {len(arrays['node_lat']):,} intersections, {len(arrays['edge_u']):,} road segments "
        f"({out.stat().st_size / 1e6:.1f} MB)", total, total)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--tiles", type=int, default=3, help="Split the area into N x N tiles (smaller requests)")
    args = parser.parse_args()
    build_road_network(Path(args.out), args.tiles, log=lambda msg, *_: print(msg, flush=True))


if __name__ == "__main__":
    main()
