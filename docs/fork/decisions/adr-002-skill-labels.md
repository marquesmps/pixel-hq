# ADR-002: Skill labels and the local skills config

**Status:** Accepted · **Story:** PHQ-001

## Context

A Claude Code skill is instructions loaded into a running session, so Herdr cannot see it. Pixel HQ already learns about Claude Code activity through terminal labels written by `mods/company-agents/claude-activity.py` from Claude Code hooks (`agent.jobs`, `agent.threads`).

We checked the hook payloads on Claude Code 2.x:
- `PreToolUse` for the `Skill` tool carries `tool_input.skill` (for example `plugin:skill`).
- A skill typed as a slash command does not go through the Skill tool. `UserPromptSubmit` carries the raw prompt (`/plugin:skill args`), along with built-ins such as `/clear` and background-task notifications.
- `SubagentStart` carries `agent_id` and `agent_type`.

The same skill can appear under several names (`product-owner:product-owner`, `anthropic-skills:product-owner`).

## Decision

1. **Two new labels**, written by `claude-activity.py`:
   - `agent.skill`: the skill the session loaded last. It is set by `PreToolUse` `Skill`, and by a typed `/name` on `UserPromptSubmit` when `name` is namespaced (`plugin:skill`) or has a `SKILL.md` in the project's or the user's `.claude/skills/`. Built-ins never match. Values are limited to `[A-Za-z0-9._:/-]`, 80 characters at most. The label is removed on `SessionStart` (startup, resume, clear) and `SessionEnd`. It survives compaction.
   - `agent.thread_types`: the types of running sub-agents, oldest first, comma-joined and **positional** (an empty slot for an untyped one), so intern *i* gets type *i*. Empty when no sub-agent has a type.
2. **Installer fix:** `setup()` strips our entries from every event before adding rows, so an event can have several rows (`PreToolUse` now has `Bash` and `Skill`), and stale entries from older versions are removed.
3. **Display config is local:** `~/.config/herdr-app/pixel-hq-skills.json`, `{"skills": {"<name>": {"name", "role", "short", "color"}}}`, polled every 3 s by company-agents and shared as `pixel-hq.skills`. An entry needs a `name` and a `#rrggbb` colour. A broken file counts as empty. A label matches an entry by its full name, then by the part after the last colon.
4. **Precedence** for a desk's name and role: a manual rename from the pane header (`pixel-hq-names.json`) wins over a persona, which wins over the defaults. A status colour (focused, blocked, clash, idle) still wins over the persona's nameplate colour.
5. **`skills.js`** is copied in company-agents and company-pane (mods cannot import each other), like `duck.js`. A test keeps the two copies identical.
6. **Interns show a 2-3 letter type tag** (`GP`, `QR`) with the full type on hover, because interns are about 15 px wide and full names would overlap.

## Amendment (PHQ-002)

7. **`agent.skill_desc`**: when the hook sets `agent.skill`, it also looks up that skill's `SKILL.md` and labels its frontmatter `description`, on one line and cut to 160 characters with `…`.
   - Lookup order for a namespaced name (`plugin:skill`): the plugin's own `skills/<name>/` under `~/.claude/plugins/` first, matched on the folders above `skills/`, because plugin and skill folders often share a name. Then any other plugin's, newest first. Then the project's and the user's `.claude/skills/`.
   - A name without a namespace checks the local folders first.
   - Deleted plugins in `.trash` are skipped. A missing file or description removes the label.
   - The text travels in the label, so a desk on another machine shows what its own hook found. The desk badge and the header's skill chip or "via …" text share one tooltip (`skillTip` in `skills.js`): full name · persona (name and role) · description.

## Amendment (PHQ-004)

8. **`agent.remote`**: `"1"` while the session has Remote Control on, empty otherwise.
   - **Signal:** Claude Code documents no Remote Control field in the status line input or any hook payload, and no hook event for it turning on or off. It does set `CLAUDE_CODE_BRIDGE_SESSION_ID` in the environment of hooks while a Remote Control connection is active (Claude Code 2.1.199 and later). `claude-activity.py` reads it on **every** hook run, whatever the action, and sends the label only when it changes. `SessionEnd` always removes it.
   - **Freshness:** the label follows at the next hook run (at least every prompt and every turn end). Turning Remote Control on or off while the agent is idle shows after the next prompt.
   - **Drawing** (`remote.js`, placed by `main.js`): at desk scale 0.7 or more, a working or blocked pet holds a phone at its left side with three signal arcs going up-left, and an idle or done desk has the phone lying on the desk's left end. Smaller desks show an antenna on the left cubicle panel instead. The arcs light outward through easing (the loop API has no delay). The pet tooltip adds "Remote Control on".

## Consequences

- Only Claude Code sets `agent.skill`. Other agents could write the same label later.
- Only the most recent skill is shown. A session that loads several skills shows the last one.
- Upstream merges may conflict in `company-agents/main.js` and `company-pane/main.js`; the changes are kept to a few touch points.
