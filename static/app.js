const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const money = (n) => "$" + Number(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const PART_LABEL = { cpu: "CPU", gpu: "Graphics card", motherboard: "Motherboard", memory: "Memory", storage: "Storage",
  psu: "Power supply", case: "Case", cooler: "CPU cooler", monitor: "Monitor", keyboard_mouse: "Keyboard + mouse" };
const BARS = [["performance", "Performance", "--bar-p"], ["value", "Value", "--bar-v"], ["match", "Match", "--bar-m"], ["rating", "Rating", "--bar-r"], ["budget", "Budget use", "--bar-b"]];

async function loadMeta() {
  const m = await (await fetch("/api/meta")).json();
  const sel = $("#brand");
  for (const b of m.brands) sel.insertAdjacentHTML("beforeend", `<option>${esc(b)}</option>`);
}

function stars(r) {
  if (!r || r.avg == null) return "No ratings yet";
  return r.count == null ? `${r.avg.toFixed(1)}★ average of parts` : `${r.avg}★ (${r.count.toLocaleString()} reviews)`;
}

function card(x) {
  const bars = BARS.map(([k, label, color]) => `
    <div class="bar"><label><span>${label}</span><span>${Math.round(x.scores[k] * 100)}</span></label>
      <div class="track"><div class="fill" style="width:${x.scores[k] * 100}%;background:var(${color})"></div></div></div>`).join("");
  const specs = Object.entries(x.specs).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
  const parts = x.parts ? `<table><tr><th>Part</th><th>Product</th><th class="num">Price</th></tr>` +
    x.parts.map((p) => `<tr><th>${PART_LABEL[p.type] || p.type}</th>
      <td>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a>` : esc(p.name)}
      <div class="stars">${stars({ avg: p.rating, count: p.rating_count })}</div></td>
      <td class="num">${money(p.price)}</td></tr>`).join("") + `</table>` : "";
  const link = x.url ? `<p><a href="${esc(x.url)}" target="_blank" rel="noopener">View at Best Buy →</a></p>` : "";
  return `<article class="card">
    <div class="card-head">
      <div class="rank">#${x.rank}</div>
      <div class="title"><span class="badge ${x.kind}">${x.kind}</span><h2>${esc(x.name)}</h2>
        <div class="stars">${stars(x.rating)}</div></div>
      <div class="price">${money(x.price)}</div>
    </div>
    <div class="bars">${bars}</div>
    <ul class="reasons">${x.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    <details><summary>${x.parts ? "Specs and parts list" : "Specs"}</summary>
      <table>${specs}</table>${parts}${link}</details>
  </article>`;
}

async function search(e) {
  e?.preventDefault();
  const btn = $("button[type=submit]");
  const params = new URLSearchParams(new FormData($("#form")));
  btn.disabled = true;
  try {
    const res = await fetch("/api/recommend?" + params);
    const data = await res.json();
    if (!res.ok) { $("#summary").innerHTML = `<span class="error">${esc(data.error)}</span>`; $("#results").innerHTML = ""; return; }
    const understood = data.understood.length ? ` Understood from your description: ${data.understood.join(", ")}.` : "";
    const chips = data.filters.length
      ? `<div class="filters">${data.filters.map((f) => `<span class="chip">${esc(f)}</span>`).join("")}</div>` : "";
    $("#summary").innerHTML = (data.results.length
      ? esc(`Compared ${data.laptops} laptops and ${data.desktops} desktop builds within your budget.${understood}`)
      : data.filters.length
        ? "Nothing matches these filters within your budget. Try removing a filter or raising the budget."
        : "Nothing fits this budget and use. Try a higher budget or a different use.") + chips;
    const w = data.score_weights;
    $("#weights").textContent = `Performance ${Math.round(w.performance * 100)}% · Value ${Math.round(w.value * 100)}% · ` +
      `Match ${Math.round(w.match * 100)}% · Rating ${Math.round(w.rating * 100)}% · Budget use ${Math.round(w.budget * 100)}%`;
    $("#results").innerHTML = data.results.map(card).join("");
  } catch (err) {
    $("#summary").innerHTML = `<span class="error">Something went wrong: ${esc(err.message)}</span>`;
  } finally {
    btn.disabled = false;
  }
}

function countFilters() {
  const n = [...$("#more").querySelectorAll("select")].filter((s) => s.value).length + ($("#more [name=oled]").checked ? 1 : 0);
  $("#active-count").textContent = n ? `(${n} active)` : "";
}

$("#form").addEventListener("submit", search);
$("#more").addEventListener("change", countFilters);
$("#reset-filters").addEventListener("click", () => {
  $("#more").querySelectorAll("select").forEach((s) => { s.value = ""; });
  $("#more [name=oled]").checked = false;
  countFilters();
  search();
});
loadMeta().then(search);
