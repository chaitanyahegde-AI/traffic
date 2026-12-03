import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np, pandas as pd

OUT = sys.argv[1]; REPO = sys.argv[2]
plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"], "font.size": 8,
                     "axes.edgecolor": "#888888", "axes.linewidth": 0.6, "xtick.color": "#444444",
                     "ytick.color": "#444444", "axes.labelcolor": "#222222", "savefig.dpi": 300})
BLUE, ORANGE, AQUA, GRAY, INK = "#257de0", "#f47230", "#00b894", "#9a9a9a", "#1f2937"

def box(ax, x, y, w, h, title, lines=(), fc="#eef4fb", ec=BLUE, lg=0.042, t0=0.085):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02", fc=fc, ec=ec, lw=0.9))
    ax.text(x + w / 2, y + h - 0.035, title, ha="center", va="top", fontsize=7.6, weight="bold", color=INK)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - t0 - i * lg, t, ha="center", va="top", fontsize=6.6, color="#374151")

def arrow(ax, x1, y1, x2, y2, both=False):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<|-|>" if both else "-|>", mutation_scale=8, lw=0.8, color="#4b5563"))

# ---- Fig 1: architecture (three tiers + external source)
fig, ax = plt.subplots(figsize=(3.5, 3.2)); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
box(ax, 0.05, 0.81, 0.90, 0.17, "Presentation tier (web browser)", ["Jinja2 pages, Tailwind CSS, Chart.js charts,", "Leaflet map, JavaScript fetch calls"])
box(ax, 0.05, 0.42, 0.90, 0.27, "Application tier (Flask, Python)", ["REST/JSON API and page routes", "Predictor: trained XGBoost classifier", "Router: Dijkstra search on road graph", "Reports: PDF (ReportLab) and CSV"], fc="#fff4ec", ec=ORANGE)
box(ax, 0.05, 0.02, 0.55, 0.28, "Data tier", ["SQLite: locations, traffic", "records, predictions", "Model file + metrics", "Road graph (compressed)"], fc="#eaf8f4", ec=AQUA)
box(ax, 0.66, 0.02, 0.29, 0.28, "External", ["OpenStreetMap", "road network", "(one-time", "download)"], fc="#f3f4f6", ec=GRAY)
arrow(ax, 0.5, 0.80, 0.5, 0.70, both=True); arrow(ax, 0.33, 0.41, 0.33, 0.31, both=True); arrow(ax, 0.805, 0.31, 0.805, 0.41)
ax.text(0.52, 0.75, "HTTP / JSON", fontsize=6.4, color="#6b7280", va="center"); ax.text(0.35, 0.36, "SQL, file I/O", fontsize=6.4, color="#6b7280", va="center")
fig.savefig(f"{OUT}/fig1_architecture.png", bbox_inches="tight"); plt.close(fig)

# ---- Fig 2: methodology pipeline (vertical flow)
fig, ax = plt.subplots(figsize=(3.5, 3.3)); ax.set_xlim(0, 1); ax.set_ylim(-0.01, 1.02); ax.axis("off")
steps = [("1. Data acquisition", "Hourly records for 15 corridors"), ("2. Preparation", "Calendar, holiday and rain features"),
         ("3. Labelling", "Speed ratio to four congestion levels"), ("4. Chronological split", "70% train / 15% validation / 15% test"),
         ("5. Model training", "Baseline, Random Forest, XGBoost"), ("6. Selection and deployment", "Best validation macro-F1 served by Flask")]
h, gap = 0.125, 0.04
for i, (t, s) in enumerate(steps):
    y = 1 - (i + 1) * h - i * gap
    ec = ORANGE if i == 5 else BLUE; fc = "#fff4ec" if i == 5 else "#eef4fb"
    ax.add_patch(FancyBboxPatch((0.08, y), 0.84, h, boxstyle="round,pad=0.005,rounding_size=0.02", fc=fc, ec=ec, lw=0.9))
    ax.text(0.5, y + h * 0.66, t, ha="center", va="center", fontsize=7.6, weight="bold", color=INK)
    ax.text(0.5, y + h * 0.28, s, ha="center", va="center", fontsize=6.8, color="#374151")
    if i < 5: arrow(ax, 0.5, y, 0.5, y - gap)
fig.savefig(f"{OUT}/fig2_pipeline.png", bbox_inches="tight"); plt.close(fig)

