const state = {
  rows: [],
  from: "2014-01-03",
  to: "2017-12-30",
  region: new Set(),
  segment: new Set(),
  category: new Set(),
  cross: null,
  sortKey: "profit",
  sortDir: -1,
  query: "",
};

const money = (value) => {
  const sign = value < 0 ? "-" : "";
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  return `${sign}$${Math.round(abs).toLocaleString("en-US")}`;
};
const pct = (value) => `${value >= 0 ? "+" : ""}${(value * 100).toFixed(1)}%`;

function passes(row) {
  if (row.d < state.from || row.d > state.to) return false;
  if (state.region.size && !state.region.has(row.r)) return false;
  if (state.segment.size && !state.segment.has(row.g)) return false;
  if (state.category.size && !state.category.has(row.c)) return false;
  if (state.cross && row[state.cross.key] !== state.cross.value) return false;
  return true;
}

function filtered() {
  return state.rows.filter(passes);
}

function priorRows() {
  const current = filtered();
  if (!current.length) return { current, prior: [], year: null, priorYear: null };
  const year = Math.max(...current.map((row) => Number(row.d.slice(0, 4))));
  const priorYear = year - 1;
  const saved = state.cross;
  const prior = state.rows.filter((row) => {
    if (Number(row.d.slice(0, 4)) !== priorYear) return false;
    if (state.region.size && !state.region.has(row.r)) return false;
    if (state.segment.size && !state.segment.has(row.g)) return false;
    if (state.category.size && !state.category.has(row.c)) return false;
    if (saved && row[saved.key] !== saved.value) return false;
    return true;
  });
  return { current, prior, year, priorYear };
}

function totals(rows) {
  const orders = new Set();
  let sales = 0;
  let profit = 0;
  let qty = 0;
  for (const row of rows) {
    sales += row.a;
    profit += row.p;
    qty += row.q;
    orders.add(row.o);
  }
  return { sales, profit, qty, orders: orders.size, margin: sales ? profit / sales : 0, aov: orders.size ? sales / orders.size : 0 };
}

function group(rows, key) {
  const map = new Map();
  for (const row of rows) {
    const name = row[key];
    if (!map.has(name)) map.set(name, { name, sales: 0, profit: 0, qty: 0, orders: new Set() });
    const item = map.get(name);
    item.sales += row.a;
    item.profit += row.p;
    item.qty += row.q;
    item.orders.add(row.o);
  }
  return [...map.values()].map((item) => ({ ...item, orders: item.orders.size, margin: item.sales ? item.profit / item.sales : 0 }));
}

function months(rows) {
  const map = new Map();
  for (const row of rows) {
    const key = row.d.slice(0, 7);
    if (!map.has(key)) map.set(key, { name: key, sales: 0, profit: 0 });
    map.get(key).sales += row.a;
    map.get(key).profit += row.p;
  }
  return [...map.values()].sort((a, b) => a.name.localeCompare(b.name));
}

function toggleCross(key, value) {
  if (state.cross && state.cross.key === key && state.cross.value === value) state.cross = null;
  else state.cross = { key, value };
  render();
}

function layout(title) {
  const dark = document.documentElement.dataset.theme === "dark";
  return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "Source Sans 3, Segoe UI, sans-serif", color: dark ? "#e7eef3" : "#1c2430" },
    margin: { l: 48, r: 16, t: 36, b: 40 },
    title: { text: title, x: 0, xanchor: "left", font: { size: 15 } },
    hovermode: "closest",
  };
}

function plot(id, data, title, onClick, axis) {
  const node = document.getElementById(id);
  if (!node || !window.Plotly) return;
  Plotly.react(node, data, { ...layout(title), ...axis }, { displayModeBar: false, responsive: true });
  node.__onClick = onClick;
  if (!node.dataset.bound) {
    node.on("plotly_click", (event) => node.__onClick(event.points[0]));
    node.dataset.bound = "1";
  }
}

function kpiCard(label, value, note, change) {
  const cls = change == null ? "" : change >= 0 ? "up" : "down";
  return `<article class="card kpi"><span>${label}</span><strong>${value}</strong><em class="${cls}">${note}</em></article>`;
}

