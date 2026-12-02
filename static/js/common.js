// Shared helpers used by every page.
const LEVEL_COLORS = { Low: "#34d399", Moderate: "#fbbf24", High: "#fb923c", Severe: "#f43f5e" };
const CITY_COLORS = { Bengaluru: "#22d3ee", Mumbai: "#a78bfa", Delhi: "#f472b6" };
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

if (window.Chart) {
  Chart.defaults.color = "#94a3b8";
  Chart.defaults.borderColor = "rgba(148,163,184,.12)";
  Chart.defaults.font.family = "Inter, ui-sans-serif, system-ui, sans-serif";
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
  Chart.defaults.maintainAspectRatio = false;
}

async function fetchJSON(url, options) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

const fmt = n => Number(n).toLocaleString("en-IN");
const hourLabel = h => `${String(h).padStart(2, "0")}:00`;

function levelBadge(level) {
  return `<span class="level-badge" style="--lvl:${LEVEL_COLORS[level] || "#94a3b8"}">${escapeHtml(level)}</span>`;
}

// Destroy-and-recreate helper so filters can redraw charts.
const _charts = {};
function drawChart(id, config) {
  if (_charts[id]) _charts[id].destroy();
  const el = document.getElementById(id);
  if (el) _charts[id] = new Chart(el, config);
  return _charts[id];
}

// City filter chips: <div data-city-chips></div>. Calls onChange(cityOrEmpty).
function cityChips(container, onChange, initial = "") {
  const cities = ["", "Bengaluru", "Mumbai", "Delhi"];
  container.innerHTML = cities.map(c =>
    `<button type="button" class="chip" data-city="${c}">${c || "All cities"}</button>`).join("");
  const select = city => {
    container.querySelectorAll(".chip").forEach(b => b.classList.toggle("chip-active", b.dataset.city === city));
    onChange(city);
  };
  container.addEventListener("click", e => { const b = e.target.closest(".chip"); if (b) select(b.dataset.city); });
  select(initial);
}

let _locationsCache;
async function getLocations() {
  _locationsCache = _locationsCache || await fetchJSON("/api/locations");
  return _locationsCache;
}
