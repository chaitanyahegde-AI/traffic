const form = document.querySelector("#prediction-form");
const result = document.querySelector("#result");
const empty = document.querySelector("#result-empty");
const errorBox = document.querySelector("#error");

if (form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.textContent = "";
    const payload = Object.fromEntries(new FormData(form).entries());
    try {
      const response = await fetch("/predict", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Prediction failed.");
      empty.classList.add("hidden"); result.classList.remove("hidden");
      document.querySelector("#level").textContent = data.level;
      document.querySelector("#index").textContent = data.congestion_index;
      document.querySelector("#vehicles").textContent = data.adjusted_vehicle_estimate.toLocaleString();
      document.querySelector("#advice").textContent = data.advice;
      document.querySelector("#model-note").textContent = data.model_note;
      document.querySelector("#bar").style.width = `${Math.round(data.congestion_index * 100)}%`;
      await loadHistory();
    } catch (err) { errorBox.textContent = err.message; }
  });
}
async function loadHistory() {
  const tbody = document.querySelector("#history");
  if (!tbody) return;
  try {
    const rows = await (await fetch("/api/history")).json();
    tbody.innerHTML = rows.length ? rows.map(r => `<tr class="border-b border-white/5"><td class="p-4">${escapeHtml(r.location)}</td><td class="p-4">${String(r.hour).padStart(2,"0")}:00</td><td class="p-4">${Number(r.vehicle_count).toLocaleString()}</td><td class="p-4">${escapeHtml(r.level)}</td><td class="p-4 text-slate-400">${escapeHtml(r.predicted_at)}</td></tr>`).join("") : '<tr><td colspan="5" class="p-5 text-slate-500">No predictions yet.</td></tr>';
  } catch { tbody.innerHTML = '<tr><td colspan="5" class="p-5 text-rose-300">Could not load history.</td></tr>'; }
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
}
document.querySelector("#refresh-history")?.addEventListener("click", loadHistory);
loadHistory();