function renderKpis(pack) {
  const node = document.getElementById("kpis");
  if (!node) return;
  const all = totals(pack.current);
  const latest = totals(pack.current.filter((row) => row.d.startsWith(String(pack.year))));
  const then = totals(pack.prior);
  const delta = (a, b) => (b ? (a - b) / Math.abs(b) : null);
  const note = (change) => (change == null ? "No prior year in this cut" : `${pack.year} vs ${pack.priorYear} ${pct(change)}`);
  const salesChange = delta(latest.sales, then.sales);
  const profitChange = delta(latest.profit, then.profit);
  const marginChange = delta(latest.margin, then.margin);
  const orderChange = delta(latest.orders, then.orders);
  node.innerHTML = [
    kpiCard("Sales", money(all.sales), note(salesChange), salesChange),
    kpiCard("Profit", money(all.profit), note(profitChange), profitChange),
    kpiCard("Margin", `${(all.margin * 100).toFixed(1)}%`, note(marginChange), marginChange),
    kpiCard("Orders", all.orders.toLocaleString("en-US"), note(orderChange), orderChange),
  ].join("");
}

function renderInsights(rows) {
  const node = document.getElementById("insights");
  if (!node) return;
  const regions = group(rows, "r").sort((a, b) => b.profit - a.profit);
  const subs = group(rows, "s").sort((a, b) => a.profit - b.profit);
  const cats = group(rows, "c").sort((a, b) => a.margin - b.margin);
  const worst = subs[0];
  const bestRegion = regions[0];
  const weakCat = cats[0];
  const highDiscount = rows.filter((row) => row.u > 0.2);
  const high = totals(highDiscount);
  node.innerHTML = `<h2>Key insights</h2><ul>
    <li>${bestRegion ? `${bestRegion.name} contributes ${money(bestRegion.profit)} of profit in this cut, at a ${(bestRegion.margin * 100).toFixed(1)}% margin.` : "No rows in this cut."}</li>
    <li>${weakCat ? `${weakCat.name} is the thin category, at a ${(weakCat.margin * 100).toFixed(1)}% margin.` : ""}</li>
    <li>${worst ? `${worst.name} is the weakest sub-category, at ${money(worst.profit)}.` : ""}</li>
    <li>Lines discounted above 20% make ${money(high.profit)} on ${money(high.sales)} of sales in this cut.</li>
  </ul>`;
}

function renderExecutive(rows) {
  const series = months(rows);
  plot("trend", [
    { type: "scatter", mode: "lines", name: "Sales", x: series.map((d) => d.name), y: series.map((d) => d.sales), line: { color: "#1A5F7A", width: 2 } },
    { type: "scatter", mode: "lines", name: "Profit", x: series.map((d) => d.name), y: series.map((d) => d.profit), line: { color: "#C17F3E", width: 2 } },
  ], "Sales and profit by month", () => {}, { xaxis: { title: "" }, yaxis: { title: "" } });
  const regions = group(rows, "r").sort((a, b) => b.profit - a.profit);
  plot("region", [{
    type: "bar",
    x: regions.map((d) => d.name),
    y: regions.map((d) => d.profit),
    marker: { color: "#1A5F7A" },
    hovertemplate: "%{x}<br>Profit %{y:$,.0f}<extra></extra>",
  }], "Profit by region", (point) => toggleCross("r", point.x), {});
  const cats = group(rows, "c");
  plot("category", [{
    type: "bar",
    x: cats.map((d) => d.name),
    y: cats.map((d) => d.margin * 100),
    marker: { color: "#C17F3E" },
    hovertemplate: "%{x}<br>Margin %{y:.1f}%<extra></extra>",
  }], "Margin by category", (point) => toggleCross("c", point.x), { yaxis: { ticksuffix: "%" } });
}

function renderDrill(rows) {
  const subs = group(rows, "s").sort((a, b) => a.profit - b.profit);
  plot("subcat", [{
    type: "bar",
    orientation: "h",
    y: subs.map((d) => d.name),
    x: subs.map((d) => d.profit),
    marker: { color: subs.map((d) => (d.profit < 0 ? "#B42318" : "#1A5F7A")) },
    hovertemplate: "%{y}<br>Profit %{x:$,.0f}<extra></extra>",
  }], "Profit by sub-category", (point) => toggleCross("s", point.y), { margin: { l: 110, r: 16, t: 36, b: 40 }, height: 520 });
  const states = group(rows, "t").sort((a, b) => b.sales - a.sales).slice(0, 12);
  plot("states", [{
    type: "bar",
    x: states.map((d) => d.name),
    y: states.map((d) => d.sales),
    marker: { color: "#4C6A7A" },
    hovertemplate: "%{x}<br>Sales %{y:$,.0f}<extra></extra>",
  }], "Top states by sales", (point) => toggleCross("t", point.x), {});
}

