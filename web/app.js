"use strict";
// Visualisation statique V1.9 : Canvas 2D natif, aucune bibliothèque.
// demande PROVISOIRE, moteur V1, pas de calage, aucune conclusion.
const M = window.TWIN_META, NET = window.TWIN_NET, SENS = window.TWIN_SENSORS,
  SECT = window.TWIN_SECTORS, JUNC = window.TWIN_JUNCTIONS;
const NE = M.n_edges, NH = M.n_hours;
const STATE = (() => {
  const s = atob(window.TWIN_STATE), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  return a;
})();
const [OX, OY] = NET.origin, U = NET.unit_m;
const COL = ["#2a9d8f", "#e9c46a", "#f4722b", "#b5179e", "#999"];
const cv = document.getElementById("map"), g = cv.getContext("2d");
const ch = document.getElementById("chart"), gc = ch.getContext("2d");
let hi = 0, playing = false, view = { s: 1, cx: 0, cy: 0 }, sel = null, frames = 0, t0 = performance.now();

// Géométrie : Float32 aplatie, en mètres relatifs à l'origine (y vers le haut).
const off = new Uint32Array(NE + 1), cls = new Uint8Array(NE), lanes = new Uint8Array(NE);
let total = 0;
for (let i = 0; i < NE; i++) { total += NET.edges[i][2].length / 2; off[i + 1] = total; }
const PX = new Float32Array(total), PY = new Float32Array(total);
for (let i = 0; i < NE; i++) {
  const [c, l, f] = NET.edges[i]; cls[i] = c; lanes[i] = l;
  for (let k = 0, o = off[i]; k < f.length; k += 2, o++) { PX[o] = f[k] * U; PY[o] = f[k + 1] * U; }
}
const stateClass = (b) => b === M.nodata ? 4 : (o => o < .15 ? 0 : o < .30 ? 1 : o <= .50 ? 2 : 3)(b / M.occ_quant);

function fit() {
  cv.width = cv.clientWidth; cv.height = cv.clientHeight;
}
function resetView() {
  let mx = 0, my = 0;
  for (let i = 0; i < total; i++) { if (PX[i] > mx) mx = PX[i]; if (PY[i] > my) my = PY[i]; }
  view.cx = mx / 2; view.cy = my / 2; view.s = Math.min(cv.width / mx, cv.height / my) * .95;
}
const W = (x, y) => [(x - OX - view.cx) * view.s + cv.width / 2, cv.height / 2 - (y - OY - view.cy) * view.s];

function draw() {
  g.clearRect(0, 0, cv.width, cv.height);
  if (document.getElementById("l-edges").checked) {
    const base = hi * NE;
    const paths = [0, 1, 2, 3, 4].map(() => new Path2D());
    for (let e = 0; e < NE; e++) {
      const p = paths[stateClass(STATE[base + e])];
      let [x, y] = [(PX[off[e]] - view.cx) * view.s + cv.width / 2, cv.height / 2 - (PY[off[e]] - view.cy) * view.s];
      p.moveTo(x, y);
      for (let k = off[e] + 1; k < off[e + 1]; k++)
        p.lineTo((PX[k] - view.cx) * view.s + cv.width / 2, cv.height / 2 - (PY[k] - view.cy) * view.s);
    }
    g.lineWidth = Math.max(1, Math.min(3, view.s * 9)); g.lineCap = "round";
    // ordre : fluide dessous, saturé dessus
    for (const c of [4, 0, 1, 2, 3]) { g.strokeStyle = COL[c]; g.stroke(paths[c]); }
  }
  if (document.getElementById("l-junc").checked) {
    g.fillStyle = "#0b3d91";
    for (const j of JUNC) { const [x, y] = W(j[0], j[1]); g.fillRect(x - 1.5, y - 1.5, 3, 3); }
  }
  if (document.getElementById("l-sect").checked) {
    g.strokeStyle = "#000"; g.lineWidth = 2; g.font = "bold 14px system-ui"; g.fillStyle = "#000";
    for (const z of SECT) {
      const [x, y] = W(z.x, z.y + z.w); g.strokeRect(x, y, z.w * view.s, z.w * view.s);
      g.fillText("Zone " + z.rang, x + 3, y - 4);
    }
  }
  if (document.getElementById("l-sens").checked) {
    for (const s of SENS) {
      const c = s.c[hi], m = s.m[hi]; if (c == null || m == null) continue;
      const r = c > 0 ? m / c : 1, [x, y] = W(s.x, s.y);
      g.fillStyle = r < .8 ? "#1d6fd6" : r > 1.2 ? "#d62828" : "#555";
      g.beginPath(); g.arc(x, y, s === sel ? 6 : 3.5, 0, 7); g.fill();
      g.strokeStyle = "#fff"; g.lineWidth = 1; g.stroke();
    }
  }
  frames++;
}

