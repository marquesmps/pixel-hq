// move.js (PHQ-003): moving a tab's or pane's terminals to another station.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const REPO = path.resolve(__dirname, "..");
const src = fs.readFileSync(path.join(REPO, "mods/company-menu/move.js"), "utf8");
const { stationOf, moveTargets, terminalsToMove, moveTerminals } = new Function(
  `${src.replace(/^export /gm, "")}\nreturn { stationOf, moveTargets, terminalsToMove, moveTerminals };`)();

const SPACES = [
  { id: "spA", name: "a", machine: null, tabs: [{ id: "tbA1" }, { id: "tbA2" }] },
  { id: "spB", name: "b", machine: null, tabs: [{ id: "tbB1" }] },
  { id: "spC", name: "c", machine: null, tabs: [] },
  { id: "box/spR", name: "remote", machine: "box", tabs: [{ id: "box/tbR1" }] },
];

test("stationOf finds the station that holds a tab", () => {
  assert.equal(stationOf(SPACES, "tbA2").id, "spA");
  assert.equal(stationOf(SPACES, "nope"), null);
});

test("moveTargets offers the other stations on this computer only", () => {
  assert.deepEqual(moveTargets(SPACES, SPACES[0]).map((s) => s.id), ["spB", "spC"]);
  assert.deepEqual(moveTargets(SPACES, SPACES[3]), []);
  assert.deepEqual(moveTargets(SPACES, null), []);
  assert.deepEqual(moveTargets([SPACES[0]], SPACES[0]), []);
});

test("terminalsToMove takes the pane's terminal, or every terminal pane in the tab", () => {
  const panes = [
    { pane: "p1", tab: "tbA1", terminal: "t1" },
    { pane: "p2", tab: "tbA1", terminal: null, mod: "company-files" },
    { pane: "p3", tab: "tbA1", terminal: "t3" },
    { pane: "p4", tab: "tbA2", terminal: "t4" },
  ];
  assert.deepEqual(terminalsToMove(panes, { terminal: "t3", tab: "tbA1" }), ["t3"]);
  assert.deepEqual(terminalsToMove(panes, { tab: "tbA1" }), ["t1", "t3"]);
});

// A fake window: park takes the pane away; a label with herdr.space puts the
// terminal in that station's given tab, or a new one.
function world(start, { failLabel, stickyPane } = {}) {
  const where = new Map(Object.entries(start)); // terminal -> tab | null
  const calls = [];
  let n = 0;
  return {
    calls,
    where,
    deps: {
      run: (cmd, args) => {
        calls.push([cmd, args]);
        if (cmd === "terminal.park" && !stickyPane) where.set(args.terminal, null);
        if (cmd === "terminal.keep") where.set(args.terminal, "tbKept");
      },
      hc: async (args) => {
        calls.push(["hc", args]);
        if (failLabel === args[1]) return { code: 2, stderr: "no such terminal\n" };
        const tab = args.find((a) => a.startsWith("herdr.tab=")).slice(10);
        where.set(args[1], tab || `tbNew${++n}`);
        return { code: 0, stderr: "" };
      },
      paneOf: (t) => (where.get(t) ? { terminal: t, tab: where.get(t) } : null),
      sleep: async () => {},
    },
  };
}

test("moving a tab parks then re-labels each terminal, all into one new tab, then shows it", async () => {
  const w = world({ t1: "tbA1", t3: "tbA1" });
  const res = await moveTerminals(["t1", "t3"], "spB", w.deps, { tries: 3 });
  assert.deepEqual(res, { ok: true, tab: "tbNew1" });
  assert.deepEqual(w.calls, [
    ["terminal.park", { terminal: "t1" }],
    ["hc", ["label", "t1", "herdr.space=spB", "herdr.tab="]],
    ["terminal.park", { terminal: "t3" }],
    ["hc", ["label", "t3", "herdr.space=spB", "herdr.tab=tbNew1"]],
    ["space.select", { id: "spB" }],
    ["tab.select", { id: "tbNew1" }],
  ]);
  assert.equal(w.where.get("t3"), "tbNew1");
});

test("a failed re-label stops the move, says which terminal, and gives it a pane back", async () => {
  const w = world({ t1: "tbA1", t3: "tbA1" }, { failLabel: "t1" });
  const res = await moveTerminals(["t1", "t3"], "spB", w.deps, { tries: 3 });
  assert.deepEqual(res, { ok: false, terminal: "t1", error: "no such terminal" });
  assert.deepEqual(w.calls.at(-1), ["terminal.keep", { terminal: "t1" }]);
  assert.ok(!w.calls.some(([c, a]) => c === "terminal.park" && a.terminal === "t3"), "t3 is not touched");
});

test("a terminal that keeps its pane is not re-labelled", async () => {
  const w = world({ t1: "tbA1" }, { stickyPane: true });
  const res = await moveTerminals(["t1"], "spB", w.deps, { tries: 3 });
  assert.equal(res.ok, false);
  assert.equal(res.terminal, "t1");
  assert.ok(!w.calls.some(([c]) => c === "hc"));
});

test("the menu offers Move to station… and lists stations through move.js", () => {
  const menu = fs.readFileSync(path.join(REPO, "mods/company-menu/main.js"), "utf8");
  assert.match(menu, /from "\.\/move\.js"/);
  assert.equal((menu.match(/\["Move to station…", "move"/g) ?? []).length, 2, "tab and pane menus");
});
