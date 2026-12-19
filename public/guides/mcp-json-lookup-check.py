#!/usr/bin/env python3
"""List every MCP config file an agent started in this folder picks up, including folders above the repository.

Claude Code reads .mcp.json in the folder you start in and in every folder above it, up to the
filesystem root, past the repository root too. When two of those files define the same server name,
the nearer file wins the whole entry and the other definition never starts. Codex reads
.codex/config.toml from the folder you start in up to the repository root (trusted projects only;
outside a git repository, only the start folder's file); files above that are ignored. When two of
those Codex files define the same server name, they merge key by key: the nearer file's keys win and
the keys it leaves out, env included, come from the farther file. The Codex user config
($CODEX_HOME/config.toml, ~/.codex by default) is listed but not checked here.

  python3 mcp-json-lookup-check.py                 # from the folder where you start the agent
  python3 mcp-json-lookup-check.py --dir apps/api --json

Prints file paths and server names, never commands, URLs, arguments or env values.
Exit 0: no .mcp.json above the repository and no server name defined twice.
Exit 1: a .mcp.json above the repository root (above the start folder when there is no repository),
        or a name defined in more than one file.
Exit 2: a config file it could not parse, or a start folder that doesn't exist.
Standard library only (Python 3.11+ for tomllib).
Checked on December 19, 2026 with Claude Code 2.1.329 (claude -p) and codex-cli 0.178.0 (codex exec).
"""
import argparse, json, os, sys, tomllib


def git_root(start):
    d = start
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def walk_up(start):
    d = start
    while True:
        yield d
        parent = os.path.dirname(d)
        if parent == d:
            return
        d = parent


def names_in(path, kind):
    try:
        if kind == "claude":
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            servers = data.get("mcpServers", {}) if isinstance(data, dict) else {}
        else:
            with open(path, "rb") as f:
                data = tomllib.load(f)
            servers = data.get("mcp_servers", {})
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        raise RuntimeError(f"could not parse {path}: {type(e).__name__}") from None
    return sorted(servers) if isinstance(servers, dict) else []


def codex_home():
    return os.path.realpath(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"))


def scan(start):
    start = os.path.realpath(start)  # Claude Code follows the resolved path, not the symlink you cd'd through
    if not os.path.isdir(start):
        raise RuntimeError(f"{start}: not a folder")
    root = git_root(start)
    boundary = root or start  # outside a repository, everything above the start folder counts as above
    home = codex_home()
    user_cfg = os.path.join(home, "config.toml")
    out = {"start": start, "repo_root": root, "claude": [], "codex": [],
           "codex_user_config": user_cfg if os.path.isfile(user_cfg) else None}
    inside = True
    for d in walk_up(start):
        for kind, rel in (("claude", ".mcp.json"), ("codex", os.path.join(".codex", "config.toml"))):
            p = os.path.join(d, rel)
            if kind == "codex" and os.path.realpath(os.path.join(d, ".codex")) == home:
                continue  # the user config, loaded everywhere: not a project file
            if os.path.isfile(p):
                out[kind].append({"file": p, "inside_repo": inside, "servers": names_in(p, kind)})
        if d == boundary:
            inside = False
    return out


def report(res):
    problems = []
    above = "the repository" if res["repo_root"] else "the start folder (no repository)"
    for kind in ("claude", "codex"):
        files = res[kind]
        if kind == "codex":
            files = [f for f in files if f["inside_repo"]]
        seen = {}
        for f in files:  # nearest first
            for n in f["servers"]:
                seen.setdefault(n, []).append(f["file"])
        res[kind + "_starts"] = {n: fs[0] for n, fs in seen.items()}
        res[kind + "_shadowed"] = {n: fs[1:] for n, fs in seen.items() if len(fs) > 1}
        for n, fs in res[kind + "_shadowed"].items():
            if kind == "claude":
                problems.append(f"claude: server '{n}' is defined in {len(fs) + 1} files; only the nearest starts")
            else:
                problems.append(f"codex: server '{n}' is defined in {len(fs) + 1} files; they merge key by key, "
                                "and keys the nearest leaves out (env included) come from the others")
        if kind == "claude":
            for f in res["claude"]:
                if not f["inside_repo"] and f["servers"]:
                    problems.append(f"claude: {f['file']} is above {above} and defines {', '.join(f['servers'])}")
    res["problems"] = problems
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=".", help="folder where the agent starts (default: current folder)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        res = report(scan(a.dir))
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(res, indent=2))
        return 1 if res["problems"] else 0
    root = res["repo_root"]
    print(f"start folder: {res['start']}")
    print(f"repository root: {root or '(none found)'}")
    for kind, label in (("claude", "Claude Code (.mcp.json, every folder up to /)"),
                        ("codex", "Codex (.codex/config.toml, up to the repository root)" if root
                         else "Codex (.codex/config.toml, start folder only: no repository)")):
        print(f"\n{label}")
        if not res[kind]:
            print("  no files")
        for f in res[kind]:
            if root:
                where = "inside the repository" if f["inside_repo"] else "ABOVE the repository"
            else:
                where = "start folder" if f["inside_repo"] else "ABOVE the start folder"
            if kind == "codex" and not f["inside_repo"]:
                where += ", ignored by codex"
            names = ", ".join(f["servers"]) or "(no servers)"
            print(f"  {f['file']}  [{where}]  {names}")
        for n, fs in res[kind + "_shadowed"].items():
            if kind == "claude":
                print(f"  ! '{n}' starts from {res[kind + '_starts'][n]}; never starts from: {', '.join(fs)}")
            else:
                print(f"  ! '{n}' merges key by key; nearest wins: {res[kind + '_starts'][n]}; fills the gaps: {', '.join(fs)}")
        if kind == "codex" and res["codex_user_config"]:
            print(f"  user config, loaded in every project (not checked here): {res['codex_user_config']}")
    if res["problems"]:
        print("\nproblems:")
        for p in res["problems"]:
            print(f"  - {p}")
        return 1
    where = "the repository" if root else "the start folder"
    print(f"\nok: every server comes from inside {where} and no name is defined twice")
    return 0


if __name__ == "__main__":
    sys.exit(main())
