"use strict";
// Self-contained C-alpha trace viewer: no libraries, no build step.

const STOPS = [[59, 74, 107], [142, 107, 191], [255, 159, 67]]; // flexible -> constrained
const lerp = (a, b, t) => a + (b - a) * t;
function ramp(t) {
  t = Math.min(1, Math.max(0, t));
  const [lo, hi, u] = t < 0.5 ? [STOPS[0], STOPS[1], t * 2] : [STOPS[1], STOPS[2], (t - 0.5) * 2];
  return [lerp(lo[0], hi[0], u), lerp(lo[1], hi[1], u), lerp(lo[2], hi[2], u)];
}
function chainRamp(t) { // N -> C: teal to pink
  return [lerp(40, 240, t), lerp(200, 90, t), lerp(190, 170, t)];
}

const $ = (id) => document.getElementById(id);
const canvas = $("view"), ctx = canvas.getContext("2d");
const state = { data: null, protein: null, ckpt: 0, mode: "constraint", yaw: 0.6, pitch: -0.3,
                zoom: 1, dragging: false, hover: -1, playing: false, idle: true };
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Catmull-Rom through the C-alpha positions gives a smooth tube instead of a zig-zag.
function smooth(points, sub = 5) {
  const out = [];
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[Math.max(i - 1, 0)], p1 = points[i], p2 = points[i + 1], p3 = points[Math.min(i + 2, points.length - 1)];
    for (let s = 0; s < sub; s++) {
      const t = s / sub, t2 = t * t, t3 = t2 * t;
      out.push({ res: i + t, p: [0, 1, 2].map((k) =>
        0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
               (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)) });
    }
  }
  out.push({ res: points.length - 1, p: points[points.length - 1] });
  return out;
}

function residueColor(i) {
  const n = state.protein.sequence.length;
  const profile = state.protein.profiles[String(state.data.checkpoints[state.ckpt].step)];
  return state.mode === "chain" ? chainRamp(i / Math.max(n - 1, 1)) : ramp(profile[i]);
}

function project(p, w, h) {
  const cy = Math.cos(state.yaw), sy = Math.sin(state.yaw), cp = Math.cos(state.pitch), sp = Math.sin(state.pitch);
  const x1 = p[0] * cy + p[2] * sy, z1 = -p[0] * sy + p[2] * cy;
  const y2 = p[1] * cp - z1 * sp, z2 = p[1] * sp + z1 * cp;
  const scale = Math.min(w, h) * 0.5 * state.zoom, persp = 1 / (1 - z2 * 0.35);
  return { x: w / 2 + x1 * scale * persp, y: h / 2 + y2 * scale * persp, z: z2, s: persp };
}

let projected = [];
function draw() {
  const dpr = devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) { canvas.width = w * dpr; canvas.height = h * dpr; }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (!state.protein) return;

  const pts = smooth(state.protein.coords).map((q) => ({ ...project(q.p, w, h), res: q.res }));
  projected = state.protein.coords.map((c) => project(c, w, h));
  const segs = [];
  for (let i = 0; i < pts.length - 1; i++) segs.push([pts[i], pts[i + 1]]);
  segs.sort((a, b) => (a[0].z + a[1].z) - (b[0].z + b[1].z)); // painter's algorithm, far first

  ctx.lineCap = "round";
  for (const [a, b] of segs) {
    const r = Math.min(Math.floor((a.res + b.res) / 2), state.protein.sequence.length - 1);
    const [R, G, B] = residueColor(r), fog = 0.45 + 0.55 * ((a.z + b.z) / 2 + 1) / 2;
    const hot = r === state.hover;
    ctx.strokeStyle = hot ? "#fff" : `rgba(${R | 0},${G | 0},${B | 0},${fog})`;
    ctx.lineWidth = (hot ? 9 : 6) * a.s * (0.7 + 0.3 * fog);
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
  }
}

function frame() {
  if (state.idle && !state.dragging && !reduceMotion) state.yaw += 0.0035;
  draw();
  requestAnimationFrame(frame);
}

