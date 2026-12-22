// Black-box tests for variety_gate.mjs on synthetic plans. Run: node gates/tests/test_variety_gate.mjs
import { spawnSync } from "node:child_process";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const GATE = path.join(HERE, "..", "variety_gate.mjs");
const FIX = (n) => path.join(HERE, "fixtures", n);
const TMP_ROOT = path.join(HERE, "..", "..", ".tmp_tests");
fs.mkdirSync(TMP_ROOT, { recursive: true });
const TMP = fs.mkdtempSync(path.join(TMP_ROOT, "variety-"));
const write = (name, data) => { const p = path.join(TMP, name); fs.writeFileSync(p, typeof data === "string" ? data : JSON.stringify(data)); return p; };
const run = (...args) => { const r = spawnSync(process.execPath, [GATE, ...args], { encoding: "utf8" }); return { code: r.status, out: r.stdout + r.stderr }; };
const exc = (entries) => write("exc.json", { exceptions: entries.map((e) => ({ gate: "variety", plan: "plan_fail.json", reason: "test", ...e })) });

const tests = {
  "varied plan passes"() {
    const { code, out } = run(FIX("plan_pass.json"));
    assert.equal(code, 0, out); assert.match(out, /RESULT: CODE 0, plan passes/);
  },
  "monotonous plan is blocked on every rule it breaks"() {
    const { code, out } = run(FIX("plan_fail.json"));
    assert.equal(code, 1, out);
    for (const id of ["R1", "R3", "R4b", "R6", "R7", "R8a", "R8b"]) assert.match(out, new RegExp(`FAIL\\s+${id} `), `${id} should fail\n${out}`);
    assert.match(out, /WARN\s+R5 /);
    assert.match(out, /plan blocked \(7 failures\)/);
  },
  "two graphic techniques are blocked, three pass"() {
    // the good plan has four: drawing, map, shadow, diagram; turn the last ones into plain 3D shots
    const plan = JSON.parse(fs.readFileSync(FIX("plan_pass.json"), "utf8"));
    const without = (...ids) => ({ ...plan, shots: plan.shots.map((x) => ids.includes(x.id) ? { ...x, kind: "3D", technique: `scene_${x.id}` } : x) });
    const three = run(write("three.json", without("S8")));
    assert.equal(three.code, 0, three.out); assert.match(three.out, /OK\s+R7 graphic techniques: 3:/);
    const two = run(write("two.json", without("S6", "S8")));
    assert.equal(two.code, 1, two.out); assert.match(two.out, /FAIL\s+R7 graphic techniques: 2:/); assert.match(two.out, /\(1 failures\)/);
  },
  "schema errors block"() {
    const { code, out } = run(FIX("plan_schema_error.json"));
    assert.equal(code, 1, out); assert.match(out, /FAIL\s+R0 schema: .*B2, B3/);
  },
  "one approved exception waives only its rule"() {
    const { code, out } = run(FIX("plan_fail.json"), "--exceptions", exc([{ rule: "R3", approved_in: "ENTRY 9" }]));
    assert.equal(code, 1, out); assert.match(out, /WAIVED R3 .*\[exception ENTRY 9\]/); assert.match(out, /\(6 failures\)/);
  },
  "approved exceptions for every failure let the plan pass"() {
    const all = ["R1", "R3", "R4b", "R6", "R7", "R8a", "R8b"].map((rule) => ({ rule, approved_in: "ENTRY 9" }));
    const { code, out } = run(FIX("plan_fail.json"), "--exceptions", exc(all));
    assert.equal(code, 0, out);
  },
  "exception without approved_in is ignored"() {
    const { code, out } = run(FIX("plan_fail.json"), "--exceptions", exc([{ rule: "R3" }]));
    assert.equal(code, 1, out); assert.match(out, /IGNORED EXCEPTION: R3: no approved_in/); assert.match(out, /FAIL\s+R3 /);
  },
  "expired exception is ignored"() {
    const { code, out } = run(FIX("plan_fail.json"), "--exceptions", exc([{ rule: "R3", approved_in: "ENTRY 9", expires: "2000-01-01" }]));
    assert.equal(code, 1, out); assert.match(out, /expired 2000-01-01/);
  },
  "exception for another plan does not apply"() {
    const { code, out } = run(FIX("plan_fail.json"), "--exceptions", exc([{ rule: "R3", approved_in: "ENTRY 9", plan: "other.json" }]));
    assert.equal(code, 1, out); assert.match(out, /FAIL\s+R3 /);
  },
  "info_only config downgrades a rule to information"() {
    const cfg = JSON.parse(fs.readFileSync(path.join(HERE, "..", "variety.config.json"), "utf8"));
    const p = write("cfg.json", { ...cfg, info_only: ["R1", "R3", "R4b", "R6", "R7", "R8a", "R8b"] });
    const { code, out } = run(FIX("plan_fail.json"), "--config", p);
    assert.equal(code, 0, out); assert.match(out, /INFO\s+R1 /);
  },
  "gaps, overlaps and repeated shots block"() {
    const plan = JSON.parse(fs.readFileSync(FIX("plan_pass.json"), "utf8")), [first, ...rest] = plan.shots;
    assert.equal(run(write("dup.json", [first, first, ...rest])).code, 1);
    assert.equal(run(write("overlap.json", [{ ...first, end: 45 }, ...rest])).code, 1);
    assert.equal(run(write("gap.json", plan.shots.filter((x) => x.id !== "S3"))).code, 1);
    assert.equal(run(write("small.json", [{ ...first, end: 20.05 }, ...rest])).code, 0);     // within the tolerance
    const cfg = JSON.parse(fs.readFileSync(path.join(HERE, "..", "variety.config.json"), "utf8"));
    const wide = write("wide.json", { ...cfg, timeline_tolerance_s: 1 });                    // shots that overlap for a transition
    assert.equal(run(write("transition.json", [{ ...first, end: 21 }, ...rest]), "--config", wide).code, 0);
  },
  "an empty candidate form is not a source"() {
    const plan = JSON.parse(fs.readFileSync(FIX("plan_pass.json"), "utf8"));
    plan.shots[0].candidate = { link: "", author: "", licence: "" };
    const { code, out } = run(write("cand.json", plan)); assert.equal(code, 1, out); assert.match(out, /FAIL\s+R6 /);
  },
  "exceptions need a number, a reason and a real date"() {
    for (const bad of [{ approved_in: false }, { approved_in: "TODO" }, { approved_in: "ENTRY 9", reason: "" }, { approved_in: "ENTRY 9", expires: "31.12.2020" }, { approved_in: "ENTRY 9", expires: "2026-9-1" }]) {
      const { out } = run(FIX("plan_fail.json"), "--exceptions", exc([{ rule: "R3", ...bad }])); assert.match(out, /FAIL\s+R3 /, JSON.stringify(bad));
    }
  },
  "json result is written"() {
    const p = path.join(TMP, "res.json");
    run(FIX("plan_fail.json"), "--json", p);
    assert.equal(JSON.parse(fs.readFileSync(p, "utf8")).code, 1);
  },
  "usage errors return 2"() {
    assert.equal(run().code, 2);
    assert.equal(run(path.join(TMP, "missing.json")).code, 2);
    assert.equal(run(write("broken.json", "{ not json")).code, 2);
    assert.equal(run(write("empty.json", [])).code, 2);
    assert.equal(run(FIX("plan_pass.json"), "--frobnicate").code, 2);
  },
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n${e.message}`); }
}
fs.rmSync(TMP, { recursive: true, force: true });
console.log(`${Object.keys(tests).length - failed}/${Object.keys(tests).length} variety gate tests passed`);
process.exit(failed ? 1 : 0);
