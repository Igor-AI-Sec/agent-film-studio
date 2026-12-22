// variety_gate.mjs - blocks a chapter's shot plan before anything is built or rendered.
//
// Why it exists: chapter plans kept drifting into long runs of one technique. One audit found about 60 %
// of a chapter was flat 2D with near-static figures, real archive material dropped out for minutes, and
// several consecutive shots relied on precise hand actions - the kind that cost the most correction
// rounds. The supervisor kept writing the same notes, so the notes became a script.
//
// Shot fields: id, start, end (seconds), kind, technique, hands (true/false); optional real, file, candidate.
// Kinds: PHOTO, VIDEO, MIX (animation over real material), 3D, MAP, DOC (document/prop), SHADOW, ANIM (drawing).
// Real material = PHOTO, VIDEO, MIX, or MAP/DOC with "real": true.
//
// Rules (thresholds in variety.config.json; any rule id listed in "info_only" is reported but never blocks):
//   R0  schema: every shot has the required fields and a known kind                         (block)
//   R0t timeline: no gaps or overlaps above timeline_tolerance_s, no id used twice            (block)
//   R1  real material share >= real_min_share                                               (block)
//   R2  real material in each third of the chapter                                          (info)
//   R3  longest run without real material <= max_run_without_real_s                         (block)
//   R4a at least min_kinds different kinds                                                  (block)
//   R4b no kind above max_kind_share of the time                                            (block)
//   R5  the same technique twice in a row (main name: up to the first space or bracket)     (warning)
//   R6  every real shot has a "file" or a "candidate" (link, author, licence)               (block)
//   R7  at least min_graphic different graphic techniques                                   (block)
//   R8a shots with precise hand work <= hands_max_share of the time                         (block)
//   R8b never two hand-work shots in a row                                                  (block)
//
// Exceptions: a blocking rule is waived only by an entry in --exceptions with gate "variety", the rule id,
// "plan" = the plan file name (or "*"), a reason and an "approved_in" entry number; entries that are
// expired or have a date in another format than YYYY-MM-DD are ignored.
//
// node variety_gate.mjs PLAN.json [--config variety.config.json] [--exceptions EXC.json] [--json RESULT.json]
// Exit codes: 0 plan passes, 1 plan blocked, 2 usage error. Node.js only, no packages.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const KINDS = { PHOTO: "photo", VIDEO: "footage", MIX: "animation over real material", "3D": "3D scene", MAP: "map", DOC: "document or prop", SHADOW: "shadow reenactment", ANIM: "drawing" };
const REAL = new Set(["PHOTO", "VIDEO", "MIX"]);

function usage(msg) { console.log(`USAGE ERROR: ${msg}\nnode variety_gate.mjs PLAN.json [--config C.json] [--exceptions E.json] [--json OUT.json]`); process.exit(2); }
function readJson(p, what) {
  if (!p || !fs.existsSync(p)) usage(`missing ${what}: ${p ?? "(none)"}`);
  try { return JSON.parse(fs.readFileSync(p, "utf8").replace(/^﻿/, "")); } catch (e) { usage(`${what} is not valid JSON: ${e.message}`); }
}

const argv = process.argv.slice(2), opt = {}, pos = [];
for (let i = 0; i < argv.length; i++) {
  if (["--config", "--exceptions", "--json"].includes(argv[i])) { if (i + 1 >= argv.length) usage(`${argv[i]} needs a value`); opt[argv[i].slice(2)] = argv[++i]; }
  else if (argv[i].startsWith("--")) usage(`unknown option ${argv[i]}`);
  else pos.push(argv[i]);
}
if (pos.length !== 1) usage("exactly one plan file");
const planFile = pos[0], planName = path.basename(planFile);
const C = readJson(opt.config ?? path.join(HERE, "variety.config.json"), "config");
const raw = readJson(planFile, "plan");
const shots0 = Array.isArray(raw) ? raw : raw.shots;
if (!Array.isArray(shots0) || !shots0.length) usage("the plan has no shots");