// ---- interaction -------------------------------------------------------------
let last = null;
canvas.addEventListener("pointerdown", (e) => { state.dragging = true; state.idle = false; last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointerup", () => { state.dragging = false; });
canvas.addEventListener("pointermove", (e) => {
  if (state.dragging) {
    state.yaw += (e.clientX - last[0]) * 0.01;
    state.pitch = Math.max(-1.5, Math.min(1.5, state.pitch + (e.clientY - last[1]) * 0.01));
    last = [e.clientX, e.clientY];
  } else hoverAt(e);
});
canvas.addEventListener("pointerleave", () => setHover(-1));
canvas.addEventListener("wheel", (e) => { e.preventDefault(); state.zoom = Math.min(3, Math.max(0.5, state.zoom * (e.deltaY < 0 ? 1.08 : 0.92))); }, { passive: false });

function hoverAt(e) {
  const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  let best = -1, bestD = 14;
  projected.forEach((p, i) => { const d = Math.hypot(p.x - x, p.y - y); if (d < bestD) { bestD = d; best = i; } });
  setHover(best, x, y);
}

function setHover(i, x = 0, y = 0) {
  state.hover = i;
  const tip = $("tip");
  document.querySelectorAll(".strip b.hot").forEach((el) => el.classList.remove("hot"));
  if (i < 0) { tip.hidden = true; return; }
  const step = String(state.data.checkpoints[state.ckpt].step);
  tip.textContent = `${state.protein.sequence[i]}${i + 1} · constraint ${state.protein.profiles[step][i].toFixed(2)}`;
  tip.style.left = `${x + 12}px`; tip.style.top = `${y + 12}px`; tip.hidden = false;
  $("strip").children[i]?.classList.add("hot");
}

// ---- controls ----------------------------------------------------------------
function renderStrip() {
  const strip = $("strip"); strip.replaceChildren();
  state.protein.sequence.split("").forEach((aa, i) => {
    const cell = document.createElement("b");
    cell.title = `${aa}${i + 1}`;
    strip.appendChild(cell);
  });
  recolorStrip();
}
function recolorStrip() {
  [...$("strip").children].forEach((cell, i) => { const [R, G, B] = residueColor(i); cell.style.background = `rgb(${R | 0},${G | 0},${B | 0})`; });
}
function updateReadout() {
  const c = state.data.checkpoints[state.ckpt];
  const ppl = c.val_perplexity ? ` · validation perplexity ${c.val_perplexity.toFixed(2)}` : "";
  $("readout").textContent = `step ${c.step.toLocaleString()} (${state.ckpt + 1} of ${state.data.checkpoints.length})${ppl}`;
  recolorStrip();
}
function selectProtein(name) {
  state.protein = state.data.proteins.find((p) => p.name === name);
  document.querySelectorAll("#proteins .chip").forEach((b) => { b.classList.toggle("on", b.dataset.name === name); b.setAttribute("aria-pressed", b.dataset.name === name); });
  renderStrip(); updateReadout();
}
function setMode(mode) {
  state.mode = mode;
  for (const m of ["constraint", "chain"]) { const b = $("mode-" + m); b.classList.toggle("on", m === mode); b.setAttribute("aria-pressed", m === mode); }
  recolorStrip();
}

$("slider").addEventListener("input", (e) => { state.ckpt = +e.target.value; updateReadout(); });
$("mode-constraint").onclick = () => setMode("constraint");
$("mode-chain").onclick = () => setMode("chain");
$("play").onclick = () => {
  state.playing = !state.playing; $("play").textContent = state.playing ? "❚❚ Pause" : "▶ Play";
  if (state.playing && state.ckpt === state.data.checkpoints.length - 1) setCkpt(0);
};
function setCkpt(i) { state.ckpt = i; $("slider").value = i; updateReadout(); }
setInterval(() => {
  if (!state.playing) return;
  if (state.ckpt >= state.data.checkpoints.length - 1) { state.playing = false; $("play").textContent = "▶ Play"; return; }
  setCkpt(state.ckpt + 1);
}, 900);

// Deep links: #1BTL&step=20000 selects a protein and the checkpoint nearest to a step.
function applyHash() {
  const parts = location.hash.slice(1).split("&");
  const wanted = state.data.proteins.find((p) => p.name === parts[0]) || state.data.proteins[0];
  const stepPart = parts.find((p) => p.startsWith("step="));
  if (stepPart) {
    const target = +stepPart.slice(5), steps = state.data.checkpoints.map((c) => c.step);
    setCkpt(steps.reduce((best, s, i) => (Math.abs(s - target) < Math.abs(steps[best] - target) ? i : best), 0));
  }
  if (parts.includes("still")) state.idle = false;
  selectProtein(wanted.name);
}

fetch("data.json").then((r) => r.json()).then((data) => {
  state.data = data;
  $("slider").max = data.checkpoints.length - 1;
  $("slider").value = state.ckpt = data.checkpoints.length - 1;
  data.proteins.forEach((p) => {
    const b = document.createElement("button");
    b.className = "chip"; b.textContent = `${p.name} · ${p.sequence.length} aa`; b.dataset.name = p.name;
    b.onclick = () => selectProtein(p.name);
    $("proteins").appendChild(b);
  });
  applyHash();
  requestAnimationFrame(frame);
}).catch(() => { $("readout").textContent = "Could not load data.json"; });
