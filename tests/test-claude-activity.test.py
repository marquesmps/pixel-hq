#!/usr/bin/env python3
"""claude-activity.py: hook install/uninstall and the labels each action sends."""
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "mods", "company-agents", "claude-activity.py")
failures = []


def check(cond, msg):
    print(("PASS: " if cond else "FAIL: ") + msg)
    if not cond:
        failures.append(msg)


def ours(cfg):
    """(event, matcher, action) of every hook this script added."""
    out = []
    for event, groups in cfg.get("hooks", {}).items():
        for g in groups:
            for h in g.get("hooks", []):
                if "claude-activity.py" in h.get("command", ""):
                    out.append((event, g.get("matcher"), h["command"].rsplit(" ", 1)[-1]))
    return out


def test_install(home):
    settings = os.path.join(home, ".claude", "settings.json")
    os.makedirs(os.path.dirname(settings))
    user_hook = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}
    stale = {"hooks": [{"type": "command", "command": 'python3 -I "/old/claude-activity.py" gone'}]}
    with open(settings, "w") as f:
        json.dump({"model": "x", "hooks": {"PreToolUse": [user_hook], "Notification": [stale]}}, f)
    env = {**os.environ, "HOME": home}
    for _ in range(2):
        subprocess.run([sys.executable, SCRIPT, "install"], env=env, check=True, capture_output=True)
    cfg = json.load(open(settings))
    added = ours(cfg)
    check(cfg.get("model") == "x", "install keeps other settings")
    check(user_hook in cfg["hooks"]["PreToolUse"], "install keeps the user's own hook")
    check(("PreToolUse", "Bash", "job-start") in added and ("PreToolUse", "Skill", "skill-set") in added,
          "two rows on one event both survive (job-start and skill-set)")
    check(len(added) == len(set(added)), "installing twice adds no duplicates")
    check(not any(a == "gone" for _, _, a in added) and "Notification" not in cfg["hooks"],
          "install removes stale entries from events no longer listed")
    check(os.path.exists(settings + ".pixel-hq.bak"), "install keeps a backup")
    subprocess.run([sys.executable, SCRIPT, "uninstall"], env=env, check=True, capture_output=True)
    cfg = json.load(open(settings))
    check(ours(cfg) == [] and cfg["hooks"]["PreToolUse"] == [user_hook],
          "uninstall removes only our hooks")


