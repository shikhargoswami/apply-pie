// Admin dashboard charts: small dependency-free SVG column and line charts with hover tooltips.
// Colours come from CSS variables (--viz-1, --viz-2), so light/dark switches without a re-render.
// Every chart has a server-rendered table view next to it; tooltips only add convenience.
(function () {
  const source = document.getElementById("chart-data");
  if (!source) return;
  const S = JSON.parse(source.textContent).series;
  const NS = "http://www.w3.org/2000/svg";

  const fmt = (n) => (n >= 10000 ? `${+(n / 1000).toFixed(n >= 100000 ? 0 : 1)}K` : Number(n).toLocaleString("en-IN"));
  const dayLabel = (d) => new Date(`${d}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  const svg = (tag, attrs) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  };
  function niceMax(v) {
    if (v <= 4) return 4;
    const p = 10 ** Math.floor(Math.log10(v));
    for (const m of [1, 2, 4, 5, 10]) if (m * p >= v) return m * p;
    return 10 * p;
  }

  // One shared tooltip. Values lead (bold), names follow; text via textContent only.
  const tip = document.createElement("div");
  tip.className = "viz-tip";
  tip.hidden = true;
  document.body.append(tip);
  function showTip(evt, title, rows) {
    tip.replaceChildren();
    const t = document.createElement("div");
    t.className = "viz-tip-t";
    t.textContent = title;
    tip.append(t);
    for (const r of rows) {
      const row = document.createElement("div");
      row.className = "viz-tip-r";
      if (r.key) {
        const k = document.createElement("span");
        k.className = "viz-key";
        k.style.background = `var(${r.key})`;
        row.append(k);
      }
      const v = document.createElement("b");
      v.textContent = fmt(r.value);
      const n = document.createElement("span");
      n.textContent = r.name;
      row.append(v, n);
      tip.append(row);
    }
    tip.hidden = false;
    const x = Math.min(evt.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    const y = Math.max(8, evt.clientY - tip.offsetHeight - 12);
    tip.style.left = `${x + window.scrollX}px`;
    tip.style.top = `${y + window.scrollY}px`;
  }
  const hideTip = () => { tip.hidden = true; };

  function frame(el, max) {
    const W = Math.max(260, el.clientWidth), H = 190, m = { l: 34, r: 10, t: 10, b: 24 };
    const root = svg("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
                              "aria-label": el.dataset.label || "" });
    const top = niceMax(max), ticks = top % 2 ? [0, top] : [0, top / 2, top];
    const y = (v) => m.t + (H - m.t - m.b) * (1 - v / top);
    for (const t of ticks) {
      root.append(svg("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: t ? "viz-grid" : "viz-base" }));
      const label = svg("text", { x: m.l - 6, y: y(t) + 4, "text-anchor": "end", class: "viz-tick" });
      label.textContent = fmt(t);
      root.append(label);
    }
    return { root, W, H, m, y, plotW: W - m.l - m.r };
  }

  function xLabels(f, n, xAt) {
    const idx = n <= 1 ? [0] : [0, Math.floor((n - 1) / 2), n - 1];
    idx.forEach((i, k) => {
      const t = svg("text", { x: xAt(i), y: f.H - 6, class: "viz-tick",
                              "text-anchor": k === 0 ? "start" : k === idx.length - 1 ? "end" : "middle" });
      t.textContent = dayLabel(S.days[i]);
      f.root.append(t);
    });
  }

  // Columns: <=24px wide, 4px rounded top, square on the baseline, 2px gap; the band is the hit target.
  function columns(el) {
    const key = el.dataset.series, values = S[key], extra = el.dataset.extra;
    const f = frame(el, Math.max(...values));
    const band = f.plotW / values.length, w = Math.max(1, Math.min(24, band - 2));
    const xAt = (i) => f.m.l + band * i + band / 2;
    values.forEach((v, i) => {
      const x = xAt(i) - w / 2, y0 = f.y(0), y1 = f.y(v), h = y0 - y1;
      let bar = null;
      if (v > 0) {
        const r = Math.min(4, w / 2, h);
        bar = svg("path", { class: "viz-bar", d: `M${x},${y0} V${y1 + r} Q${x},${y1} ${x + r},${y1} H${x + w - r} `
                                                + `Q${x + w},${y1} ${x + w},${y1 + r} V${y0} Z` });
        f.root.append(bar);
      }
      const hit = svg("rect", { x: f.m.l + band * i, y: f.m.t, width: band, height: y0 - f.m.t, class: "viz-hit" });
      hit.addEventListener("pointermove", (e) => {
        bar && bar.classList.add("on");
        const rows = [{ name: el.dataset.label, value: v, key: "--viz-1" }];
        if (extra) rows.push({ name: extra.split(":")[1], value: S[extra.split(":")[0]][i] });
        showTip(e, dayLabel(S.days[i]), rows);
      });
      hit.addEventListener("pointerleave", () => { bar && bar.classList.remove("on"); hideTip(); });
      f.root.append(hit);
    });
    xLabels(f, values.length, xAt);
    el.replaceChildren(f.root);
  }

  // Lines: 2px, crosshair snaps to the nearest day, one tooltip lists every series.
  function lines(el) {
    const keys = el.dataset.series.split(","), names = el.dataset.names.split(",");
    const n = S.days.length;
    const f = frame(el, Math.max(...keys.flatMap((k) => S[k])));
    const step = n > 1 ? f.plotW / (n - 1) : 0;
    const xAt = (i) => f.m.l + step * i;
    keys.forEach((k, s) => {
      const d = S[k].map((v, i) => `${i ? "L" : "M"}${xAt(i)},${f.y(v)}`).join(" ");
      f.root.append(svg("path", { d, class: `viz-line s${s + 1}` }));
      f.root.append(svg("circle", { cx: xAt(n - 1), cy: f.y(S[k][n - 1]), r: 4, class: `viz-dot s${s + 1}` }));
    });
    const cross = svg("line", { y1: f.m.t, y2: f.y(0), class: "viz-cross", visibility: "hidden" });
    f.root.append(cross);
    const hit = svg("rect", { x: f.m.l, y: f.m.t, width: f.plotW, height: f.y(0) - f.m.t, class: "viz-hit" });
    hit.addEventListener("pointermove", (e) => {
      const box = f.root.getBoundingClientRect();
      const i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - box.left - f.m.l) / (step || 1))));
      cross.setAttribute("x1", xAt(i));
      cross.setAttribute("x2", xAt(i));
      cross.setAttribute("visibility", "visible");
      showTip(e, dayLabel(S.days[i]), keys.map((k, s) => ({ name: names[s], value: S[k][i], key: `--viz-${s + 1}` })));
    });
    hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
    f.root.append(hit);
    xLabels(f, n, xAt);
    el.replaceChildren(f.root);
  }

  const draw = () => document.querySelectorAll("[data-chart]").forEach((el) =>
    (el.dataset.chart === "line" ? lines : columns)(el));
  draw();
  let pending;
  window.addEventListener("resize", () => { clearTimeout(pending); pending = setTimeout(draw, 150); });
})();