# ---- Fig 3: routing workflow
fig, ax = plt.subplots(figsize=(3.5, 2.3)); ax.set_xlim(0, 1); ax.set_ylim(0.08, 1); ax.axis("off")
box(ax, 0.02, 0.66, 0.44, 0.30, "Inputs", ["Origin, destination,", "date, hour, rainfall"], lg=0.07, t0=0.12)
box(ax, 0.54, 0.66, 0.44, 0.30, "Snap to network", ["Nearest intersection", "(k-d tree search)"], lg=0.07, t0=0.12)
box(ax, 0.02, 0.10, 0.44, 0.40, "Edge cost", ["Free-flow speed by class", "x time-of-day load factor", "x rain factor; ML level", "near monitored hotspots"], fc="#fff4ec", ec=ORANGE, lg=0.068, t0=0.12)
box(ax, 0.54, 0.10, 0.44, 0.40, "Two searches", ["Dijkstra on time", "= fastest route", "Dijkstra on length", "= shortest route"], fc="#eaf8f4", ec=AQUA, lg=0.068, t0=0.12)
arrow(ax, 0.46, 0.80, 0.54, 0.80); arrow(ax, 0.76, 0.66, 0.32, 0.50); arrow(ax, 0.46, 0.30, 0.54, 0.30)
fig.savefig(f"{OUT}/fig3_routing.png", bbox_inches="tight"); plt.close(fig)

# ---- Fig 4: hourly congestion share, weekday vs weekend
df = pd.read_csv(f"{REPO}/data/traffic_india.csv", usecols=["hour", "is_weekend", "congestion_level"])
df["cong"] = df["congestion_level"].isin(["High", "Severe"])
g = df.groupby(["is_weekend", "hour"])["cong"].mean().unstack(0) * 100
fig, ax = plt.subplots(figsize=(3.5, 2.0))
ax.plot(g.index, g[0], color=BLUE, lw=1.6, label="Weekday")
ax.plot(g.index, g[1], color=ORANGE, lw=1.6, label="Weekend")
ax.set_xlabel("Hour of day"); ax.set_ylabel("Hours High or Severe (%)")
ax.set_xticks(range(0, 24, 3)); ax.set_xlim(0, 23); ax.set_ylim(0, 100)
ax.grid(axis="y", color="#e5e7eb", lw=0.5); ax.spines[["top", "right"]].set_visible(False)
pk = int(g[0].idxmax()); ax.annotate(f"{g[0].max():.0f}% at {pk:02d}:00", (pk, g[0].max()), xytext=(pk - 9, 92), fontsize=6.6, color="#374151",
            arrowprops=dict(arrowstyle="-", lw=0.5, color="#6b7280"))
ax.legend(frameon=False, fontsize=7, loc="upper left")
fig.savefig(f"{OUT}/fig4_hourly.png", bbox_inches="tight"); plt.close(fig)

# ---- Fig 5: per-class F1 by model
m = json.load(open(f"{REPO}/ml/artifacts/metrics.json")); levels = m["levels"]
names = ["Historical average (baseline)", "Random Forest", "XGBoost"]; labels = ["Baseline", "Random Forest", "XGBoost"]
mods = {r["name"]: r for r in m["models"]}; colors = [GRAY, BLUE, ORANGE]
x = np.arange(len(levels)); w = 0.26
fig, ax = plt.subplots(figsize=(3.5, 2.2))
for i, (n, lab, c) in enumerate(zip(names, labels, colors)):
    vals = [mods[n]["test"]["per_class"][l]["f1"] for l in levels]
    bars = ax.bar(x + (i - 1) * (w + 0.02), vals, w, color=c, label=lab, edgecolor="white", linewidth=0.6)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", va="bottom", fontsize=5.2, color="#374151", rotation=90)
ax.set_xticks(x); ax.set_xticklabels(levels); ax.set_ylim(0, 1.18); ax.set_ylabel("F1-score (test)")
ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0]); ax.grid(axis="y", color="#e5e7eb", lw=0.5); ax.set_axisbelow(True)
ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=6.8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13))
fig.savefig(f"{OUT}/fig5_f1.png", bbox_inches="tight"); plt.close(fig)

# ---- Fig 6: normalised confusion matrix (XGBoost)
cm = np.array(mods["XGBoost"]["test"]["confusion_matrix"], dtype=float); cmn = cm / cm.sum(axis=1, keepdims=True)
fig, ax = plt.subplots(figsize=(3.0, 2.6))
from matplotlib.colors import LinearSegmentedColormap
cmap = LinearSegmentedColormap.from_list("blue", ["#ffffff", "#cce3fd", "#6aabf1", "#257de0", "#0e3d7e"])
im = ax.imshow(cmn, cmap=cmap, vmin=0, vmax=1)
for i in range(4):
    for j in range(4):
        ax.text(j, i, f"{cmn[i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if cmn[i, j] > 0.55 else "#1f2937")
ax.set_xticks(range(4)); ax.set_xticklabels(levels); ax.set_yticks(range(4)); ax.set_yticklabels(levels)
ax.set_xlabel("Predicted level"); ax.set_ylabel("Actual level")
cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04); cb.ax.tick_params(labelsize=6); cb.outline.set_linewidth(0.4)
fig.savefig(f"{OUT}/fig6_confusion.png", bbox_inches="tight"); plt.close(fig)

# numbers for the text
print("peak weekday", pk, round(g[0].max(), 1), "weekend max", int(g[1].idxmax()), round(g[1].max(), 1))
print("rows", len(df))
