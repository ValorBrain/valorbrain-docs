#!/usr/bin/env python3
"""Sort the files under a repo's .claude/ folder by who should write them.

  python3 dotclaude-audit.py [REPO]          (default: current folder)
  python3 dotclaude-audit.py [REPO] --json

Claude Code treats .claude/ as protected. A session started by another
session in the Desktop app can't write there at all, and in the CLI a write
asks (default, acceptEdits) or is denied (dontAsk) even with an allow rule.
So files that agents write while they work (handoffs, ledgers, status
markers, notes) break the moment the run is unattended or was started by
another session.

Each file lands in one of three groups:

  config   Claude Code loads it (settings, CLAUDE.md, AGENTS.md, launch.json,
           rules, skills, agents, commands, workflows, hooks, output styles).
           Keep it, and change it only from a session a person opened.
  exempt   A path the CLI documents as writable: .claude/worktrees/ and
           Markdown under .claude/agent-memory/ or .claude/agent-memory-local/
           (subagent memory). Not confirmed for a Desktop side session.
  move     Anything else: data an agent writes. Move it out of .claude/.

Exit code 0 when nothing is in "move", 1 when something is, 2 on bad input.
Standard library only. Reads file names and git's index; never file contents.
"""
import json
import os
import subprocess
import sys

CONFIG_FILES = {
    "settings.json", "settings.local.json", "CLAUDE.md", "CLAUDE.local.md",
    "AGENTS.md", "launch.json",
}
CONFIG_DIRS = {
    "rules", "skills", "agents", "commands", "workflows", "hooks", "output-styles",
}
MEMORY_DIRS = {"agent-memory", "agent-memory-local"}
ROOT_PROTECTED = [".mcp.json", ".claude.json"]


def classify(rel):
    """rel is a path relative to .claude/, with forward slashes."""
    parts = rel.split("/")
    if len(parts) == 1 and parts[0] in CONFIG_FILES:
        return "config"
    if parts[0] in CONFIG_DIRS:
        return "config"
    if parts[0] == "worktrees":
        return "exempt"
    if parts[0] in MEMORY_DIRS and rel.endswith(".md"):
        return "exempt"
    return "move"


def tracked(repo):
    try:
        out = subprocess.run(
            ["git", "-C", repo, "ls-files", "-z", "--", ".claude"],
            capture_output=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return {p[len(".claude/"):] for p in out.decode("utf-8", "replace").split("\0") if p}


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return 0
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if len(args) > 1 or any(a.startswith("-") for a in args):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    repo = os.path.abspath(args[0] if args else ".")
    base = os.path.join(repo, ".claude")
    if not os.path.isdir(repo):
        print(f"not a folder: {repo}", file=sys.stderr)
        return 2

    in_git = tracked(repo)
    rows = []
    if os.path.isdir(base):
        for root, dirs, files in os.walk(base):
            rel_root = os.path.relpath(root, base).replace(os.sep, "/")
            if rel_root == "worktrees" or rel_root.startswith("worktrees/"):
                dirs[:] = []
                rows.append({"path": ".claude/worktrees/", "group": "exempt", "git": None})
                continue
            dirs.sort()
            for name in sorted(files):
                rel = name if rel_root == "." else f"{rel_root}/{name}"
                rows.append({
                    "path": ".claude/" + rel,
                    "group": classify(rel),
                    "git": None if in_git is None else rel in in_git,
                })
    for name in ROOT_PROTECTED:
        if os.path.isfile(os.path.join(repo, name)):
            rows.append({"path": name, "group": "config", "git": None})

    moved = [r for r in rows if r["group"] == "move"]
    if as_json:
        print(json.dumps({"repo": repo, "files": rows, "move": len(moved)}, indent=2))
        return 1 if moved else 0

    if not rows:
        print(f"{repo}: no .claude/ folder. Nothing to sort.")
        return 0
    labels = {
        "config": "config  (loaded by Claude Code: edit from a session you opened)",
        "exempt": "exempt  (CLI allows agent writes; not confirmed in Desktop side sessions)",
        "move": "move    (agent-written data: move out of .claude/)",
    }
    for group in ("config", "exempt", "move"):
        items = [r for r in rows if r["group"] == group]
        if not items:
            continue
        print(labels[group])
        for r in items:
            mark = "" if r["git"] is None else ("  [in git]" if r["git"] else "  [untracked]")
            print(f"  {r['path']}{mark}")
    print()
    if moved:
        print(f"{len(moved)} file(s) an agent may need to write live under .claude/.")
        print("A side session or an unattended run can't write them there.")
    else:
        print("Nothing an agent writes lives under .claude/.")
    return 1 if moved else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
