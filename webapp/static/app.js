"use strict";
const $ = id => document.getElementById(id);
const BANDS = ["low", "medium", "high"], RANGE = ["10–49 stars", "50–499 stars", "500 stars or more"];
const LABEL = {open_issues: "Open issues and PRs", topics_count: "Topics", days_since_push: "Time since last push", repo_age_days: "Repository age",
  size_kb: "Size", description_len: "Description characters", language: "Language", license: "License", owner_type: "Owner type",
  has_wiki: "Wiki", has_pages: "Pages", has_discussions: "Discussions", archived: "Archived"};
const NUMERIC = ["open_issues", "topics_count", "days_since_push", "repo_age_days", "size_kb", "description_len"];
const FLAGS = ["has_wiki", "has_pages", "has_discussions", "archived"], CHOICES = ["language", "license", "owner_type"];
const MODEL = {"Dummy (most_frequent)": "Always “low”", "Dummy (stratified)": "Random guess by share", LogisticRegression: "Logistic regression",
  RandomForest: "Random forest (used here)", HistGradientBoosting: "Gradient boosting"};
const NICE = {Unknown: "None detected", NoLicense: "No license", NOASSERTION: "Other license text"};
const cap = s => s[0].toUpperCase() + s.slice(1), num = v => Math.round(v).toLocaleString("en-US"), css = b => `var(--${b})`;
const pct = v => v.toFixed(1) + "%", plural = (n, one, many) => `${num(n)} ${Math.round(n) === 1 ? one : many}`;
const best = p => p.indexOf(Math.max(...p)), sum = a => a.reduce((s, v) => s + v, 0);
const NS = "http://www.w3.org/2000/svg";

/* ---------- readable values: display only, the model always gets the raw numbers ---------- */
function duration(days) {
  if (days < 1) return "less than a day";
  if (days < 60) return plural(days, "day", "days");
  if (days < 365) return plural(days / 30.44, "month", "months");
  return (days / 365.25).toFixed(1) + " years";
}
function size(kb) {
  const [v, unit] = kb >= 1e6 ? [kb / 1e6, "GB"] : kb >= 1e3 ? [kb / 1e3, "MB"] : [kb, "KB"];
  return `${v < 10 && unit !== "KB" ? String(+v.toFixed(1)) : num(v)} ${unit}`;
}
const show = (c, v) => c === "size_kb" ? size(v) : c === "days_since_push" || c === "repo_age_days" ? duration(v) : num(v);

// element helper: text always goes through textContent, never markup
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k === "style" ? e.style.cssText = v : e[k] = v;
  e.append(...kids);
  return e;
}
function shape(svg, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  svg.append(e);
  return e;
}
function tipAt(x, y, text) {
  const t = $("tip");
  t.hidden = false; t.textContent = text;
  t.style.left = Math.max(8, Math.min(x + 14, innerWidth - t.offsetWidth - 8)) + "px";
  t.style.top = Math.max(8, y - t.offsetHeight - 12) + "px";
}
function tip(e, text) {
  e.addEventListener("pointermove", ev => tipAt(ev.clientX, ev.clientY, text));
  e.addEventListener("pointerleave", () => $("tip").hidden = true);
  return e;
}
const bandLegend = (box, key, extra = () => "") => box.replaceChildren(...BANDS.map((b, i) =>
  el("span", {}, el("i", {className: key || "", style: `background:${css(b)}`}), `${cap(b)}, ${RANGE[i]}${extra(i)}`)));

let D, status = {}, tab = "predict", last = null, request = 0, timer, cursor = null;
let origin = null;     // the loaded repository: {source, features, stars, band, ...}
let current = null;    // raw feature values sent to the model

/* ---------- problems: what happened and how to fix it ---------- */
const PROBLEM = {
  down: ["The local server is not running", "This page needs it to load data and make predictions.",
    ["Double-click start_website.bat in the project folder, or run this in a terminal there: `python webapp/server.py", "Then press Try again. If this page was opened as a file, open http://127.0.0.1:8000 instead."]],
  missing: ["Prediction is off", "The fitted models are not in this copy of the project (the models folder is not on GitHub). The Analysis tab works without them.",
    ["Run notebooks/05_classification.ipynb. It needs data/processed/repos_clean.csv and split.csv.", "Stop the server and start it again: `python webapp/server.py"]],
  broken: ["Prediction is off", "The model files exist but could not be opened. They may be damaged or made with another scikit-learn version.",
    ["Start the server with the Python that ran the notebooks (double-click start_website.bat).", "If that does not help, run notebooks/05_classification.ipynb again and restart the server."]]};
