#!/usr/bin/env python3
"""Report Claude Code's running shell commands and sub-agents to its Herdr desk.

Writes the same terminal labels Pixel HQ's Hermes plugin writes, so the office shows
runners and LEDs for shell commands and interns for sub-agents:
  agent.jobs          Bash commands in flight
  agent.jobs_started  their start times (ms since epoch, oldest first), so Pixel HQ can
                      turn a job amber after a minute without this hook running again
  agent.threads       sub-agents running
  agent.thread_types  their types (Claude Code's agent_type), oldest first, comma-joined
  agent.skill         the skill the session loaded last (Skill tool or a typed /skill),
                      until the session starts again, resumes, is cleared or ends
  agent.skill_desc    that skill's SKILL.md description, one line, at most DESC_MAX chars
  agent.remote        "1" while the session has Remote Control on (Claude Code sets
                      CLAUDE_CODE_BRIDGE_SESSION_ID for hooks then); read on every hook
                      run, so it catches up at the next one; removed when the session ends

Usage (from Claude Code hooks, JSON on stdin):
  claude-activity.py job-start | job-end | sub-start | sub-end | skill-set | turn-end | reset
Does nothing outside a Herdr terminal (no HC_TERMINAL_ID) and never fails the hook.

Setup (merges into ~/.claude/settings.json, keeps your other hooks, backs it up first):
  python3 claude-activity.py install      add the hooks (safe to run again)
  python3 claude-activity.py uninstall    remove only the hooks this script added
"""
import fcntl
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

STALE_JOB_MS = 2 * 3600 * 1000       # a command missing its end event is dropped after 2h
STALE_SUB_MS = 6 * 3600 * 1000       # a sub-agent missing its stop event after 6h
MAX_STARTED = 20
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}")
DESC_MAX = 160


def clean(value: object) -> str:
    """A skill or agent type as a label value: a plain name, or empty."""
    m = NAME_RE.fullmatch(str(value or "").strip())
    return m.group(0) if m else ""


def skill_file(skill: str, cwd: object) -> str:
    """The SKILL.md of a skill: the project's or the user's .claude/skills/<name>/, or an
    installed plugin's skills/<name>/ (the plugin the name is namespaced with first, newest
    first, deleted plugins in .trash skipped). Empty when none is found."""
    plugin, _, base = skill.rpartition(":")
    if not base or base in (".", "..") or "/" in base:
        return ""
    local = [os.path.join(str(cwd), ".claude", "skills", base, "SKILL.md")] if cwd else []
    local.append(os.path.expanduser(f"~/.claude/skills/{base}/SKILL.md"))
    local = [p for p in local if os.path.isfile(p)]
    found = [p for p in glob.glob(os.path.expanduser(f"~/.claude/plugins/**/skills/{glob.escape(base)}/SKILL.md"), recursive=True)
             if "/.trash/" not in p]
    owner = plugin.split(":")[0]

    def rank(p: str):
        parts = p.split(os.sep)[:-3]  # the folders above skills/<name>/SKILL.md: the plugin's own
        mine = bool(owner) and any(x == owner or x.startswith(owner + "~") for x in parts)
        try:
            age = -os.path.getmtime(p)
        except OSError:
            age = 0
        return (0 if mine else 1, age)

    plugins = sorted(found, key=rank)
    ordered = plugins + local if plugin else local + plugins
    return ordered[0] if ordered else ""


