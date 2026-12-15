// Move to station (PHQ-003): give a tab's or pane's terminals to another station.
// A terminal belongs to the station in its herdr.space label, and the window reads
// that label only for a terminal without a pane. So each terminal is parked first,
// then re-labelled; the first one lands in a new tab and the rest join that tab.
// Only stations on this computer: hc here labels this computer's terminals.

// The station that holds a tab.
export function stationOf(spaceList, tabId) {
  return (spaceList ?? []).find((s) => (s.tabs ?? []).some((t) => t.id === tabId)) ?? null;
}

// Stations a terminal in `from` can move to: the others on this computer.
export function moveTargets(spaceList, from) {
  if (!from || from.machine) return [];
  return (spaceList ?? []).filter((s) => s.id !== from.id && !s.machine);
}

// Terminals to move: the pane's own, or every terminal pane in the tab, in order.
export function terminalsToMove(paneList, target) {
  if (target?.terminal) return [target.terminal];
  return (paneList ?? []).filter((p) => p.tab === target?.tab && p.terminal).map((p) => p.terminal);
}

// deps: run(command, args), hc(args) → {code, stderr}, paneOf(terminal) → PaneInfo | null,
// sleep(ms). Returns { ok: true, tab } or { ok: false, terminal, error }.
export async function moveTerminals(addresses, spaceId, deps, { tries = 100, every = 30 } = {}) {
  const { run, hc, paneOf, sleep } = deps;
  const until = async (done) => {
    for (let i = 0; i < tries; i++) {
      const v = done();
      if (v) return v;
      await sleep(every);
    }
    return done();
  };
  let tab = null;
  for (const t of addresses) {
    run("terminal.park", { terminal: t });
    if (!(await until(() => !paneOf(t)))) return { ok: false, terminal: t, error: "it kept its pane after parking" };
    const res = await hc(["label", t, `herdr.space=${spaceId}`, `herdr.tab=${tab ?? ""}`])
      .catch((e) => ({ code: 1, stderr: String(e?.message ?? e) }));
    if (res.code !== 0) {
      // Parked, so still running: give it a pane again rather than leave it hidden.
      run("terminal.keep", { terminal: t });
      return { ok: false, terminal: t, error: (res.stderr ?? "").trim() || `hc exited ${res.code}` };
    }
    const pane = await until(() => paneOf(t));
    if (!pane) return { ok: false, terminal: t, error: "it did not appear in the station" };
    tab ??= pane.tab;
  }
  if (tab) {
    run("space.select", { id: spaceId });
    run("tab.select", { id: tab });
  }
  return { ok: true, tab };
}
