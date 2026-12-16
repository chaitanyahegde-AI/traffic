"""Fastest vs shortest route on the Bengaluru road network.

How travel time is estimated (no live traffic is used):
  1. Each road gets a free-flow speed from its OpenStreetMap class (e.g. primary 50 km/h, residential 20 km/h).
  2. A time-of-day demand curve (the same weekday/weekend peak model used for the dataset) gives the
     load at the departure hour. Busy road classes (trunk/primary) carry more load than side streets.
  3. Speed = free-flow / (1 + load^4) (BPR-style volume-delay curve), reduced further by rainfall.
  4. Near the five monitored Bengaluru hotspots (Silk Board, ORR Marathahalli, Hebbal, KR Puram,
     Hosur Road) the trained ML model's congestion prediction replaces the generic curve on major roads.

The fastest route minimises estimated travel time; the shortest route minimises distance.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from ml.dataset import demand_profile
from ml.locations import CITIES, LOCATIONS, level_from_speed_ratio

# OSM highway class -> (free-flow km/h, load factor). Load factor scales how congested the class gets.
CLASS_PROFILE = {
    "motorway": (75, 0.95), "motorway_link": (40, 0.9),
    "trunk": (55, 1.08), "trunk_link": (35, 1.0),
    "primary": (45, 1.08), "primary_link": (30, 1.0),
    "secondary": (38, 1.0), "secondary_link": (28, 0.95),
    "tertiary": (32, 0.9), "tertiary_link": (25, 0.85),
    "unclassified": (25, 0.75), "residential": (20, 0.62),
    "living_street": (12, 0.45), "road": (22, 0.7), "busway": (30, 0.8),
}
DEFAULT_PROFILE = (20, 0.62)
MAJOR_CLASSES = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link"}
HOTSPOT_RADIUS_M = 1200
LEVEL_RATIO = np.array([0.85, 0.62, 0.40, 0.22])  # representative speed ratio for Low..Severe
RAIN_SLOWDOWN = 0.025                              # same rain effect as the dataset model
CITY = "Bengaluru"


class Router:
    def __init__(self, npz_path: Path):
        d = np.load(npz_path, allow_pickle=False)
        self.lat, self.lon = d["node_lat"].astype(np.float64), d["node_lon"].astype(np.float64)
        self.u, self.v = d["edge_u"], d["edge_v"]
        self.length = np.maximum(d["edge_len"].astype(np.float64), 0.5)
        self.edge_class, self.edge_name = d["edge_class"], d["edge_name"]
        self.geom_offset, self.geom_lat, self.geom_lon = d["geom_offset"], d["geom_lat"], d["geom_lon"]
        self.classes, self.names = [str(c) for c in d["classes"]], [str(n) for n in d["names"]]
        self.n_nodes, self.n_edges = len(self.lat), len(self.u)

        profiles = np.array([CLASS_PROFILE.get(c, DEFAULT_PROFILE) for c in self.classes])
        self.free_flow = profiles[self.edge_class, 0]
        self.load = profiles[self.edge_class, 1]
        self.is_major = np.array([c in MAJOR_CLASSES for c in self.classes])[self.edge_class]

        # Local metric projection for nearest-neighbour searches.
        lat0 = float(np.mean(self.lat))
        self._kx, self._ky = 111_320 * np.cos(np.radians(lat0)), 110_540
        self._node_tree = cKDTree(np.c_[self.lon * self._kx, self.lat * self._ky])
        self._edge_lookup = csr_matrix((np.arange(1, self.n_edges + 1), (self.u, self.v)), shape=(self.n_nodes, self.n_nodes))

        mid_x = (self.lon[self.u] + self.lon[self.v]) / 2 * self._kx
        mid_y = (self.lat[self.u] + self.lat[self.v]) / 2 * self._ky
        edge_tree = cKDTree(np.c_[mid_x, mid_y])
        self.hotspots = {}
        for loc in (l for l in LOCATIONS if l["city"] == CITY):
            near = edge_tree.query_ball_point([loc["lon"] * self._kx, loc["lat"] * self._ky], HOTSPOT_RADIUS_M)
            idx = np.array([i for i in near if self.is_major[i]], dtype=np.int64)
            if len(idx):
                self.hotspots[loc["location_id"]] = idx
        self._build_name_index()

    # ------------------------------------------------------------- lookups
    @property
    def bounds(self) -> list:
        return [[float(self.lat.min()), float(self.lon.min())], [float(self.lat.max()), float(self.lon.max())]]

    def nearest_node(self, lat: float, lon: float) -> tuple[int, float]:
        dist, idx = self._node_tree.query([lon * self._kx, lat * self._ky])
        return int(idx), float(dist)

    def _build_name_index(self):
        """Road name -> total length and a representative point, for offline road-name search."""
        named = self.edge_name >= 0
        totals = np.bincount(self.edge_name[named], weights=self.length[named], minlength=len(self.names))
        longest = {}
        for e in np.flatnonzero(named):
            k = int(self.edge_name[e])
            if k not in longest or self.length[e] > self.length[longest[k]]:
                longest[k] = e
        self.road_index = sorted(
            ({"name": self.names[k], "km": round(float(totals[k]) / 1000, 1),
              "lat": float(self.lat[self.u[e]]), "lon": float(self.lon[self.u[e]])} for k, e in longest.items()),
            key=lambda r: -r["km"])

    def search_roads(self, query: str, limit: int = 8) -> list[dict]:
        q = query.strip().lower()
        if len(q) < 2:
            return []
        starts = [r for r in self.road_index if r["name"].lower().startswith(q)]
        contains = [r for r in self.road_index if q in r["name"].lower() and not r["name"].lower().startswith(q)]
        return (starts + contains)[:limit]

    # -------------------------------------------------------------- speeds
    def speed_ratio(self, hour: int, weekend: bool, rain_mm: float = 0.0, hotspot_ratio: dict | None = None,
                    edges: np.ndarray | None = None) -> np.ndarray:
        """Estimated speed / free-flow speed for each edge (or for the given subset of edges)."""
        cfg = CITIES[CITY]
        demand = float(demand_profile(np.array([hour]), np.array([weekend]), np.array([False]),
                                      cfg["am_peak"], cfg["pm_peak"])[0])
        sel = slice(None) if edges is None else edges
        ratio = 1.0 / (1.0 + (self.load[sel] * demand) ** 4)
        if hotspot_ratio:
            if edges is None:
                for loc_id, idx in self.hotspots.items():
                    if loc_id in hotspot_ratio:
                        ratio[idx] = hotspot_ratio[loc_id]
            else:
                pos = {int(e): i for i, e in enumerate(edges)}
                for loc_id, idx in self.hotspots.items():
                    if loc_id in hotspot_ratio:
                        for e in idx:
                            if int(e) in pos:
                                ratio[pos[int(e)]] = hotspot_ratio[loc_id]
        return ratio / (1.0 + RAIN_SLOWDOWN * rain_mm)

    # ------------------------------------------------------------- routing
    def _shortest_path(self, src: int, dst: int, weights: np.ndarray) -> np.ndarray | None:
        graph = csr_matrix((weights, (self.u, self.v)), shape=(self.n_nodes, self.n_nodes))
        dist, pred = dijkstra(graph, directed=True, indices=src, return_predecessors=True)
        if not np.isfinite(dist[dst]):
            return None
        nodes = [dst]
        while nodes[-1] != src:
            nodes.append(int(pred[nodes[-1]]))
        nodes = np.array(nodes[::-1])
        return np.asarray(self._edge_lookup[nodes[:-1], nodes[1:]]).ravel() - 1

    def route(self, orig: tuple[float, float], dest: tuple[float, float], hour: int, weekend: bool,
              rain_mm: float = 0.0, hotspot_ratio: dict | None = None) -> dict:
        src, src_gap = self.nearest_node(*orig)
        dst, dst_gap = self.nearest_node(*dest)
        if src == dst:
            raise ValueError("Start and destination are the same point on the road network.")
        ratio = self.speed_ratio(hour, weekend, rain_mm, hotspot_ratio)
        speed_mps = self.free_flow * ratio / 3.6
        travel_s = self.length / speed_mps

        fastest = self._shortest_path(src, dst, travel_s)
        shortest = self._shortest_path(src, dst, self.length)
        if fastest is None or shortest is None:
            raise ValueError("No drivable route was found between these points.")
        return {
            "snap_distance_m": {"start": round(src_gap), "end": round(dst_gap)},
            "start": [float(self.lat[src]), float(self.lon[src])],
            "end": [float(self.lat[dst]), float(self.lon[dst])],
            "fastest": self.describe(fastest, ratio, travel_s),
            "shortest": self.describe(shortest, ratio, travel_s),
            "same_route": bool(len(fastest) == len(shortest) and np.array_equal(fastest, shortest)),
            "fastest_edges": fastest, "shortest_edges": shortest,
        }

    def _edge_coords(self, e: int) -> list[list[float]]:
        a, b = self.geom_offset[e], self.geom_offset[e + 1]
        pts = [[float(self.lat[self.u[e]]), float(self.lon[self.u[e]])]]
        pts += [[float(y), float(x)] for y, x in zip(self.geom_lat[a:b], self.geom_lon[a:b])]
        pts.append([float(self.lat[self.v[e]]), float(self.lon[self.v[e]])])
        return pts

    def describe(self, edges: np.ndarray, ratio: np.ndarray, travel_s: np.ndarray) -> dict:
        """Distance, time, coloured map segments, road-by-road summary and hotspots for a path."""
        dist_m = float(self.length[edges].sum())
        secs = float(travel_s[edges].sum())

        segments, current = [], None
        for e in edges:
            level = level_from_speed_ratio(float(ratio[e]))
            coords = self._edge_coords(int(e))
            if current and current["level"] == level:
                current["coords"].extend(coords[1:])
            else:
                current = {"level": level, "coords": coords}
                segments.append(current)
        for s in segments:
            s["coords"] = [[round(a, 6), round(b, 6)] for a, b in s["coords"]]

        roads = []
        for e in edges:
            name = self.names[self.edge_name[e]] if self.edge_name[e] >= 0 else "Unnamed road"
            if roads and roads[-1]["name"] == name:
                roads[-1]["m"] += float(self.length[e]); roads[-1]["s"] += float(travel_s[e])
            else:
                roads.append({"name": name, "m": float(self.length[e]), "s": float(travel_s[e])})
        steps = [{"name": r["name"], "km": round(r["m"] / 1000, 2), "min": round(r["s"] / 60, 1)}
                 for r in roads if r["m"] >= 250 or r is roads[0] or r is roads[-1]]
        edge_set = set(map(int, edges))
        hotspots = [loc_id for loc_id, idx in self.hotspots.items() if edge_set.intersection(map(int, idx))]
        level_km = {lvl: 0.0 for lvl in ("Low", "Moderate", "High", "Severe")}
        for e in edges:
            level_km[level_from_speed_ratio(float(ratio[e]))] += float(self.length[e]) / 1000
        return {
            "distance_km": round(dist_m / 1000, 2),
            "minutes": round(secs / 60, 1),
            "avg_speed_kmph": round(dist_m / secs * 3.6, 1) if secs else 0,
            "segments": segments,
            "steps": steps,
            "hotspots": hotspots,
            "level_km": {k: round(v, 2) for k, v in level_km.items()},
        }

    def minutes_by_hour(self, edges: np.ndarray, weekend: bool, rain_mm: float, hotspot_by_hour: dict) -> list[float]:
        """Travel time of a fixed path for each departure hour 0-23 (for the 'best time to leave' chart)."""
        edges = np.asarray(edges)
        # Which positions along this path fall inside each hotspot: worked out once, reused for all 24 hours.
        positions = {loc: np.flatnonzero(np.isin(edges, idx)) for loc, idx in self.hotspots.items()}
        positions = {loc: pos for loc, pos in positions.items() if len(pos)}
        length, free_flow = self.length[edges], self.free_flow[edges]
        out = []
        for h in range(24):
            r = self.speed_ratio(h, weekend, rain_mm, None, edges=edges) * (1.0 + RAIN_SLOWDOWN * rain_mm)
            for loc, pos in positions.items():
                if loc in hotspot_by_hour.get(h, {}):
                    r[pos] = hotspot_by_hour[h][loc]
            r = r / (1.0 + RAIN_SLOWDOWN * rain_mm)
            out.append(round(float((length / (free_flow * r / 3.6)).sum()) / 60, 1))
        return out