// ---------------------------------------------------------------- exceptions
const isDate = (s) => { const d = new Date(`${s}T00:00:00Z`); return /^\d{4}-\d\d-\d\d$/.test(s) && !isNaN(d) && d.toISOString().slice(0, 10) === s; };
const today = new Date().toISOString().slice(0, 10), waivers = [], ignored = [];
if (opt.exceptions) for (const e of readJson(opt.exceptions, "exceptions").exceptions ?? []) {
  if (e.gate !== "variety") continue;
  if (typeof e.approved_in === "boolean" || !/\d/.test(String(e.approved_in ?? ""))) ignored.push(`${e.rule}: no approved_in entry number`);
  else if (typeof e.reason !== "string" || !e.reason.trim()) ignored.push(`${e.rule}: no reason`);
  else if (e.expires != null && !isDate(String(e.expires))) ignored.push(`${e.rule}: expires is not a YYYY-MM-DD date: ${e.expires}`);
  else if (e.expires != null && String(e.expires) < today) ignored.push(`${e.rule}: expired ${e.expires}`);
  else if (e.plan === "*" || e.plan === planName) waivers.push(e);
}

// ---------------------------------------------------------------- rules
const T = [], info = new Set(C.info_only ?? []);
const check = (ok, id, name, text, weight = "BLOCK") => T.push({ ok, id, name, text, weight: weight === "BLOCK" && info.has(id) ? "INFO" : weight });
const bad = shots0.filter((x) => typeof x.id !== "string" && typeof x.id !== "number" || typeof x.start !== "number" || typeof x.end !== "number" || !(x.end > x.start)
  || !KINDS[x.kind] || !String(x.technique ?? "").trim() || typeof x.hands !== "boolean");
