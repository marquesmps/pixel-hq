# PHQ-004: Show which Claude Code sessions have Remote Control on with a phone at the desk

**Product:** Pixel HQ (fork) · **Size:** M · **Repo changed:** this fork

## Use case

As someone who drives some Claude Code sessions from a phone through Remote Control, I want each desk to show when its session has Remote Control on so that I can tell at a glance which agents I can reach away from the computer and which I can only reach here.

## Description

- **Today:**
  - Nothing in Pixel HQ shows Remote Control. "Remote" in the mods means only stations on another machine and git remotes.
  - Desks already draw per-session state from terminal labels set by `claude-activity.py` (ADR-002): the skill badge (PHQ-001), interns and the shell-job server lights.
  - The office art is rectangles on a 4 px grid, animated with native `.loop()` (twinkling lights, bobbing paper piles, `zzz`, clash sparks). Herdr does not run CSS or SMIL animation in SVG.
  - Unknown: whether Claude Code tells hooks or the status line when Remote Control turns on or off. The CLI has internal names for the state, but no hook field or status line field has been confirmed.
- **Step 1, a short check (first, before any drawing):**
  - Start a session with Remote Control on and one without, and record what the status line input and each hook payload carry, using a throwaway settings file as in PHQ-001's check.
  - Pick the source, in this order: a field in the status line input or a hook payload; else a typed `/remote-control` command seen by `UserPromptSubmit`, which can turn the badge on but may miss it being turned off another way.
  - Write the result into ADR-002 as an amendment. If there is no reliable source at all, stop here and record that instead of drawing anything.
- **Step 2, the label:** `claude-activity.py` sets `agent.remote=1` while Remote Control is on and removes it when it goes off or the session starts, resumes, is cleared or ends.
- **Step 3, the desk:**
  - **Phone in hand:** while `agent.remote` is set, the pet holds a small phone with a lit screen, and three signal arcs above it light up one after another, looping. The pet's state animations still play: it taps the phone while working, and the phone rests on the desk while idle.
  - **Antenna fallback:** when a desk is too small for the phone to read, the desk's monitor gets a small antenna with the same arcs instead.
  - The desk tooltip says `Remote Control on`.
- **Done:** a PR on this fork with the check's result in ADR-002, the hook change, the drawing, tests for the label and the desk, and a README line. Merged straight into the fork's `main`.

## Acceptance criteria

1. The check's result shall be written in ADR-002: which signal Pixel HQ reads, and whether it sees Remote Control turning off as well as on.
2. While a session has Remote Control on, its terminal shall have the label `agent.remote=1`, and when Remote Control goes off or the session starts, resumes, is cleared or ends, the label shall be removed within the hook's usual delay.
3. While a desk's terminal has `agent.remote`, the desk shall show the pet holding a phone with signal arcs that light up in turn, and the desk tooltip shall include `Remote Control on`.
4. Where a desk is drawn smaller than the phone's minimum readable size, the desk shall show the antenna with arcs on its monitor instead of the phone.
5. While a desk's terminal has no `agent.remote` label, the desk shall look exactly as it does today.
6. If the check finds no signal that turns the label off, then the README shall say the phone can stay after Remote Control is turned off and how to clear it.

## Out of scope

- Turning Remote Control on or off from Pixel HQ.
- Showing which device or person is connected.
- Remote Control for agents other than Claude Code.
- A separate look for stations on another machine (they already have their own line in the station list).