let problem = null;
function setProblem(p) {
  problem = p;
  if (p) {
    const [title, text, steps] = PROBLEM[p];
    $("notice_title").textContent = title;
    $("notice_text").textContent = text;
    $("notice_steps").replaceChildren(...steps.map(s => { const [t, code] = s.split("`"); return el("li", {}, t, ...(code ? [el("code", {}, code)] : [])); }));
  }
  $("load").disabled = $("random").disabled = p === "missing" || p === "broken";
  $("notice").hidden = !p || (tab === "analysis" && Boolean(D));
}
async function api(url, options) {
  let r;
  try { r = await fetch(url, options); } catch { setProblem("down"); throw new Error(""); }
  const body = await r.json();
  if (!r.ok) throw new Error(body.error || "Something went wrong. Try again.");
  return body;
}

/* ---------- tabs ---------- */
function openTab(name, target) {
  tab = name;
  for (const t of ["predict", "analysis"]) {
    $(t).hidden = t !== name;
    $("tab_" + t).setAttribute("aria-selected", String(t === name));
    $("tab_" + t).tabIndex = t === name ? 0 : -1;
  }
  setProblem(problem);
  if (D && name === "analysis") { drawDays(); drawCards(); }     // charts need a visible width
  if (D && name === "predict") drawCurve();
  if (target) $(target).scrollIntoView(); else scrollTo(0, 0);
}
function route() {
  const id = location.hash.slice(1), inside = ["data", "groups", "model", "themes", "limits"].includes(id);
  openTab(inside || id === "analysis" ? "analysis" : "predict", inside ? id : null);
}
function tabEvents() {
  const tabs = [$("tab_predict"), $("tab_analysis")], go = i => { history.pushState(null, "", ["#predict", "#analysis"][i]); route(); };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => go(i));
    t.addEventListener("keydown", e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { go(1 - i); tabs[1 - i].focus(); } });
  });
  addEventListener("hashchange", route);
  addEventListener("popstate", route);
}

/* ---------- form ---------- */
function helpers() {
  for (const c of ["days_since_push", "repo_age_days", "size_kb"]) {
    const v = current[c];
    $(c).nextElementSibling.textContent = Number.isFinite(v) && v >= 0 ? show(c, v) + (c === "days_since_push" ? " ago" : "") : "";
  }
}
function fillForm() {
  for (const c of NUMERIC) { $(c).value = Math.round(current[c] * 10) / 10; $(c).setAttribute("aria-invalid", "false"); }
  for (const c of CHOICES) {
    if (![...$(c).options].some(o => o.value === current[c])) $(c).append(new Option(current[c], current[c]));   // level not in our data
    $(c).value = current[c];
  }
  for (const c of FLAGS) $(c).checked = current[c];
  helpers();
}
function edited(e) {      // only the edited field changes; the others keep their exact raw values
  const c = e.target.id;
  if (NUMERIC.includes(c)) {
    current[c] = e.target.value === "" ? NaN : Number(e.target.value);
    e.target.setAttribute("aria-invalid", String(!(current[c] >= 0)));
  } else current[c] = FLAGS.includes(c) ? e.target.checked : e.target.value;
  helpers();
  clearTimeout(timer);
  timer = setTimeout(update, 250);
}
const changed = () => Object.keys(origin.features).some(c => origin.features[c] !== current[c]);

async function update() {
  const id = ++request, f = {...current};
  $("card").classList.add("busy");
  if (!NUMERIC.every(c => f[c] >= 0)) { $("msg").textContent = "Fill the marked fields with zero or a positive number."; return; }
  $("msg").textContent = "";
  try {
    const body = await api("api/predict", {method: "POST", body: JSON.stringify({features: f, sweep: $("sweep").value})});
    if (id !== request) return;                     // a newer edit is on its way
    last = {f, ...body};
    setProblem(null);
    $("loaded").hidden = false;
    showResult();
    $("card").classList.remove("busy");
  } catch (e) { if (id === request) $("msg").textContent = e.message; }
}