class Desk:
    """Runs hook actions for terminal t1 with a fake `hc` that records its arguments."""

    def __init__(self, tmp):
        self.tmp = tmp
        self.log = os.path.join(tmp, "hc.log")
        bin_dir = os.path.join(tmp, "bin")
        os.makedirs(bin_dir)
        hc = os.path.join(bin_dir, "hc")
        with open(hc, "w") as f:
            f.write(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{self.log}"\n')
        os.chmod(hc, 0o755)
        self.home = os.path.join(tmp, "home")
        os.makedirs(self.home)
        self.env = {**os.environ, "HOME": self.home, "HC_TERMINAL_ID": "t1",
                    "XDG_RUNTIME_DIR": os.path.join(tmp, "run"), "PATH": bin_dir + os.pathsep + os.environ["PATH"]}
        self.env.pop("CLAUDE_CODE_BRIDGE_SESSION_ID", None)  # a test run from a Remote Control session

    def calls(self):
        return open(self.log).read().splitlines() if os.path.exists(self.log) else []

    def run(self, action, payload=None):
        before = len(self.calls())
        subprocess.run([sys.executable, "-I", SCRIPT, action], input=json.dumps(payload or {}),
                       env=self.env, check=True, text=True)
        for _ in range(100):  # hc runs detached (Popen): wait briefly for a new line
            if len(self.calls()) > before:
                break
            time.sleep(0.02)
        calls = self.calls()
        return self.labels(calls[-1]) if len(calls) > before else None

    @staticmethod
    def labels(line):
        # The fake hc logs its argv joined by spaces ("label t1 k=v ..."); a value may hold spaces,
        # so split on " agent." instead.
        parts = ("" + line.split(" ", 2)[2]).split(" agent.")
        return dict(("agent." + p if not p.startswith("agent.") else p).split("=", 1) for p in parts)


def write_skill(root, name, frontmatter):
    os.makedirs(os.path.join(root, name), exist_ok=True)
    with open(os.path.join(root, name, "SKILL.md"), "w") as f:
        f.write("---\n" + frontmatter + "\n---\n\n# Body\n")


def test_descriptions(tmp):
    d = Desk(tmp)
    plugins = os.path.join(d.home, ".claude", "plugins")
    write_skill(os.path.join(plugins, "synced", "org", "helper~g2", "skills"), "helper",
                'name: "helper"\ndescription: "Helps with \\"quoted\\" things. Use when asked."')
    write_skill(os.path.join(plugins, "cache", "other", "skills"), "helper", "description: The wrong plugin's helper.")
    write_skill(os.path.join(plugins, ".trash", "old", "helper", "skills"), "helper", "description: Deleted.")
    write_skill(os.path.join(d.home, ".claude", "skills"), "folded", "description: >-\n  A long description\n  folded over lines." + " word" * 60)
    write_skill(os.path.join(d.home, ".claude", "skills"), "bare", "name: bare")

    l = d.run("skill-set", {"tool_input": {"skill": "helper:helper"}})
    check(l and l.get("agent.skill_desc") == 'Helps with "quoted" things. Use when asked.',
          "the namespaced plugin's SKILL.md description becomes agent.skill_desc")
    l = d.run("turn-end", {"prompt": "/folded go", "cwd": tmp})
    desc = (l or {}).get("agent.skill_desc", "")
    check(desc.startswith("A long description folded over lines.") and len(desc) <= 160 and desc.endswith("…"),
          "a folded description is joined on one line and cut to 160 chars with …")
    l = d.run("skill-set", {"tool_input": {"skill": "bare"}})
    check(l and l.get("agent.skill") == "bare" and l.get("agent.skill_desc") == "", "no description removes agent.skill_desc")
    d.run("skill-set", {"tool_input": {"skill": "helper:helper"}})
    l = d.run("skill-set", {"tool_input": {"skill": "built-in-only"}})
    check(l and l.get("agent.skill_desc") == "", "a skill with no SKILL.md removes agent.skill_desc")
    d.run("skill-set", {"tool_input": {"skill": "helper:helper"}})
    l = d.run("reset", {})
    check(l and l.get("agent.skill_desc") == "", "reset removes agent.skill_desc")


def test_actions(tmp):
    d = Desk(tmp)
    project = os.path.join(tmp, "proj")
    os.makedirs(os.path.join(project, ".claude", "skills", "local-skill"))
    open(os.path.join(project, ".claude", "skills", "local-skill", "SKILL.md"), "w").close()

    l = d.run("skill-set", {"tool_input": {"skill": "product-owner:product-owner", "args": "x"}})
    check(l and l.get("agent.skill") == "product-owner:product-owner", "Skill tool sets agent.skill")

    l = d.run("turn-end", {"prompt": "/clear", "cwd": project})
    check(l is None, "a built-in /clear changes no label")

    l = d.run("turn-end", {"prompt": "/dumb-down:dumb-down low hooks", "cwd": project})
    check(l and l.get("agent.skill") == "dumb-down:dumb-down", "typed plugin skill sets agent.skill")

    l = d.run("turn-end", {"prompt": "  /local-skill please", "cwd": project})
    check(l and l.get("agent.skill") == "local-skill", "typed project skill with a SKILL.md sets agent.skill")

    l = d.run("turn-end", {"prompt": "/not-a-skill", "cwd": project})
    check(l is None, "typed unknown command keeps the skill")

    l = d.run("turn-end", {"prompt": "<task-notification>done</task-notification>", "cwd": project})
    check(l is None, "a background-task notification keeps the skill")

    l = d.run("sub-start", {"agent_id": "a1", "agent_type": "general-purpose"})
    check(l and l.get("agent.threads") == "1" and l.get("agent.thread_types") == "general-purpose",
          "sub-start records the sub-agent type")
    l = d.run("sub-start", {"agent_id": "a2"})
    l = d.run("sub-start", {"agent_id": "a3", "agent_type": "quant-reviewer"})
    check(l and l.get("agent.thread_types") == "general-purpose,,quant-reviewer",
          "types stay positional, oldest first, empty for an untyped one")
    l = d.run("sub-end", {"agent_id": "a1"})
    check(l and l.get("agent.threads") == "2" and l.get("agent.thread_types") == ",quant-reviewer",
          "sub-end drops that sub-agent's type")
    check(l and l.get("agent.skill") == "local-skill", "the skill outlives sub-agents and turns")

    l = d.run("reset", {})
    check(l and l.get("agent.skill") == "" and l.get("agent.thread_types") == "" and l.get("agent.threads") == "0",
          "reset removes agent.skill and agent.thread_types")

    l = d.run("skill-set", {"tool_input": {"skill": "bad name; rm -rf"}})
    check(l is None, "an unsafe skill name is ignored")


def test_remote(tmp):
    d = Desk(tmp)
    l = d.run("turn-end", {"prompt": "hi"})
    check(l and l.get("agent.remote") == "", "no Remote Control: agent.remote is empty")

    d.env["CLAUDE_CODE_BRIDGE_SESSION_ID"] = "session_test"
    l = d.run("turn-end", {"prompt": "hi again"})
    check(l and l.get("agent.remote") == "1", "Remote Control on: any hook run sets agent.remote=1")
    l = d.run("job-start", {"tool_use_id": "x1"})
    check(l and l.get("agent.remote") == "1" and l.get("agent.jobs") == "1", "it stays on through other actions")
    l = d.run("job-end", {"tool_use_id": "x1"})
    l = d.run("turn-end", {"prompt": "same again"})
    check(l is None, "nothing changed: no label is sent")

    l = d.run("reset", {"hook_event_name": "SessionStart", "source": "resume"})
    check(l is None or l.get("agent.remote") == "1", "a resume with Remote Control on keeps agent.remote")
    l = d.run("reset", {"hook_event_name": "SessionEnd"})
    check(l and l.get("agent.remote") == "", "the session ending removes agent.remote")

    l = d.run("turn-end", {"prompt": "back"})
    check(l and l.get("agent.remote") == "1", "back on at the next hook run")
    del d.env["CLAUDE_CODE_BRIDGE_SESSION_ID"]
    l = d.run("turn-end", {"prompt": "off now"})
    check(l and l.get("agent.remote") == "", "Remote Control off: the next hook run removes agent.remote")


if __name__ == "__main__":
    print("=== claude-activity.py ===")
    with tempfile.TemporaryDirectory() as t:
        test_remote(t)
    with tempfile.TemporaryDirectory() as t:
        test_install(t)
    with tempfile.TemporaryDirectory() as t:
        test_actions(t)
    with tempfile.TemporaryDirectory() as t:
        test_descriptions(t)
    if failures:
        print(f"{len(failures)} claude-activity test(s) failed.")
        sys.exit(1)
    print("All claude-activity tests passed!")
