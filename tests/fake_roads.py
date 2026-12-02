"""A small synthetic road grid over central Bengaluru, used only by the tests."""
import numpy as np

from routing.build_graph import save_arrays


def make_grid(path, n=25):
    """n x n grid. Every 6th street is a 'primary' road (fast but congests); the rest are residential.
    One diagonal 'trunk' shortcut is added through Silk Board so the ML hotspot logic has something to act on."""
    lats = np.linspace(12.88, 13.06, n)
    lons = np.linspace(77.52, 77.72, n)
    node_lat = np.repeat(lats, n).astype(np.float32)
    node_lon = np.tile(lons, n).astype(np.float32)
    idx = lambda i, j: i * n + j  # noqa: E731
    classes = ["residential", "primary", "trunk"]
    eu, ev, ecls, ename = [], [], [], []
    names = [f"Cross Road {k}" for k in range(n)] + [f"Main Road {k}" for k in range(n)] + ["Silk Board Shortcut"]

    def add(a, b, cls, name):
        for x, y in ((a, b), (b, a)):  # two-way
            eu.append(x); ev.append(y); ecls.append(cls); ename.append(name)

    for i in range(n):
        for j in range(n):
            if j + 1 < n:
                add(idx(i, j), idx(i, j + 1), 1 if i % 6 == 0 else 0, i)
            if i + 1 < n:
                add(idx(i, j), idx(i + 1, j), 1 if j % 6 == 0 else 0, n + j)
    for k in range(n - 1):
        add(idx(k, k), idx(k + 1, k + 1), 2, 2 * n)

    eu, ev = np.array(eu, dtype=np.int32), np.array(ev, dtype=np.int32)
    dy = (node_lat[ev] - node_lat[eu]) * 110_540
    dx = (node_lon[ev] - node_lon[eu]) * 111_320 * np.cos(np.radians(12.97))
    save_arrays({
        "node_lat": node_lat, "node_lon": node_lon, "edge_u": eu, "edge_v": ev,
        "edge_len": np.hypot(dx, dy).astype(np.float32), "edge_class": np.array(ecls, dtype=np.uint8),
        "edge_name": np.array(ename, dtype=np.int32), "geom_offset": np.zeros(len(eu) + 1, dtype=np.int32),
        "geom_lat": np.zeros(0, dtype=np.float32), "geom_lon": np.zeros(0, dtype=np.float32),
        "classes": np.array(classes), "names": np.array(names),
    }, path)
    return path
