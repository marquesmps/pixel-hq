// The skill an agent has loaded, from its terminal's `agent.skill` label (set by claude-activity.py),
// and how to show it, from the person's own `pixel-hq-skills.json` in the Herdr config folder:
//   { "skills": { "<skill name>": { "name": "…", "role": "…", "short": "…", "color": "#rrggbb" } } }
// A listed skill is a persona: it takes over the desk's name, role and colour. Any other skill is
// plain: a grey chip with its name. Keep this file identical in company-agents and company-pane.

const HEX = /^#[0-9a-fA-F]{6}$/;
const text = (v, max) => (typeof v === "string" && v.trim() ? v.trim().slice(0, max) : null);

// The config, checked: entries without a valid colour are skipped; a bad file is an empty config.
export function parseSkills(raw) {
  let data;
  try { data = JSON.parse(String(raw ?? "")); } catch { return {}; }
  const skills = data && typeof data === "object" && data.skills && typeof data.skills === "object" ? data.skills : {};
  const out = {};
  for (const [key, v] of Object.entries(skills)) {
    if (!v || typeof v !== "object" || !HEX.test(String(v.color ?? ""))) continue;
    const name = text(v.name, 40);
    if (!name) continue;
    out[key] = { name, role: text(v.role, 32), short: text(v.short, 6) ?? name.slice(0, 2).toUpperCase(), color: v.color.toLowerCase() };
  }
  return out;
}

// `product-owner:product-owner` and `anthropic-skills:product-owner` are the same skill: try the
// full name, then the part after the last colon.
export const skillBase = (label) => String(label ?? "").split(":").pop();

export function resolveSkill(label, cfg) {
  const skill = String(label ?? "").trim();
  if (!skill) return null;
  const base = skillBase(skill);
  const p = (cfg ?? {})[skill] ?? (cfg ?? {})[base];
  return p ? { kind: "persona", skill, ...p } : { kind: "plain", skill, base };
}

// The hover text for a loaded skill: its full name, the persona (name and role) when it has one,
// and the skill's own description (agent.skill_desc, from its SKILL.md) when the hook found one.
export function skillTip(sk, desc) {
  if (!sk) return "";
  const who = sk.kind === "persona" ? `${sk.name}${sk.role ? ` (${sk.role})` : ""}` : "";
  const d = String(desc ?? "").trim();
  return [sk.skill, who, d].filter(Boolean).join(" · ");
}

// An intern's tag, from its sub-agent type (interns are too narrow for names):
// `general-purpose` → `GP`, `quant-reviewer` → `QR`, `Explore` → `EX`.
export function typeTag(type) {
  const parts = String(type ?? "").split(/[-_\s]+/).filter(Boolean);
  if (!parts.length) return "";
  return (parts.length > 1 ? parts.map((w) => w[0]).join("").slice(0, 3) : parts[0].slice(0, 2)).toUpperCase();
}

// A short label for badges: `general-purpose` → `general-pu…`.
export const clip = (s, n) => { const t = String(s ?? ""); return t.length > n ? `${t.slice(0, n - 1)}…` : t; };
