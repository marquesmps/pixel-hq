# PHQ-002: Explain a desk's skill badge on hover with its name and description

**Product:** Pixel HQ (fork) · **Size:** S · **Repo changed:** this fork

## Use case

As someone who runs several Claude Code agents with different skills, I want to hover a desk's skill badge and see the skill's full name, persona and what the skill does so that I can tell what an unfamiliar or shortened badge means without opening the session.

## Description

- **Today (PHQ-001):**
  - The desk badge shows only the persona's short tag (`◆ PO`) or a shortened skill name, and has no hover text.
  - The full skill name appears only in the desk's and header's tooltips; the skill's own description appears nowhere.
  - `claude-activity.py` sets `agent.skill`; `skills.js` resolves it against the local `pixel-hq-skills.json` (ADR-002).
- **The work:**
  - When the hook sets `agent.skill`, it also finds that skill's `SKILL.md`:
    - the project's `.claude/skills/<name>/`
    - `~/.claude/skills/<name>/`
    - an installed plugin's `skills/<name>/` under `~/.claude/plugins/` (preferring the plugin the name is namespaced with, skipping deleted plugins in `.trash`).
  - It labels the terminal `agent.skill_desc` with the frontmatter `description`, made single-line and cut to about 160 characters.
  - `skills.js` builds one tooltip text: full skill name, persona name and role when there is one, and the description.
  - The desk badge, the header's skill chip and the header's "via …" text show that tooltip.
- **Done:** a PR on this fork with the hook change, the tooltip, tests and a README line. The description is read from the person's local skill files at run time; the repo's tests use made-up skills.

## Acceptance criteria

1. When the hook sets `agent.skill` and that skill's `SKILL.md` is found, the hook shall set `agent.skill_desc` to its frontmatter description on one line, at most 160 characters, ending in `…` when cut.
2. If no `SKILL.md` is found for the skill, or it has no description, then the hook shall remove `agent.skill_desc`.
3. When a Claude Code session starts, resumes, is cleared or ends, the hook shall remove `agent.skill_desc` along with `agent.skill`.
4. While an agent has a skill loaded, hovering its desk badge shall show the full skill name, the persona's name and role when the skill is listed in `pixel-hq-skills.json`, and the description when there is one.
5. While an agent has a skill loaded, the pane header's skill chip (plain skill) or "via …" text (persona) shall show the same tooltip text as the desk badge.

## Out of scope

- A click popup on the badge (a later story if hovering is not enough).
- Reading descriptions of skills on other machines' disks: the label carries the text, so remote desks show what their own hook found.
- Changing what a click on the desk does.
