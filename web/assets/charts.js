/* Minimal dependency-free SVG charts: line / area / bars, linear or log axes, hover tooltip. */

const SVG_NS = "http://www.w3.org/2000/svg";

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function node(tag, attrs = {}, parent) {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
}

export function compact(v) {
  const a = Math.abs(v);
  if (a >= 1e6) return `${+(v / 1e6).toFixed(1)}M`;
  if (a >= 1e3) return `${+(v / 1e3).toFixed(1)}k`;
  if (a === 0) return "0";
  if (a < 0.01) return v.toExponential(0);
  return `${+v.toPrecision(3)}`;
}

function niceTicks(min, max, count = 5) {
  const span = max - min || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const ticks = [];
  for (let t = Math.ceil(min / step) * step; t <= max + 1e-9; t += step) ticks.push(+t.toPrecision(12));
  return ticks;
}

function logTicks(min, max) {
  const lo = Math.floor(Math.log10(min));
  const hi = Math.ceil(Math.log10(max));
  const mults = hi - lo >= 4 ? [1] : [1, 2, 5];
  const ticks = [];
  for (let d = lo; d <= hi; d++) for (const m of mults) {
    const t = m * 10 ** d;
    if (t >= min * 0.999 && t <= max * 1.001) ticks.push(t);
  }
  return ticks;
}

function legend(host, series) {
  const box = document.createElement("div");
  box.className = "legend";
  for (const s of series) {
    if (s.hideLegend) continue;
    const item = document.createElement("span");
    item.innerHTML = `<i style="background:${s.color}"></i>${s.name}`;
    box.appendChild(item);
  }
  host.appendChild(box);
}

/**
 * series: [{name, x[], y[], color, type: "line"|"bars", area, dash, width, hideLegend}]
 * opts: {height, xScale, yScale, xLabel, yLabel, xFmt, yFmt, vlines:[{x,label,color}],
 *        points:[{x,y,color,label}], xDomain, yDomain}
 */
