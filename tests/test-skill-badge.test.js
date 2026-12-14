// skills.js: parsing pixel-hq-skills.json and resolving agent.skill labels (copied in two mods).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const REPO = path.resolve(__dirname, "..");
const read = (rel) => fs.readFileSync(path.join(REPO, rel), "utf8");
const src = read("mods/company-agents/skills.js");
const { parseSkills, skillBase, resolveSkill, typeTag, clip, skillTip } = new Function(
  `${src.replace(/^export /gm, "")}\nreturn { parseSkills, skillBase, resolveSkill, typeTag, clip, skillTip };`)();

test("both mods carry the same skills.js", () => {
  assert.equal(read("mods/company-pane/skills.js"), src);
});

test("parseSkills keeps valid entries and drops the rest", () => {
  const cfg = parseSkills(JSON.stringify({ skills: {
    "product-owner": { name: "Product Owner", role: "Backlog", short: "PO", color: "#CBA6F7" },
    "no-colour": { name: "X" },
    "bad-colour": { name: "X", color: "purple" },
    "no-name": { color: "#ffffff" },
    "no-short": { name: "Data Analyst", color: "#94e2d5" },
  } }));
  assert.deepEqual(Object.keys(cfg).sort(), ["no-short", "product-owner"]);
  assert.equal(cfg["product-owner"].color, "#cba6f7");
  assert.equal(cfg["no-short"].short, "DA");
  assert.equal(cfg["no-short"].role, null);
});

test("parseSkills treats a missing or broken file as empty", () => {
  for (const raw of [null, "", "{", "[]", '{"skills": 3}']) assert.deepEqual(parseSkills(raw), {});
});

test("resolveSkill matches the full name, then the name after the last colon", () => {
  const cfg = { "product-owner": { name: "PO", role: null, short: "PO", color: "#cba6f7" } };
  for (const label of ["product-owner", "product-owner:product-owner", "anthropic-skills:product-owner"]) {
    assert.equal(resolveSkill(label, cfg).kind, "persona", label);
  }
  assert.deepEqual(resolveSkill("dumb-down:dumb-down", cfg), { kind: "plain", skill: "dumb-down:dumb-down", base: "dumb-down" });
  assert.equal(resolveSkill("", cfg), null);
  assert.equal(resolveSkill(undefined, cfg), null);
  assert.equal(resolveSkill("product-owner", null).kind, "plain");
  assert.equal(skillBase("a:b:c"), "c");
});

test("typeTag and clip shorten names for small spaces", () => {
  assert.equal(typeTag("general-purpose"), "GP");
  assert.equal(typeTag("quant-reviewer"), "QR");
  assert.equal(typeTag("Explore"), "EX");
  assert.equal(typeTag(""), "");
  assert.equal(clip("general-purpose", 11), "general-pu…");
  assert.equal(clip("short", 11), "short");
});

test("skillTip joins the full name, the persona and the description", () => {
  const persona = { kind: "persona", skill: "team:helper", name: "Helper", role: "Assistant", short: "HE", color: "#cba6f7" };
  assert.equal(skillTip(persona, "Helps with things."), "team:helper · Helper (Assistant) · Helps with things.");
  assert.equal(skillTip({ ...persona, role: null }, ""), "team:helper · Helper");
  assert.equal(skillTip({ kind: "plain", skill: "tool:lint", base: "lint" }, "  Lints code. "), "tool:lint · Lints code.");
  assert.equal(skillTip({ kind: "plain", skill: "tool:lint", base: "lint" }, undefined), "tool:lint");
  assert.equal(skillTip(null, "x"), "");
});
