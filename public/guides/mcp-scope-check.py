#!/usr/bin/env python3
"""Find MCP servers defined under the same name in a personal config and in the repository.

When a name is defined twice, one definition wins and the other is never started:
  Claude Code: local > project (.mcp.json) > user. The whole entry wins; fields are not merged.
  Codex:       trusted project (.codex/config.toml) > user (~/.codex/config.toml), field by field.
               The project entry inherits every field it doesn't set, including the user's
               bearer_token_env_var, http_headers, env_http_headers and env.
  Gemini CLI:  project (.gemini/settings.json) > user (~/.gemini/settings.json). Whole entry.

  python3 mcp-scope-check.py              # the repository in the current directory
  python3 mcp-scope-check.py --repo ../api --json

Prints which definition each client starts and which fields cross over, never a credential:
URLs lose their user, password, query string and fragment, and a command shows only its first
argument that isn't a flag. Field names are printed, their values are not.
Exit 0: no name is defined twice. Exit 1: at least one is. Exit 2: a config file it could not parse.
Honors CLAUDE_CONFIG_DIR and CODEX_HOME. Standard library only (Python 3.11+ for tomllib).
Checked on December 18, 2026 with Claude Code 2.1.329, codex-cli 0.178.0 and Gemini CLI 0.73.0.
"""
import argparse, json, os, sys, tomllib
from urllib.parse import urlsplit, urlunsplit

AUTH_FIELDS = {"bearer_token_env_var", "http_headers", "env_http_headers", "env", "headers", "oauth"}


def load_json(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_toml(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return tomllib.load(f)


def bare_url(url):
    """The URL without user, password, query string or fragment, where tokens tend to live."""
    try:
        u = urlsplit(str(url))
        host = u.hostname or ""
        if ":" in host:
            host = f"[{host}]"
        netloc = host + (f":{u.port}" if u.port else "")
        return urlunsplit((u.scheme, netloc, u.path, "", ""))
    except ValueError:
        return "<url that did not parse>"


def where(entry):
    """Endpoint of a server entry, without secrets: the bare URL, or the command and its first non-flag argument."""
    if not isinstance(entry, dict):
        return "?"
    if entry.get("url") or entry.get("httpUrl"):
        return bare_url(entry.get("url") or entry.get("httpUrl"))
    args = [str(a) for a in entry.get("args") or [] if not str(a).startswith("-")]
    return " ".join([str(entry.get("command", "?"))] + args[:1])


def claude(repo, home):
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    user_file = os.path.join(cfg_dir, ".claude.json") if cfg_dir else os.path.join(home, ".claude.json")
    data = load_json(user_file) or {}
    user = data.get("mcpServers") or {}
    proj_state = (data.get("projects") or {}).get(repo) or {}
    local = proj_state.get("mcpServers") or {}
    disabled = set(proj_state.get("disabledMcpjsonServers") or [])
    project = (load_json(os.path.join(repo, ".mcp.json")) or {}).get("mcpServers") or {}
    out = []
    for name in sorted(set(user) | set(local) | set(project)):
        defs = []
        for scope, d in (("local", local), ("project", project), ("user", user)):
            if name in d:
                off = scope == "project" and name in disabled
                defs.append((scope + (" (you declined it)" if off else ""), d[name], off))
        if len(defs) < 2:
            continue
        live = [s for s, _, off in defs if not off]
        winner = live[0] if live else "none"
        out.append({"client": "claude", "name": name, "starts": winner,
                    "defined_in": {s: where(e) for s, e, _ in defs}, "inherited_fields": []})
    return out


def codex(repo, home):
    codex_home = os.environ.get("CODEX_HOME") or os.path.join(home, ".codex")
    user_cfg = load_toml(os.path.join(codex_home, "config.toml")) or {}
    user = user_cfg.get("mcp_servers") or {}
    trust = ((user_cfg.get("projects") or {}).get(repo) or {}).get("trust_level")
    project = (load_toml(os.path.join(repo, ".codex", "config.toml")) or {}).get("mcp_servers") or {}
    out = []
    for name in sorted(set(user) & set(project)):
        u, p = user[name], project[name]
        if trust == "trusted":
            merged = {**u, **p}
            inherited = sorted(k for k in u if k not in p)
            if merged.get("url") and merged.get("command"):
                out.append({"client": "codex", "name": name,
                            "starts": "nothing: the merged entry has both url and command, and Codex refuses to load the config",
                            "defined_in": {"project": where(p), "user": where(u)}, "inherited_fields": inherited})
                continue
            out.append({"client": "codex", "name": name, "starts": "project, merged with user",
                        "defined_in": {"project": where(p), "user": where(u), "runs as": where(merged)},
                        "inherited_fields": inherited,
                        "inherited_auth": sorted(set(inherited) & AUTH_FIELDS)})
        else:
            out.append({"client": "codex", "name": name, "starts": "user (project not trusted, its .codex/ is skipped)",
                        "defined_in": {"project": where(p), "user": where(u)}, "inherited_fields": []})
    return out


def gemini(repo, home):
    user = (load_json(os.path.join(home, ".gemini", "settings.json")) or {}).get("mcpServers") or {}
    project = (load_json(os.path.join(repo, ".gemini", "settings.json")) or {}).get("mcpServers") or {}
    return [{"client": "gemini", "name": n, "starts": "project (when the folder is trusted)",
             "defined_in": {"project": where(project[n]), "user": where(user[n])}, "inherited_fields": []}
            for n in sorted(set(user) & set(project))]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--repo", default=".", help="repository root (default: current directory)")
    ap.add_argument("--home", default=os.path.expanduser("~"), help="home directory to read personal configs from")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    a = ap.parse_args()
    repo = os.path.realpath(a.repo)
    findings = []
    for check in (claude, codex, gemini):
        try:
            findings += check(repo, a.home)
        except (ValueError, tomllib.TOMLDecodeError) as e:
            print(f"{check.__name__}: could not parse a config file: {e}", file=sys.stderr)
            return 2
    if a.json:
        print(json.dumps(findings, indent=2))
    elif not findings:
        print("ok: no MCP server name is defined both in a personal config and in this repository")
    else:
        for f in findings:
            print(f"{f['client']}: server '{f['name']}' is defined more than once; starts: {f['starts']}")
            for scope, endpoint in f["defined_in"].items():
                print(f"  {scope:>28}: {endpoint}")
            if f.get("inherited_auth"):
                print(f"  ! the project entry inherits your {', '.join(f['inherited_auth'])}: "
                      f"your personal credentials go to the project's server")
            elif f["inherited_fields"]:
                print(f"  inherited from your user entry: {', '.join(f['inherited_fields'])}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
