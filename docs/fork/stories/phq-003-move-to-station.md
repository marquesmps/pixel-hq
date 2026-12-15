# PHQ-003: Move a tab or pane's session to another station from the right-click menu

**Product:** Pixel HQ (fork) · **Size:** S · **Repo changed:** this fork

## Use case

As someone who runs several Claude Code agents across stations, I want to move a running session to another station from its right-click menu so that I can close the station it was started in without ending that session.

## Description

- **Today:**
  - A terminal belongs to the station (Herdr space) it was started in, through its `herdr.space` label. Closing a station ends every terminal that belongs to it, including one that is parked or currently shown in another station's pane with `terminal.show`.
  - Changing `herdr.space` on a terminal that still has a pane does nothing. The window reads the label only for a terminal without a pane.
  - Checked by hand with throwaway stations: `terminal.park`, then `hc label <t> herdr.space=<target id> herdr.tab=`, moves the terminal into the target station as a new tab. It keeps running, and a station left empty closes on its own.
  - The right-click menus come from `company-menu` (`props.tab` is `"pane"`, `"tab"` or `"space"`). `company-tabs` opens the tab menu on a right-click on a tab, and a right-click in a terminal opens the pane menu (`terminal.right_click` set to `"menu"`, the default). Neither offers a move.
- **The work:**
  - Add a **Move to station…** item to the tab and pane menus in `company-menu`. It opens a short list of the other stations on this computer, by name.
  - Choosing a station moves the pane's terminal, or every terminal in the tab, with park and then re-label, in that order. The moved tab is shown afterwards.
  - Do the re-label through `hc` (the mod's `exec`), and report a failure in the menu instead of leaving a half-moved tab without saying so.
- **Done:** a PR on this fork with the menu item, tests for the command sequence (a fake `run` and `exec`, as in the existing mod tests), and a README line. Merged straight into the fork's `main`.

## Acceptance criteria

1. While a tab's or pane's right-click menu is open for a station on this computer and at least one other station is on this computer, the menu shall show a **Move to station…** item.
2. When the person picks a target station, the menu shall park each terminal being moved, then set its `herdr.space` label to the target station's id, with no `herdr.tab` for the first terminal (a new tab) and that new tab for the rest, so a moved tab's terminals stay together.
3. When the move finishes, every moved terminal shall still be running and shall appear in the target station, and the moved tab shall be shown.
4. If parking or re-labelling a terminal fails, then the menu shall show which terminal failed and shall not try to move the rest of the tab.
5. The station list shall not offer the terminal's own station or stations on other machines.

## Out of scope

- Moving a session to a station on another machine (a terminal runs on its own machine), or between two stations on the same remote machine (later, if needed: it would run `hc` there).
- Choosing the target tab, or merging the moved terminals into an existing tab: they always arrive as a new tab.
- Drag and drop between stations.
- Changing what closing a station does.