function explain(f, k) {
  const m = c => D.medians_by_band[c], other = k === 0 ? 2 : 0;
  const median = i => `${num(m("open_issues")[i])}, ${num(m("topics_count")[i])} and ${duration(m("days_since_push")[i])} ago`;
  return `This repository has ${plural(f.open_issues, "open issue or PR", "open issues and PRs")}, ${plural(f.topics_count, "topic", "topics")} and a last push ${duration(f.days_since_push)} ago. ` +
    `The medians for these are ${median(k)} in the ${BANDS[k]} band, and ${median(other)} in the ${BANDS[other]} band.`;
}
function showResult() {
  const p = last.all, k = best(p), k2 = best(last.without_rc), edits = changed();
  $("source").textContent = edits ? `Edited values, starting from ${origin.source}` : origin.title || origin.source;
  $("reset").hidden = !edits;
  $("band").textContent = cap(BANDS[k]);
  $("band").style.setProperty("--band", css(BANDS[k]));
  $("range").textContent = RANGE[k];
  $("scores").replaceChildren(...BANDS.map((b, i) => el("div", {className: "score" + (i === k ? " top" : "")}, el("span", {}, cap(b)),
    el("div", {}, el("i", {style: `width:${p[i] * 100}%;background:${css(b)}`})), el("span", {}, p[i].toFixed(2)))));
  const t = BANDS.indexOf(origin.band);
  $("actual").textContent = edits ? "" : `Actual: ${plural(origin.stars, "star", "stars")}` +
    (t < 0 ? ", below all three bands." : ` (${origin.band}). ` + ["The model is right.", "The model is one band off.", "The model is two bands off."][Math.abs(t - k)]);
  $("explain").textContent = explain(last.f, k);
  const w = [];
  if (origin.outside && origin.outside.length) w.push(`Outside the studied population: ${origin.outside.join(", and ")}. Treat this estimate with care.`);
  if (origin.split === "train") w.push("This repository was in the training data, so a correct answer here proves nothing.");
  $("warn").textContent = w.join(" ");
  $("second").textContent = `A second model that ignores open issues and last push, which may be results of popularity, ${k2 === k ? "also answers" : "answers"} ${BANDS[k2]} (model score ${last.without_rc[k2].toFixed(2)}).`;
  drawCurve();
}

