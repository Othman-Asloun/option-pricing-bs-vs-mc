import { lineChart, barChart, compact } from "./charts.js";

const $ = (id) => document.getElementById(id);
const DEFAULTS = { kind: "call", S0: 100, K: 100, T: 1, r: 5, sigma: 20, n: 100000, method: "control", seed: 42 };
const state = { ...DEFAULTS };
const cache = {};          // last API payloads, kept so charts can be re-drawn on resize / theme change
let inflight = null;       // AbortController of the running refresh
let timer = null;
let shownPrice = 0;

const METHOD_NAMES = { standard: "Standard", antithetic: "Antithetic variates", control: "Control variate" };
const col = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const fixed = (d) => (v) => v.toFixed(d);

/* ------------------------------------------------------------------ API */
async function api(path, body, signal) {
  const res = await fetch(`/api/${path}`, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res.json();
}

const option = () => ({
  kind: state.kind, S0: state.S0, K: state.K, T: state.T, r: state.r / 100, sigma: state.sigma / 100,
});
const sim = () => ({ ...option(), n: state.n, method: state.method, seed: state.seed });

function setStatus(kind, text) {
  const s = $("status");
  s.className = `status ${kind}`;
  s.querySelector("span").textContent = text;
}

/* ------------------------------------------------------------------ render */
function fmtPrice(v) {
  const [i, d] = v.toFixed(4).split(".");
  return `${i}.${d.slice(0, 2)}<span class="dec">${d.slice(2)}</span>`;
}

function animatePrice(to) {
  const from = shownPrice, t0 = performance.now();
  const step = (t) => {
    const k = Math.min(1, (t - t0) / 380), e = 1 - (1 - k) ** 3;
    $("heroPrice").innerHTML = fmtPrice(from + (to - from) * e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  shownPrice = to;
}

function renderHero(d) {
  animatePrice(d.price);
  $("heroLabel").textContent = `Monte Carlo · ${METHOD_NAMES[d.method]}`;
  $("heroKind").textContent = state.kind === "call" ? "Call" : "Put";
  const pill = $("heroDelta");
  pill.textContent = `${d.gap >= 0 ? "+" : "−"}${Math.abs(d.gap).toFixed(4)} vs exact`;
  pill.classList.toggle("neg", d.gap < 0);
  $("heroSigma").textContent = `${Math.abs(d.gap_in_se).toFixed(2)} standard error${Math.abs(d.gap_in_se) === 1 ? "" : "s"}`;
  $("sExact").textContent = d.exact.toFixed(4);
  $("sSE").textContent = d.se.toFixed(4);
  $("sCI").textContent = `[${d.ci[0].toFixed(4)} ; ${d.ci[1].toFixed(4)}]`;
  const b = $("badge");
  b.className = `badge ${d.inside ? "ok" : "ko"}`;
  b.querySelector("span").textContent = d.inside
    ? "Exact price lies inside the confidence interval"
    : "Exact price outside the 95% interval (expected about 1 run in 20)";
}

function renderDist() {
  const d = cache.dist;
  if (!d) return;
  lineChart($("chartDist"), [
    { name: "Simulated S_T", type: "bars", x: d.hist.x, y: d.hist.y, color: col("--c1") },
    { name: "Theoretical log-normal", x: d.density.x, y: d.density.y, color: col("--c2"), width: 3 },
  ], {
    height: 300, xLabel: "Terminal price S_T", yFmt: fixed(3), tipFmt: fixed(4), xFmt: (v) => compact(Math.round(v)),
    tipXFmt: (v) => `S_T = ${v.toFixed(1)}`,
    vlines: [{ x: d.strike, label: "K", color: "#ff5a5f" }],
  });
}

function renderPayoff() {
  const d = cache.payoff;
  if (!d) return;
  lineChart($("chartPayoff"), [
    { name: "Payoff at maturity", x: d.spots, y: d.payoff, color: col("--muted"), dash: "5 5", width: 2 },
    { name: "Option value today", x: d.spots, y: d.value, color: col("--c1"), area: true, width: 3 },
  ], {
    height: 280, xLabel: "Spot price", yFmt: fixed(0), tipFmt: fixed(2), xFmt: (v) => Math.round(v),
    tipXFmt: (v) => `Spot = ${v.toFixed(1)}`,
    points: [{ x: d.spot, y: d.price, color: col("--c2") }],
  });
}

function renderVariance() {
  const d = cache.variance;
  if (!d) return;
  const colors = [col("--c1"), col("--c2"), col("--c3")];
  barChart($("chartVar"), d.rows.map((r, i) => ({ label: r.label, value: r.se, color: colors[i] })),
    { height: 240, fmt: (v) => v.toFixed(v < 0.001 ? 5 : 4) });
  $("gainRow").innerHTML = d.rows.map((r, i) =>
    `<span class="gain"><i style="background:${colors[i]}"></i>${r.label}<em>${r.gain.toFixed(1)}× variance gain</em></span>`).join("");
}

function renderConv() {
  const d = cache.conv;
  if (!d) return;
  const colors = [col("--c1"), col("--c2"), col("--c3")];
  const base = d.series[0].rmse[0] * Math.sqrt(d.ns[0]);
  const series = d.series.map((s, i) => ({ name: s.label, x: d.ns, y: s.rmse, color: colors[i], markers: true, width: 2.75 }));
  series.push({ name: "Reference ∝ 1/√N", x: d.ns, y: d.ns.map((n) => base / Math.sqrt(n)), color: col("--muted"), dash: "5 5", width: 1.75, noTip: true });
  lineChart($("chartConv"), series, {
    height: 360, xScale: "log", yScale: "log", xLabel: "Number of simulations N",
    yFmt: (v) => (v >= 1 ? v.toFixed(0) : +v.toPrecision(1)), tipFmt: (v) => v.toFixed(4),
    tipXFmt: (v) => `N = ${compact(v)}`,
  });
  $("convChips").innerHTML = d.series.map((s, i) =>
    `<span class="slope"><i style="background:${colors[i]}"></i>${s.label}<em>slope ${s.slope.toFixed(3)} (theory −0.5)</em></span>`).join("");
}

const renderAll = () => { renderDist(); renderPayoff(); renderVariance(); renderConv(); };

/* ------------------------------------------------------------------ data flow */
async function refresh() {
  inflight?.abort();
  inflight = new AbortController();
  const { signal } = inflight;
  setStatus("busy up", "Computing…");
  document.body.classList.add("loading");
  try {
    const [price, variance, dist, payoff] = await Promise.all([
      api("price", sim(), signal), api("variance", sim(), signal),
      api("distribution", sim(), signal), api("payoff", option(), signal),
    ]);
    Object.assign(cache, { variance, dist, payoff });
    renderHero(price);
    renderDist(); renderPayoff(); renderVariance();
    setStatus("up", `API online · N = ${compact(state.n)}`);
    if (cache.conv) $("runConv").textContent = "Re-run study";
  } catch (e) {
    if (e.name !== "AbortError") setStatus("down", "API unreachable");
  } finally {
    document.body.classList.remove("loading");
  }
}

const schedule = () => { clearTimeout(timer); timer = setTimeout(refresh, 220); };

async function runConvergence() {
  const btn = $("runConv");
  btn.disabled = true; btn.textContent = "Running…";
  setStatus("busy up", "Running convergence study…");
  try {
    cache.conv = await api("convergence", { ...option(), reps: 30 });
    renderConv();
    setStatus("up", "API online");
  } catch { setStatus("down", "Study failed"); }
  btn.disabled = false; btn.textContent = "Re-run study";
}

/* ------------------------------------------------------------------ controls */
const SLIDERS = {
  s0: { key: "S0", fmt: (v) => v.toFixed(0) },
  k: { key: "K", fmt: (v) => v.toFixed(0) },
  t: { key: "T", fmt: (v) => `${v.toFixed(2)} y` },
  r: { key: "r", fmt: (v) => `${v.toFixed(2)} %` },
  sigma: { key: "sigma", fmt: (v) => `${v.toFixed(0)} %` },
};

function paintSlider(id) {
  const el = $(id), cfg = SLIDERS[id];
  const pct = ((el.value - el.min) / (el.max - el.min)) * 100;
  el.style.setProperty("--pct", `${pct}%`);
  $(`o_${id}`).textContent = cfg.fmt(+el.value);
}

function bindSliders() {
  for (const id of Object.keys(SLIDERS)) {
    const el = $(id);
    el.addEventListener("input", () => { state[SLIDERS[id].key] = +el.value; paintSlider(id); schedule(); });
    paintSlider(id);
  }
}

function bindGroup(containerId, attr, key, parse = (v) => v) {
  const box = $(containerId);
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    state[key] = parse(b.dataset[attr]);
    box.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    schedule();
  });
}

function syncControls() {
  for (const [id, cfg] of Object.entries(SLIDERS)) { $(id).value = state[cfg.key]; paintSlider(id); }
  $("seed").value = state.seed;
  $("kindSeg").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.kind === state.kind));
  $("nPills").querySelectorAll("button").forEach((b) => b.classList.toggle("on", +b.dataset.n === state.n));
  $("mPills").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.method === state.method));
}

function bindTheme() {
  const saved = localStorage.getItem("theme");
  const prefersLight = window.matchMedia("(prefers-color-scheme: light)").matches;
  document.documentElement.dataset.theme = saved || (prefersLight ? "light" : "dark");
  $("theme").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("theme", next);
    renderAll();
  });
}

/* ------------------------------------------------------------------ boot */
bindTheme();
bindSliders();
bindGroup("kindSeg", "kind", "kind");
bindGroup("nPills", "n", "n", Number);
bindGroup("mPills", "method", "method");
$("seed").addEventListener("input", (e) => { state.seed = Math.max(0, Math.floor(+e.target.value || 0)); schedule(); });
$("reset").addEventListener("click", () => { Object.assign(state, DEFAULTS); syncControls(); schedule(); });
$("runConv").addEventListener("click", runConvergence);

let resizeTimer;
window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(renderAll, 150); });

api("health").then(() => refresh().then(runConvergence)).catch(() => setStatus("down", "API unreachable"));