function renderTable(rows) {
  const body = document.getElementById("table-body");
  if (!body) return;
  const query = state.query.toLowerCase();
  let items = group(rows, "s").filter((item) => item.name.toLowerCase().includes(query));
  items.sort((a, b) => {
    if (state.sortKey === "name") return a.name.localeCompare(b.name) * state.sortDir;
    return (a[state.sortKey] - b[state.sortKey]) * state.sortDir;
  });
  body.innerHTML = items.map((item) => `<tr><td>${item.name}</td><td>${money(item.sales)}</td><td>${money(item.profit)}</td><td>${(item.margin * 100).toFixed(1)}%</td><td>${item.orders.toLocaleString("en-US")}</td></tr>`).join("");
}

function exportCsv(rows) {
  const header = ["date", "region", "segment", "category", "subcategory", "state", "ship_mode", "sales", "profit", "quantity", "discount", "order_id"];
  const lines = rows.map((row) => [row.d, row.r, row.g, row.c, row.s, row.t, row.m, row.a, row.p, row.q, row.u, row.o].join(","));
  const blob = new Blob([[header.join(","), ...lines].join("\n")], { type: "text/csv" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "superstore-filtered.csv";
  link.click();
}

function render() {
  const pack = priorRows();
  renderKpis(pack);
  renderInsights(pack.current);
  renderExecutive(pack.current);
  renderDrill(pack.current);
  renderTable(pack.current);
  const chip = document.getElementById("cross");
  if (chip) chip.textContent = state.cross ? `Filtered by ${state.cross.value}. Click it again to clear.` : "Click a bar to filter every chart.";
}

function checkboxGroup(title, values, key) {
  const box = document.createElement("div");
  box.innerHTML = `<h2>${title}</h2>`;
  const wrap = document.createElement("div");
  wrap.className = "checks";
  values.forEach((value) => {
    const label = document.createElement("label");
    label.innerHTML = `<input type="checkbox" value="${value}"> ${value}`;
    label.querySelector("input").addEventListener("change", (event) => {
      if (event.target.checked) state[key].add(value);
      else state[key].delete(value);
      render();
    });
    wrap.appendChild(label);
  });
  box.appendChild(wrap);
  return box;
}

function buildFilters() {
  const aside = document.getElementById("filters");
  aside.innerHTML = "<h2>Filters</h2>";
  const from = document.createElement("input");
  from.type = "date";
  from.value = state.from;
  const to = document.createElement("input");
  to.type = "date";
  to.value = state.to;
  from.addEventListener("change", () => { state.from = from.value; render(); });
  to.addEventListener("change", () => { state.to = to.value; render(); });
  const fromLabel = document.createElement("label");
  fromLabel.textContent = "From";
  const toLabel = document.createElement("label");
  toLabel.textContent = "To";
  aside.append(fromLabel, from, toLabel, to);
  aside.append(checkboxGroup("Region", [...new Set(state.rows.map((row) => row.r))].sort(), "region"));
  aside.append(checkboxGroup("Segment", [...new Set(state.rows.map((row) => row.g))].sort(), "segment"));
  aside.append(checkboxGroup("Category", [...new Set(state.rows.map((row) => row.c))].sort(), "category"));
  const clear = document.createElement("button");
  clear.textContent = "Clear filters";
  clear.className = "export";
  clear.style.marginTop = "12px";
  clear.addEventListener("click", () => {
    state.region.clear();
    state.segment.clear();
    state.category.clear();
    state.cross = null;
    state.from = "2014-01-03";
    state.to = "2017-12-30";
    buildFilters();
    render();
  });
  aside.append(clear);
}

async function start() {
  const response = await fetch("data/lines.json");
  state.rows = await response.json();
  document.getElementById("status")?.remove();
  buildFilters();
  document.querySelectorAll("th[data-key]").forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.key;
      state.sortDir = state.sortKey === key ? state.sortDir * -1 : -1;
      state.sortKey = key;
      render();
    });
  });
  document.getElementById("search")?.addEventListener("input", (event) => {
    state.query = event.target.value;
    render();
  });
  document.getElementById("export")?.addEventListener("click", () => exportCsv(filtered()));
  document.getElementById("theme")?.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("theme", next);
    render();
  });
  const saved = localStorage.getItem("theme");
  if (saved) document.documentElement.dataset.theme = saved;
  render();
}

start();