/* ---------- response curve ---------- */
function drawCurve(at) {
  const s = $("curve"), W = s.clientWidth;
  s.replaceChildren();
  if (!last || !last.sweep || !W) return;
  const {feature, x, y} = last.sweep, H = 230, L = 34, R = 8, T = 18, B = 42, end = x[x.length - 1];
  const log = D.cluster.log_cols.includes(feature), g = v => log ? Math.log1p(v) : v;
  const X = v => L + (g(v) - g(x[0])) / (g(end) - g(x[0]) || 1) * (W - L - R), Y = v => T + (1 - v) * (H - T - B);
  for (const v of [0, .5, 1]) {
    shape(s, "line", {x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: v ? "#e7e7e7" : "#c2c2c2"});
    shape(s, "text", {x: L - 8, y: Y(v) + 4, "text-anchor": "end"}, v);
  }
  const ticks = !log ? [...Array(40).keys()].map(v => v * 365.25) : feature === "topics_count" ? [0, 1, 3, 5, 10, 20]
    : feature === "size_kb" ? [0, 10, 100, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8] : [0, 1, 3, 10, 30, 100, 300, 1000, 3000, 10000];
  let edge = -99;
  for (const v of ticks) if (v >= x[0] && v <= end && X(v) - edge > 56) {
    shape(s, "text", {x: X(v), y: H - B + 18, "text-anchor": "middle"}, log ? show(feature, v) : v / 365.25);
    edge = X(v);
  }
  shape(s, "text", {x: W - R, y: H - 4, "text-anchor": "end"}, LABEL[feature] + (log ? " (log scale)" : " (years)"));
  const now = X(last.f[feature]);
  shape(s, "line", {x1: now, x2: now, y1: T, y2: H - B, stroke: "#595959", "stroke-width": 1.5, "stroke-dasharray": "6 4"});
  shape(s, "text", {x: now, y: 11, "text-anchor": now > W - 90 ? "end" : now < 90 ? "start" : "middle"}, "now: " + show(feature, last.f[feature]));
  BANDS.forEach((b, i) => shape(s, "polyline", {points: x.map((v, j) => `${X(v)},${Y(y[j][i])}`).join(" "), fill: "none", style: `stroke:${css(b)}`, "stroke-width": 2, "stroke-linejoin": "round"}));
  if (at !== undefined) {
    shape(s, "line", {x1: X(x[at]), x2: X(x[at]), y1: T, y2: H - B, stroke: "#191919"});
    BANDS.forEach((b, i) => shape(s, "circle", {cx: X(x[at]), cy: Y(y[at][i]), r: 5, style: `fill:${css(b)}`, stroke: "#fff", "stroke-width": 2}));
    const box = s.getBoundingClientRect();
    tipAt(box.left + X(x[at]), box.top + T, `${LABEL[feature]}: ${show(feature, x[at])}\n` + BANDS.map((b, i) => `${y[at][i].toFixed(2)} ${b}`).join("\n"));
  }
  const a = BANDS[best(y[0])], z = BANDS[best(y[y.length - 1])];
  $("f_curve").textContent = `The top band ${a === z ? `is ${a} at both ends of the range` : `goes from ${a} to ${z}`}, from ${show(feature, x[0])} to ${show(feature, end)}.`;
  s.nearest = px => x.reduce((near, v, j) => Math.abs(X(v) - px) < Math.abs(X(x[near]) - px) ? j : near, 0);
}
function curveEvents() {
  const s = $("curve"), leave = () => { cursor = null; $("tip").hidden = true; drawCurve(); };
  s.addEventListener("pointermove", e => { if (s.nearest) drawCurve(cursor = s.nearest(e.clientX - s.getBoundingClientRect().left)); });
  s.addEventListener("pointerleave", leave);
  s.addEventListener("blur", leave);
  s.addEventListener("keydown", e => {
    const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (!step || !last) return;
    e.preventDefault();
    const n = last.sweep.x.length;
    drawCurve(cursor = Math.max(0, Math.min(n - 1, cursor === null ? last.sweep.x.indexOf(last.f[last.sweep.feature]) : cursor + step)));
  });
}

/* ---------- groups ---------- */
function place(f) {      // same scaling, centroids and PCA axes as notebook 04
  const c = D.cluster, z = c.numeric.map((n, i) => ((c.log_cols.includes(n) ? Math.log1p(f[n]) : f[n]) - c.mean[i]) / c.scale[i]);
  const dist = c.centroids.map(m => m.reduce((s, v, i) => s + (v - z[i]) ** 2, 0));
  return {group: dist.indexOf(Math.min(...dist)), xy: c.pca.map(a => a.reduce((s, v, i) => s + v * (z[i] - c.pca_mean[i]), 0))};
}
function buildCards() {
  $("cards").replaceChildren(...D.cluster.groups.map(g => {
    const mix = el("div", {className: "tall"}, ...g.bands.map((v, i) => tip(el("div", {style: `width:${v}%;background:${css(BANDS[i])}`}), `${pct(v)} ${BANDS[i]}`)));
    mix.setAttribute("role", "img");
    mix.setAttribute("aria-label", g.bands.map((v, i) => `${pct(v)} ${BANDS[i]}`).join(", "));
    const facts = [...["open_issues", "topics_count", "days_since_push", "size_kb"].map(c => [LABEL[c], show(c, g.medians[c])]), ["No license", pct(g.no_license)], ["High band", pct(g.bands[2])]];
    return el("article", {}, el("canvas"), el("h4", {}, g.name), el("p", {}, `${num(g.n)} repositories, ${pct(g.pct)}`), mix,
      el("dl", {}, ...facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])));
  }));
}
function drawCards() {
  const me = current && NUMERIC.every(c => current[c] >= 0) && place(current), pts = D.cluster.points;
  $("you_key").hidden = !me;
  const span = i => { const v = pts.map(p => p[i]).sort((a, b) => a - b); return [v[2], v[v.length - 3]]; };
  const [ax, bx] = span(0), [ay, by] = span(1), clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  [...$("cards").children].forEach((card, k) => {
    const mine = me && me.group === k, c = card.firstChild, W = c.clientWidth, H = c.clientHeight, r = devicePixelRatio || 1, q = c.getContext("2d");
    card.className = mine ? "mine" : "";
    c.width = W * r; c.height = H * r; q.scale(r, r);
    const X = v => clamp(12 + (v - ax) / (bx - ax) * (W - 24), 12, W - 12), Y = v => clamp(H - 12 - (v - ay) / (by - ay) * (H - 24), 12, H - 12);
    for (const front of [false, true]) {
      q.fillStyle = front ? "#191919" : "#c9c9c5";
      for (const p of pts) if ((p[2] === k) === front) { q.beginPath(); q.arc(X(p[0]), Y(p[1]), 1.7, 0, 7); q.fill(); }
    }
    if (mine) {
      q.beginPath();
      for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, R = i % 2 ? 6 : 13; q.lineTo(X(me.xy[0]) + R * Math.cos(a), Y(me.xy[1]) + R * Math.sin(a)); }
      q.closePath(); q.fillStyle = "#ffd43b"; q.strokeStyle = "#191919"; q.lineWidth = 2; q.fill(); q.stroke();
    }
  });
}