export function lineChart(host, series, opts = {}) {
  host.innerHTML = "";
  host.style.position = "relative";
  const W = Math.max(host.clientWidth, 260);
  const H = opts.height || 300;
  const m = { l: 52, r: 14, t: 12, b: opts.xLabel ? 44 : 30 };
  const xLog = opts.xScale === "log";
  const yLog = opts.yScale === "log";
  const xFmt = opts.xFmt || compact;
  const yFmt = opts.yFmt || compact;

  const all = (key) => series.flatMap((s) => s[key]);
  let [x0, x1] = opts.xDomain || [Math.min(...all("x")), Math.max(...all("x"))];
  let [y0, y1] = opts.yDomain || [Math.min(...all("y")), Math.max(...all("y"))];
  const hasFill = series.some((s) => s.type === "bars" || s.area);
  if (!yLog && hasFill) y0 = Math.min(0, y0);
  if (!opts.yDomain) {
    if (yLog) { y0 /= 1.4; y1 *= 1.4; } else { const pad = (y1 - y0) * 0.08 || 1; y1 += pad; if (!hasFill) y0 -= pad; }
  }

  const fx = xLog ? Math.log10 : (v) => v;
  const fy = yLog ? Math.log10 : (v) => v;
  const sx = (v) => m.l + ((fx(v) - fx(x0)) / (fx(x1) - fx(x0))) * (W - m.l - m.r);
  const sy = (v) => H - m.b - ((fy(v) - fy(y0)) / (fy(y1) - fy(y0))) * (H - m.t - m.b);

  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img" }, host);
  const grid = css("--grid"), muted = css("--muted");

  const xt = xLog ? logTicks(x0, x1) : niceTicks(x0, x1, Math.max(3, Math.floor(W / 110)));
  const yt = yLog ? logTicks(y0, y1) : niceTicks(y0, y1, 5);
  for (const t of yt) {
    node("line", { x1: m.l, x2: W - m.r, y1: sy(t), y2: sy(t), stroke: grid, "stroke-width": 1 }, svg);
    node("text", { x: m.l - 10, y: sy(t) + 4, "text-anchor": "end", fill: muted, "font-size": 11 }, svg).textContent = yFmt(t);
  }
  for (const t of xt) {
    node("text", { x: sx(t), y: H - m.b + 18, "text-anchor": "middle", fill: muted, "font-size": 11 }, svg).textContent = xFmt(t);
  }
  if (opts.xLabel) node("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle", fill: muted, "font-size": 11 }, svg).textContent = opts.xLabel;
  if (opts.yLabel) {
    const t = node("text", { transform: `translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`, "text-anchor": "middle", fill: muted, "font-size": 11 }, svg);
    t.textContent = opts.yLabel;
  }

  // gradient defs for areas
  const defs = node("defs", {}, svg);
  series.forEach((s, i) => {
    if (!s.area) return;
    const g = node("linearGradient", { id: `g${host.id}${i}`, x1: 0, x2: 0, y1: 0, y2: 1 }, defs);
    node("stop", { offset: "0%", "stop-color": s.color, "stop-opacity": 0.35 }, g);
    node("stop", { offset: "100%", "stop-color": s.color, "stop-opacity": 0 }, g);
  });

  series.forEach((s, i) => {
    if (s.type === "bars") {
      const bw = Math.max(1, (sx(s.x[1] ?? s.x[0] + 1) - sx(s.x[0])) * 0.86);
      s.x.forEach((xv, j) => {
        const top = sy(s.y[j]), base = sy(Math.max(y0, 0));
        node("rect", { x: sx(xv) - bw / 2, y: top, width: bw, height: Math.max(0, base - top), rx: 2, fill: s.color, opacity: 0.55 }, svg);
      });
      return;
    }
    const d = s.x.map((xv, j) => `${j ? "L" : "M"}${sx(xv).toFixed(1)},${sy(s.y[j]).toFixed(1)}`).join("");
    if (s.area) {
      node("path", { d: `${d}L${sx(s.x.at(-1))},${sy(Math.max(y0, 0))}L${sx(s.x[0])},${sy(Math.max(y0, 0))}Z`, fill: `url(#g${host.id}${i})` }, svg);
    }
    node("path", {
      d, fill: "none", stroke: s.color, "stroke-width": s.width || 2.5, "stroke-linecap": "round",
      "stroke-linejoin": "round", "stroke-dasharray": s.dash || "none",
    }, svg);
    if (s.markers) s.x.forEach((xv, j) => node("circle", { cx: sx(xv), cy: sy(s.y[j]), r: 3.5, fill: s.color, stroke: css("--surface"), "stroke-width": 2 }, svg));
  });

  for (const v of opts.vlines || []) {
    node("line", { x1: sx(v.x), x2: sx(v.x), y1: m.t, y2: H - m.b, stroke: v.color, "stroke-dasharray": "4 4", "stroke-width": 1.5 }, svg);
    node("text", { x: sx(v.x) + 6, y: m.t + 12, fill: v.color, "font-size": 11, "font-weight": 600 }, svg).textContent = v.label;
  }
  for (const p of opts.points || []) {
    node("circle", { cx: sx(p.x), cy: sy(p.y), r: 11, fill: p.color, opacity: 0.18 }, svg);
    node("circle", { cx: sx(p.x), cy: sy(p.y), r: 5.5, fill: p.color, stroke: css("--surface"), "stroke-width": 2 }, svg);
  }

  // hover
  const cross = node("line", { y1: m.t, y2: H - m.b, stroke: muted, "stroke-width": 1, opacity: 0 }, svg);
  const tip = document.createElement("div");
  tip.className = "tooltip";
  host.appendChild(tip);
  const overlay = node("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
  overlay.addEventListener("mousemove", (e) => {
    const rect = svg.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const lead = series.find((s) => s.type !== "bars") || series[0];
    let best = 0, dist = Infinity;
    lead.x.forEach((xv, j) => { const dd = Math.abs(sx(xv) - px); if (dd < dist) { dist = dd; best = j; } });
    const xv = lead.x[best];
    cross.setAttribute("x1", sx(xv)); cross.setAttribute("x2", sx(xv)); cross.setAttribute("opacity", 0.5);
    const rows = series.filter((s) => !s.noTip).map((s) => {
      let k = 0, dm = Infinity;
      s.x.forEach((v, j) => { const dd = Math.abs(v - xv); if (dd < dm) { dm = dd; k = j; } });
      return `<div><i style="background:${s.color}"></i>${s.name}<b>${(opts.tipFmt || yFmt)(s.y[k])}</b></div>`;
    });
    tip.innerHTML = `<span>${(opts.tipXFmt || xFmt)(xv)}</span>${rows.join("")}`;
    tip.style.opacity = 1;
    const left = sx(xv) + 14 + tip.offsetWidth > W ? sx(xv) - tip.offsetWidth - 14 : sx(xv) + 14;
    tip.style.left = `${left}px`;
    tip.style.top = `${m.t + 6}px`;
  });
  overlay.addEventListener("mouseleave", () => { cross.setAttribute("opacity", 0); tip.style.opacity = 0; });

  legend(host, series);
}

/** items: [{label, value, color}] */
export function barChart(host, items, opts = {}) {
  host.innerHTML = "";
  const W = Math.max(host.clientWidth, 260);
  const H = opts.height || 260;
  const m = { l: 12, r: 12, t: 28, b: 36 };
  const fmt = opts.fmt || compact;
  const max = Math.max(...items.map((i) => i.value)) * 1.15 || 1;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H }, host);
  const slot = (W - m.l - m.r) / items.length;
  const bw = Math.min(88, slot * 0.56);
  items.forEach((it, i) => {
    const cx = m.l + slot * (i + 0.5);
    const h = (it.value / max) * (H - m.t - m.b);
    node("rect", { x: cx - bw / 2, y: H - m.b - h, width: bw, height: h, rx: 10, fill: it.color }, svg);
    node("text", { x: cx, y: H - m.b - h - 8, "text-anchor": "middle", fill: css("--text"), "font-size": 13, "font-weight": 600 }, svg).textContent = fmt(it.value);
    node("text", { x: cx, y: H - 12, "text-anchor": "middle", fill: css("--muted"), "font-size": 12 }, svg).textContent = it.label;
  });
  node("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, stroke: css("--grid") }, svg);
}