def skill_description(path: str) -> str:
    """The frontmatter `description:` of a SKILL.md on one line, cut to DESC_MAX chars."""
    if not path:
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            head = fh.read(16384).splitlines()
    except OSError:
        return ""
    if not head or head[0].strip() != "---":
        return ""
    lines = []
    for line in head[1:]:
        if line.strip() == "---":
            break
        lines.append(line)
    text = ""
    for i, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line[len("description:"):].strip()
        if value in ("|", ">", "|-", ">-", "|+", ">+"):  # a block: the indented lines after it
            block = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                block.append(nxt.strip())
            text = " ".join(block)
        elif value.startswith('"') and value.endswith('"') and len(value) > 1:
            try:
                text = json.loads(value)
            except ValueError:
                text = value[1:-1]
        elif value.startswith("'") and value.endswith("'") and len(value) > 1:
            text = value[1:-1].replace("''", "'")
        else:
            text = value
        break
    text = " ".join(str(text).split())
    if len(text) > DESC_MAX:
        cut = text[:DESC_MAX - 1]
        space = cut.rfind(" ")
        text = (cut[:space] if space >= DESC_MAX * 3 // 4 else cut).rstrip(" ,.;:") + "…"
    return text


def typed_skill(prompt: object, cwd: object) -> str:
    """The skill a typed `/name args` prompt loads, or empty. Built-in commands (/clear,
    /compact, ...) are not skills: a name counts when it is a plugin's (`plugin:skill`)
    or has a SKILL.md in the project's or the user's `.claude/skills/`."""
    text = str(prompt or "").lstrip()
    if not text.startswith("/"):
        return ""
    name = clean(text[1:].split(None, 1)[0] if len(text) > 1 else "")
    if not name or "/" in name:
        return ""
    if ":" in name:
        return name
    roots = [os.path.join(str(cwd), ".claude", "skills")] if cwd else []
    roots.append(os.path.expanduser("~/.claude/skills"))
    return name if any(os.path.isfile(os.path.join(r, name, "SKILL.md")) for r in roots) else ""


HOOKS = [  # (event, matcher, action)
    ("PreToolUse", "Bash", "job-start"),
    ("PreToolUse", "Skill", "skill-set"),
    ("PostToolUse", "Bash", "job-end"),
    ("PostToolUseFailure", "Bash", "job-end"),
    ("SubagentStart", None, "sub-start"),
    ("SubagentStop", None, "sub-end"),
    ("UserPromptSubmit", None, "turn-end"),
    ("Stop", None, "turn-end"),
    ("SessionStart", "^(startup|resume|clear)$", "reset"),
    ("SessionEnd", None, "reset"),
]


def setup(remove: bool) -> None:
    path = os.path.expanduser("~/.claude/settings.json")
    try:
        with open(path) as fh:
            cfg = json.load(fh)
    except FileNotFoundError:
        cfg = {}
    if not isinstance(cfg, dict):
        sys.exit(f"{path} is not a JSON object; left untouched")
    if os.path.exists(path) and not os.path.exists(path + ".pixel-hq.bak"):
        shutil.copy2(path, path + ".pixel-hq.bak")  # keeps the very first original
    me = os.path.abspath(__file__)
    mark = "claude-activity.py"
    hooks = cfg.setdefault("hooks", {})
    # Drop our earlier entries from every event first (also makes install idempotent and
    # cleans events this list no longer has), then add one group per row: an event may
    # have several rows, so stripping per row would delete the row added just before.
    for event in list(hooks):
        groups = hooks[event] if isinstance(hooks[event], list) else []
        for g in groups:
            g["hooks"] = [h for h in g.get("hooks", []) if mark not in h.get("command", "")]
        groups[:] = [g for g in groups if g.get("hooks")]
        if not groups:
            del hooks[event]
    if not remove:
        for event, matcher, action in HOOKS:
            group = {"hooks": [{"type": "command", "command": f'python3 -I "{me}" {action}'}]}
            if matcher:
                group["matcher"] = matcher
            hooks.setdefault(event, []).append(group)
    if not hooks:
        del cfg["hooks"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(cfg, fh, indent=2)
        fh.write("\n")
    print(("Removed" if remove else "Installed") + f" Pixel HQ hooks in {path} (backup: {path}.pixel-hq.bak)")


def main() -> None:
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action in ("install", "uninstall"):
        return setup(action == "uninstall")
    term = os.environ.get("HC_TERMINAL_ID", "")
    if not action or not term or not term.replace("-", "").isalnum():
        return
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    hc = shutil.which("hc") or os.path.expanduser("~/.local/bin/hc")
    if not os.path.exists(hc):
        return

    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
    folder = os.path.join(base, "hc-desk-activity")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, f"{term}.json")
    now = int(time.time() * 1000)

    with open(path, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        try:
            state = json.loads(fh.read() or "{}")
        except Exception:
            state = {}
        jobs = state.get("jobs", {})
        subs = state.get("subs", {})
        types = state.get("types", {})  # agent_id -> agent_type, beside subs (which keeps start times)
        skill = state.get("skill", "")
        desc = state.get("skill_desc", "")
        last = state.get("last")

        tool_id = str(payload.get("tool_use_id") or "")
        agent_id = str(payload.get("agent_id") or "")
        if action == "job-start" and tool_id:
            jobs[tool_id] = now
        elif action == "job-end" and tool_id:
            jobs.pop(tool_id, None)
        elif action == "sub-start":
            key = agent_id or f"anon-{now}"
            subs[key] = now
            kind = clean(payload.get("agent_type"))
            if kind:
                types[key] = kind
        elif action == "sub-end":
            if agent_id and agent_id in subs:
                subs.pop(agent_id)
            elif subs:  # no id given: retire the oldest
                subs.pop(min(subs, key=subs.get))
        elif action == "skill-set":
            loaded = clean((payload.get("tool_input") or {}).get("skill"))
            if loaded:
                skill, desc = loaded, skill_description(skill_file(loaded, payload.get("cwd")))
        elif action == "turn-end":
            jobs = {}  # foreground commands are all over when a turn ends; sub-agents may run on
            loaded = typed_skill(payload.get("prompt"), payload.get("cwd"))
            if loaded:
                skill, desc = loaded, skill_description(skill_file(loaded, payload.get("cwd")))
        elif action == "reset":
            jobs, subs, types, skill, desc = {}, {}, {}, "", ""

        # Remote Control: Claude Code sets this for hooks while a connection is active.
        remote = bool(os.environ.get("CLAUDE_CODE_BRIDGE_SESSION_ID")) and payload.get("hook_event_name") != "SessionEnd"

        jobs = {k: v for k, v in jobs.items() if now - v < STALE_JOB_MS}
        subs = {k: v for k, v in subs.items() if now - v < STALE_SUB_MS}
        types = {k: v for k, v in types.items() if k in subs}
        started = sorted(jobs.values())[:MAX_STARTED]
        labels = {
            "agent.jobs": str(len(jobs)),
            "agent.jobs_started": ",".join(str(s) for s in started),
            "agent.threads": str(len(subs)),
            # positional (empty for an untyped one) so Pixel HQ can tag intern i with type i
            "agent.thread_types": ",".join(types.get(k, "") for k in sorted(subs, key=subs.get)) if types else "",
            "agent.skill": skill,
            "agent.skill_desc": desc,
            "agent.remote": "1" if remote else "",
        }
        if labels != last:
            try:
                # fire and forget: the hook must not wait on Herdr (a later event fixes any lost label)
                subprocess.Popen([hc, "label", term, *(f"{k}={v}" for k, v in labels.items())],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                last = labels
            except Exception:
                pass

        fh.seek(0)
        fh.truncate()
        fh.write(json.dumps({"jobs": jobs, "subs": subs, "types": types, "skill": skill, "skill_desc": desc, "last": last}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