/* ---------- analysis: every number comes from data.json ---------- */
function drawDays() {
  const s = $("days"), W = s.clientWidth, rowH = 46, L = 48, w = W < 600 ? 4 : 7;
  s.replaceChildren();
  s.style.height = rowH * 6 + 26 + "px";
  const most = Math.max(...D.days.map(d => d[1])), X = f => L + f * (W - L - 8);
  for (let y = 2019; y <= 2024; y++) {
    const base = (y - 2018) * rowH;
    shape(s, "line", {x1: L, x2: W, y1: base, y2: base, stroke: "#c2c2c2"});
    shape(s, "text", {x: 0, y: base, style: "font-weight:600;fill:#191919"}, y);
  }
  ["Jan", "Apr", "Jul", "Oct"].forEach((m, i) => shape(s, "text", {x: X(i * .2486), y: rowH * 6 + 20}, m));
  for (const [day, n, part] of D.days) {
    const [y, m, d] = day.split("-").map(Number), f = (Date.UTC(y, m - 1, d) - Date.UTC(y, 0, 1)) / 864e5 / 366, h = n / most * (rowH - 10), base = (y - 2018) * rowH;
    shape(s, "rect", {x: X(f), y: base - h, width: w, height: h, fill: part === "test" ? "#fff" : "#191919", stroke: "#191919", "stroke-width": 1.5});
    tip(shape(s, "rect", {x: X(f) - 8, y: base - rowH + 4, width: 24, height: rowH - 4, fill: "transparent"}), `${num(n)} repositories\n${day}, ${part === "test" ? "test" : "training"} day`);
  }
}
function dotRow(label, sub, [a, mid, b], [lo, hi], text, hint, line, color) {
  const q = v => (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * 100, track = el("div", {className: "track"});
  if (color) track.style.setProperty("--c", color);
  if (line !== undefined) track.append(el("u", {style: `left:${q(line)}%`}));
  track.append(el("i", {style: `left:${q(a)}%;width:${q(b) - q(a)}%`}), el("em", {style: `left:${q(mid)}%`}));
  return tip(el("div", {className: "dr"}, el("span", {}, label, ...(sub ? [el("small", {}, sub)] : [])), track, el("b", {}, text)), hint);
}
function drawAnalysis() {
  const text = (id, t) => $(id).textContent = t, signed = (v, d) => (v < 0 ? "−" : "") + Math.abs(v).toFixed(d);
  const testDays = D.days.filter(d => d[2] === "test").length, perDay = D.days.map(d => d[1]);
  const date = new Date(D.reference_date.replace(" ", "T")).toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric", timeZone: "UTC"});

  // data
  text("data_intro", `${num(D.n)} public, non-fork repositories with at least 10 stars, collected from the GitHub Search API on ${date}. They are all the matching repositories created on ${D.days.length} random days.`);
  text("f_days", `The ${D.days.length} days are spread over six years, with ${num(Math.min(...perDay))} to ${num(Math.max(...perDay))} repositories each, and ${testDays} whole days are kept for testing.`);
  const share = D.band_counts.map(n => n / D.n * 100);
  text("f_share", `Popular repositories are rare: ${pct(share[0])} are in the low band and only ${pct(share[2])} in the high band.`);
  $("share").replaceChildren(...share.map((p, i) => tip(el("div", {style: `width:${p}%;background:${css(BANDS[i])}`}), `${num(D.band_counts[i])} repositories\n${pct(p)} ${BANDS[i]}`)));
  bandLegend($("share_legend"), "", i => `: ${pct(share[i])}`);
  const md = D.medians_by_band;
  text("f_medians", `High repositories are more active: a median of ${num(md.open_issues[2])} open issues and PRs and a last push ${duration(md.days_since_push[2])} ago, against ${num(md.open_issues[0])} and ${duration(md.days_since_push[0])} ago for low ones.`);
  $("medians").replaceChildren(...NUMERIC.map(c => el("div", {}, el("h4", {}, LABEL[c]), ...md[c].map((v, i) => el("div", {className: "bar"}, cap(BANDS[i]),
    el("div", {}, el("i", {style: `width:${v / Math.max(...md[c]) * 68}%;background:${css(BANDS[i])}`}), show(c, v)))))));

  // groups
  const C = D.cluster, top = C.groups.reduce((a, b) => b.bands[2] > a.bands[2] ? b : a);
  text("groups_intro", `K-means on ${C.numeric.length} numeric features, with stars left out. The mean silhouette is only ${C.silhouette.toFixed(3)}, so the ${C.groups.length} groups describe a continuum and are not natural types.`);
  text("f_groups", `The groups touch without gaps, and “${top.name}” has the largest share of high repositories (${pct(top.bands[2])}).`);
  bandLegend($("groups_legend"));
  text("pca_note", `Each map shows the same ${num(C.points.length)} randomly chosen repositories on two principal components, which keep ${pct(sum(C.explained))} of the variance. The coloured bar splits a group into bands. Group figures are medians.`);

  // model
  const cv = [...D.cv].sort((a, b) => b.mean - a.mean), low = D.cv.find(m => m.model === "Dummy (most_frequent)"), T = D.test;
  const recall = T.recall_high[0] * 100, rows = D.confusion.map(r => r.map(n => n / sum(r) * 100)), hits = D.confusion[2][2], high = sum(D.confusion[2]), said = sum(D.confusion.map(r => r[2]));
  $("figures").replaceChildren(...[[T.f1_macro[0].toFixed(3), `macro F1 on the ${testDays} test days`], [pct(recall), "of high repositories found in the test set (recall)"],
    [T.f1_macro[1].toFixed(3), "macro F1 without open issues and last push, which may be results of popularity"]].map(([a, b]) => el("p", {}, el("b", {}, a), b)));
  text("f_cv", `The random forest scores highest (${cv[0].mean.toFixed(3)}), well above always answering “low” (${low.mean.toFixed(3)}).`);
  $("cv").replaceChildren(...cv.map(m => dotRow(MODEL[m.model], "", [m.min, m.mean, m.max], [.25, .55], m.mean.toFixed(3),
    `${m.min.toFixed(3)} to ${m.max.toFixed(3)} across folds\nRecall: ` + BANDS.map((b, i) => `${b} ${m.recall[i].toFixed(2)}`).join(", "))));
  text("cv_note", `Mean macro F1 over ${D.n_folds} cross-validation folds grouped by day, on a scale from 0.25 to 0.55. The line spans the worst and best fold.`);
  text("f_confusion", `The model misses most high repositories: it finds ${pct(rows[2][2])} of them and calls ${pct(rows[2][1])} medium.`);
  const grey = ["#f0f0ee", "#d9d9d6", "#bdbdb9", "#6e6e6b", "#3a3a38"];     // neutral, so blue always means "low"
  $("confusion").replaceChildren(el("thead", {}, el("tr", {}, el("td", {style: "height:auto"}), ...BANDS.map(b => el("th", {scope: "col"}, "Predicted " + b)))),
    el("tbody", {}, ...rows.map((r, i) => el("tr", {}, el("th", {scope: "row"}, "True " + BANDS[i]), ...r.map((p, j) => {
      const k = Math.min(4, Math.floor(p / 100 * 6));
      return el("td", {style: `background:${grey[k]};color:${k > 2 ? "#fff" : "#191919"}`}, pct(p), el("small", {}, num(D.confusion[i][j])));
    })))));
  const [first, next] = D.importance;
  text("f_importance", `${LABEL[first[0]]} matter most by far: shuffling them costs ${first[1].toFixed(3)} macro F1, against ${next[1].toFixed(3)} for the next feature.`);
  $("importance").replaceChildren(...D.importance.map(([f, v, sd]) => dotRow(LABEL[f], "", [v - sd, v, v + sd], [-.02, .14], signed(v, 3), `${signed(v, 4)} ± ${sd.toFixed(4)}`, 0)));

  // themes
  const topics = [...D.topics].sort((a, b) => b.high - a.high), avg = sum(topics.map(t => t.n * t.high)) / sum(topics.map(t => t.n));
  text("themes_intro", `${topics.length} themes found in descriptions and topics. Their link with the star band is negligible (Cramér's V = ${D.theme_test.cramers_v.toFixed(3)}, p = ${D.theme_test.p.toFixed(3)}).`);
  text("f_topics", `What a repository is about says little about its band: the high share only ranges from ${pct(topics[topics.length - 1].high)} to ${pct(topics[0].high)}.`);
  $("topics").replaceChildren(...topics.map(t => dotRow(t.name, t.terms, [t.high, t.high, t.high], [0, 8], pct(t.high), `${num(t.n)} repositories\n${t.terms}`, avg, css("high"))));
  text("topics_note", `Scale from 0 to 8%. The dashed line is the average of all themes, ${pct(avg)}.`);

  // limits
  text("limit_recall", `It misses most high repositories (recall ${pct(recall)})`);
  text("limit_recall_text", `It found ${hits} of the ${high} high repositories in the test set. When it answers “high”, it is right ${pct(hits / said * 100)} of the time.`);
  text("limit_few", `The test set has only ${high} high repositories, so the scores for that band are uncertain.`);
}

/* ---------- loading repositories ---------- */
let lastExample = -1;
function openRepo(repo) {
  origin = repo;
  current = {...repo.features};
  fillForm();
  return update();
}
function random() {
  let i;
  do i = Math.floor(Math.random() * D.examples.length); while (i === lastExample);
  lastExample = i;
  const {star_band, stars, ...features} = D.examples[i], lang = features.language === "Unknown" ? "" : features.language + " ";
  $("repo").value = "";
  openRepo({source: `a random ${lang}repository`, title: `Random ${lang}repository from the test days (name withheld)`, band: star_band, stars, features});
}
async function lookup(e) {
  e.preventDefault();
  const name = $("repo").value.trim().replace(/^(https?:\/\/)?(www\.)?github\.com\//i, "").replace(/(\.git)?\/?$/, "");
  $("load").disabled = true;
  $("msg").textContent = "Asking GitHub…";
  try {
    const body = await api("api/repo?name=" + encodeURIComponent(name));
    setProblem(null);
    await openRepo({...body, source: body.name});
  } catch (err) {
    $("msg").textContent = err.message;
    if (last) $("loaded").hidden = true;            // do not leave another repository's result on screen
  } finally { $("load").disabled = problem === "missing" || problem === "broken"; }
}

let wired = false;
async function start() {
  try {
    [D, status] = await Promise.all([api("data.json"), api("api/status")]);
  } catch { return setProblem("down"); }
  if (!wired) {
    wired = true;
    for (const c of ["language", "license"]) $(c).append(...D.levels[c].map(v => new Option(NICE[v] || v, v)));
    $("sweep").append(...NUMERIC.map(c => new Option(LABEL[c], c)));
    bandLegend($("curve_legend"), "key");
    buildCards(); drawAnalysis(); curveEvents();
    $("random").addEventListener("click", random);
    $("lookup").addEventListener("submit", lookup);
    $("features").addEventListener("input", edited);
    $("features").addEventListener("submit", e => e.preventDefault());
    $("sweep").addEventListener("change", update);
    $("reset").addEventListener("click", () => { current = {...origin.features}; fillForm(); update(); });
    $("advanced").addEventListener("toggle", () => drawCurve());
    let w = innerWidth;
    addEventListener("resize", () => { if (innerWidth !== w) { w = innerWidth; tab === "analysis" ? (drawDays(), drawCards()) : drawCurve(); } });
  }
  setProblem(status.model ? null : status.problem || "missing");
  if (status.model && current) update();
  if (tab === "analysis") route();
}
$("retry").addEventListener("click", start);
$("lookup").addEventListener("submit", e => { if (!D) e.preventDefault(); });
tabEvents();
route();
start();