check(!bad.length, "R0", "schema", bad.length ? "invalid shots (need id, start < end, known kind, technique, hands true/false): " + bad.map((x) => x.id ?? "?").join(", ") : "every shot has id, start, end, kind, technique, hands");
const L = shots0.filter((x) => !bad.includes(x)).map((x) => ({ ...x, d: x.end - x.start })).sort((p, q) => p.start - q.start);
if (!L.length) usage("no valid shots to check");
const holes = [], tolerance = C.timeline_tolerance_s ?? 0.05;
L.forEach((x, i) => { if (i && Math.abs(x.start - L[i - 1].end) > tolerance + 1e-6) holes.push(`${L[i - 1].id}-${x.id} ${x.start > L[i - 1].end ? "gap" : "overlap"} ${Math.abs(x.start - L[i - 1].end).toFixed(2)} s`); });
const sameId = L.filter((x, i) => L.findIndex((y) => String(y.id) === String(x.id)) !== i).map((x) => x.id);
check(!holes.length && !sameId.length, "R0t", "timeline", [...holes, ...sameId.map((id) => `id ${id} used twice`)].join("; ") || "no gaps, overlaps or repeated ids");
const t0 = L[0].start, t1 = L[L.length - 1].end, D = t1 - t0;
const pct = (v) => `${(v * 100).toFixed(1)}%`, real = (x) => REAL.has(x.kind) || ((x.kind === "MAP" || x.kind === "DOC") && x.real === true);
const main = (x) => String(x.technique).trim().split(/[\s(]/)[0].toLowerCase();

const R = L.filter(real), sR = R.reduce((s, x) => s + x.d, 0), uR = sR / D;
const [tgLo] = C.real_target ?? [0.10, 0.15];
check(uR >= C.real_min_share, "R1", "real material share", `${pct(uR)} of time (${sR.toFixed(1)} s, ${R.length} shot${R.length === 1 ? "" : "s"}); minimum ${pct(C.real_min_share)}${uR >= C.real_min_share && uR < tgLo ? ", below target" : ""}`);

const thirds = [0, 1, 2].map((i) => { const a = t0 + (i * D) / 3, b = t0 + ((i + 1) * D) / 3; return R.reduce((s, x) => s + Math.max(0, Math.min(b, x.end) - Math.max(a, x.start)), 0); });
check(thirds.every((s) => s > 0.5), "R2", "real material by third", `start ${thirds[0].toFixed(1)} s, middle ${thirds[1].toFixed(1)} s, end ${thirds[2].toFixed(1)} s`, "INFO");

let longest = { s: 0, a: t0, b: t0 }, cur = null;
for (const x of L) { if (real(x)) { cur = null; continue; } cur = cur ? { a: cur.a, b: x.end, s: x.end - cur.a } : { a: x.start, b: x.end, s: x.d }; if (cur.s > longest.s) longest = cur; }
check(longest.s <= C.max_run_without_real_s, "R3", "longest run without real material", `${longest.s.toFixed(1)} s (${longest.a.toFixed(1)}-${longest.b.toFixed(1)} s); maximum ${C.max_run_without_real_s} s`);

const U = {}; for (const x of L) U[x.kind] = (U[x.kind] || 0) + x.d;
const byShare = Object.entries(U).sort((p, q) => q[1] - p[1]);
check(byShare.length >= C.min_kinds, "R4a", "kinds", `${byShare.length}: ${byShare.map(([k, s]) => `${k} ${((s / D) * 100).toFixed(0)}%`).join(", ")}; minimum ${C.min_kinds}`);
check(byShare[0][1] / D <= C.max_kind_share, "R4b", "dominant kind", `${byShare[0][0]} ${pct(byShare[0][1] / D)}; maximum ${pct(C.max_kind_share)}`);

const twice = []; L.forEach((x, i) => { if (i && main(L[i - 1]) === main(x)) twice.push(`${L[i - 1].id}-${x.id} ${main(x)}`); });
check(!twice.length, "R5", "same technique twice in a row", twice.length ? twice.join("; ") : "none", "WARN");

const filled = (v) => v && typeof v === "object" ? Object.values(v).length > 0 && Object.values(v).every(filled) : String(v || "").trim() !== "";
const noSource = R.filter((x) => !filled(x.file) && !filled(x.candidate));
check(!noSource.length, "R6", "real shots have a file or candidate", noSource.length ? "missing: " + noSource.map((x) => x.id).join(", ") : `all ${R.length} real shots`);

const G = {}; for (const x of L) { const k = C.graphic_techniques.includes(main(x)) ? main(x) : C.graphic_kinds.includes(x.kind) ? x.kind : null; if (k) (G[k] = G[k] || []).push(x.id); }
const nG = Object.keys(G).length;
check(nG >= C.min_graphic, "R7", "graphic techniques", `${nG}: ${Object.entries(G).map(([k, ids]) => `${k} (${ids.join(", ")})`).join("; ") || "none"}; minimum ${C.min_graphic}`);

const LH = L.filter((x) => x.hands), sH = LH.reduce((s, x) => s + x.d, 0);
check(sH / D <= C.hands_max_share, "R8a", "hands share", `${pct(sH / D)} (${sH.toFixed(1)} s: ${LH.map((x) => x.id).join(", ") || "none"}); maximum ${pct(C.hands_max_share)}`);
const handsPairs = []; L.forEach((x, i) => { if (i && L[i - 1].hands && x.hands) handsPairs.push(`${L[i - 1].id}-${x.id}`); });
check(!handsPairs.length, "R8b", "hands in two consecutive shots", handsPairs.length ? handsPairs.join(", ") : "none");

// ---------------------------------------------------------------- result
for (const q of T) if (!q.ok && q.weight === "BLOCK") { const w = waivers.find((e) => e.rule === q.id); if (w) { q.weight = "WAIVED"; q.approved_in = w.approved_in; } }
const blocks = T.filter((q) => !q.ok && q.weight === "BLOCK"), notes = T.filter((q) => !q.ok && q.weight !== "BLOCK");
console.log(`VARIETY GATE: ${planName} | ${L.length} shots, ${D.toFixed(1)} s`);
for (const q of T) {
  const tag = q.ok ? "OK    " : q.weight === "BLOCK" ? "FAIL  " : q.weight === "WAIVED" ? "WAIVED" : q.weight === "INFO" ? "INFO  " : "WARN  ";
  console.log(`  ${tag} ${q.id} ${q.name}: ${q.text}${q.weight === "WAIVED" ? ` [exception ${q.approved_in}]` : ""}`);
}
for (const i of ignored) console.log(`  IGNORED EXCEPTION: ${i}`);
console.log(`RESULT: CODE ${blocks.length ? 1 : 0}, ${blocks.length ? `plan blocked (${blocks.length} failures)` : "plan passes"}${notes.length ? `, notes: ${notes.length}` : ""}`);
if (opt.json) fs.writeFileSync(opt.json, JSON.stringify({ plan: planName, checks: T, ignored_exceptions: ignored, real_share: uR, thirds, longest_run: longest, kinds: U, graphic: G, code: blocks.length ? 1 : 0 }, null, 1));
process.exit(blocks.length ? 1 : 0);