function chart() {
  gc.clearRect(0, 0, ch.width, ch.height);
  const info = document.getElementById("info");
  if (!sel) { info.textContent = "Cliquer un capteur : débit observé vs simulé."; return; }
  info.textContent = "Station " + sel.id + " - " + sel.name + " (heure " + M.hours[hi] + " h : obs " +
    sel.c[hi] + ", sim " + sel.m[hi] + " veh/h)";
  const vals = sel.c.concat(sel.m).filter(v => v != null), top = Math.max(1, ...vals);
  const X = i => 28 + i * (ch.width - 36) / (NH - 1), Y = v => ch.height - 20 - v / top * (ch.height - 34);
  gc.strokeStyle = "#ccc"; gc.strokeRect(28, 14, ch.width - 36, ch.height - 34);
  gc.font = "10px system-ui"; gc.fillStyle = "#333"; gc.fillText(Math.round(top), 2, 20);
  gc.fillText(M.hours[0] + " h", 24, ch.height - 6); gc.fillText(M.hours[NH - 1] + " h", ch.width - 30, ch.height - 6);
  for (const [arr, col] of [[sel.c, "#222"], [sel.m, "#d62828"]]) {
    gc.strokeStyle = col; gc.lineWidth = 1.5; gc.beginPath(); let st = false;
    arr.forEach((v, i) => { if (v == null) { st = false; return; } st ? gc.lineTo(X(i), Y(v)) : gc.moveTo(X(i), Y(v)); st = true; });
    gc.stroke();
  }
  gc.fillStyle = "#222"; gc.fillText("observé", 40, 12); gc.fillStyle = "#d62828"; gc.fillText("simulé", 90, 12);
  gc.strokeStyle = "#1d6fd6"; gc.beginPath(); gc.moveTo(X(hi), 14); gc.lineTo(X(hi), ch.height - 20); gc.stroke();
}

function setHour(i) {
  hi = i; document.getElementById("hour").value = i;
  document.getElementById("hlabel").textContent = M.hours[i] + " h";
  draw(); chart();
}
const slider = document.getElementById("hour");
slider.max = NH - 1;
slider.oninput = () => setHour(+slider.value);
document.getElementById("play").onclick = (e) => { playing = !playing; e.target.textContent = playing ? "Pause" : "Lecture"; };
setInterval(() => { if (playing) setHour((hi + 1) % NH); }, 700);
for (const id of ["l-edges", "l-sens", "l-sect", "l-junc"]) document.getElementById(id).onchange = draw;

cv.onwheel = e => {
  e.preventDefault();
  const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, f = e.deltaY < 0 ? 1.25 : .8;
  const wx = (px - cv.width / 2) / view.s + view.cx, wy = (cv.height / 2 - py) / view.s + view.cy;
  view.s *= f; view.cx = wx - (px - cv.width / 2) / view.s; view.cy = wy - (cv.height / 2 - py) / view.s; draw();
};
let drag = null, moved = false;
cv.onmousedown = e => { drag = [e.clientX, e.clientY]; moved = false; };
window.onmouseup = () => drag = null;
cv.onmousemove = e => {
  if (!drag) return; moved = true;
  view.cx -= (e.clientX - drag[0]) / view.s; view.cy += (e.clientY - drag[1]) / view.s;
  drag = [e.clientX, e.clientY]; draw();
};
cv.onclick = e => {
  if (moved) return;
  const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
  let best = null, bd = 100;
  for (const s of SENS) { const [x, y] = W(s.x, s.y), d = (x - px) ** 2 + (y - py) ** 2; if (d < bd) { bd = d; best = s; } }
  sel = best; draw(); chart();
};
window.onresize = () => { fit(); draw(); };
setInterval(() => {
  const t = performance.now(), el = document.getElementById("fps");
  el.textContent = "rendu : " + (frames * 1000 / (t - t0)).toFixed(1) + " dessins/s (mesuré à l'action)";
  frames = 0; t0 = t;
}, 2000);

fit(); resetView(); setHour(Math.min(NH - 1, M.hours.indexOf(8) >= 0 ? M.hours.indexOf(8) : 0));
window.TWIN_READY = true;
