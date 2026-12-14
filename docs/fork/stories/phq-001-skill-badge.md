# PHQ-001: Show which Claude Code skill each agent desk has loaded

**Product:** Pixel HQ (fork) · **Size:** M · **Repo changed:** this fork

## Use case

As someone who runs several Claude Code agents, each loading different skills, I want each desk and pane header to show the skill its agent has loaded so that I can see at a glance which role each agent is playing.

## Description

- **Today:** Pixel HQ shows one desk per terminal that runs an agent. Every Claude Code desk looks the same ("Claude Code · Staff Engineer"), whatever skill the agent has loaded. A skill is instructions loaded into the running session, so Herdr cannot see it. Sub-agents show up as unnamed interns, from the `agent.threads` count that `mods/company-agents/claude-activity.py` writes from Claude Code hooks (`helpers.js` draws them).
- **The work:**
  - A Claude Code hook labels the terminal `agent.skill=<skill name>` when a skill loads. Two triggers:
    - the `Skill` tool (PreToolUse, matcher `Skill`);
    - a slash command typed by the user (UserPromptSubmit, prompt starting with `/<skill>`).
  - Add this to `claude-activity.py` as new actions, so its existing `install` / `uninstall` command sets it up.
  - The same hook records each running sub-agent's type from the SubagentStart payload in a new `agent.thread_types` label.
  - `company-pane` and `company-agents` read the labels and draw them.
- **Look:** in the layout's own Catppuccin colours and pixel chip style.
  - A skill listed in a local config file (a persona) replaces the pane's name and role chip with its own label and colour, and puts a pinned badge above the pet.
  - Any other skill adds one grey chip with the skill's name.
  - Interns carry a small tag with their sub-agent type.
- **Config:** a local file `pixel-hq-skills.json` in the Herdr config folder, next to `pixel-hq-names.json`. It maps skill name to `{ name, role, short, colour }`. The repo ships only a generic example; a person's own skills never go in the repo (see ADR-001).
- **Done:** a PR on this fork with the hook actions, the drawing changes, an example config, tests next to the existing ones in `tests/`, and a short README section.

## Acceptance criteria

1. When the agent in a Herdr terminal loads a skill through the `Skill` tool or a typed slash command, the hook shall set that terminal's `agent.skill` label to the skill's name within one hook run.
2. When a Claude Code session starts, resumes or is cleared, the hook shall remove the `agent.skill` label.
3. Where `pixel-hq-skills.json` lists the loaded skill, the pane header shall show that entry's name and role chip in its colour, and the desk shall show its `short` badge above the pet and its colour on the nameplate.
4. If the loaded skill is not listed in `pixel-hq-skills.json`, or the file is missing or invalid, then the pane header shall keep its normal name and role and add one grey chip with the skill name.
5. While a sub-agent with a known type is running, its intern shall show that type in a tag under it.
6. The `install` command shall add the new hook entries without duplicating them on a second run, and `uninstall` shall remove them along with the existing ones.

## Out of scope

- Showing more than one skill per agent: only the most recent one is shown.
- Agents other than Claude Code (Codex, OpenCode, Hermes, agy).
- Editing `pixel-hq-skills.json` from inside Herdr; it is edited by hand.
- Changing the updater (see ADR-001).
