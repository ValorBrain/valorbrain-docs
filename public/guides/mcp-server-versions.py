#!/usr/bin/env python3
"""Print the version each stdio MCP server in .mcp.json reports on this machine.

Runs every stdio server the way the client would (same command, args, env),
sends initialize + tools/list, and prints serverInfo.version plus a short hash
of the tool list. Remote (http/sse) servers are listed but not contacted.
Usage: python3 mcp-server-versions.py [path/to/.mcp.json] [--json] [--expect NAME=VERSION ...]
Stdlib only. Exit 0 = every stdio server answered (and matched --expect);
1 = a server did not answer, or a NAME in --expect is not in the file;
2 = a server answered with another version.
"""
import collections, hashlib, json, os, re, subprocess, sys, threading, time

VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")

def expand(v):
    # ${VAR} and ${VAR:-default}, the two forms Claude Code expands in .mcp.json
    if not isinstance(v, str):
        return v
    return VAR.sub(lambda m: os.environ.get(m.group(1), m.group(2) if m.group(2) is not None else m.group(0)), v)

def probe(name, cfg, timeout=60):
    cmd = [expand(cfg["command"])] + [expand(a) for a in cfg.get("args", [])]
    env = dict(os.environ, **{k: expand(v) for k, v in (cfg.get("env") or {}).items()})
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env)
    except OSError as e:
        return {"server": name, "error": f"cannot start: {e}"}
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "mcp-server-versions", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    out, err = {}, collections.deque(maxlen=300)
    def reader():
        for line in p.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if isinstance(m, dict) and m.get("id") in (1, 2):
                out[m["id"]] = m
            if 1 in out and 2 in out:
                return
    def drain():
        # read stderr as it comes: a server that logs more than the pipe holds would block otherwise
        for chunk in iter(lambda: p.stderr.read(4096), ""):
            err.extend(chunk)
    t = threading.Thread(target=reader, daemon=True); t.start()
    threading.Thread(target=drain, daemon=True).start()
    deadline = time.monotonic() + timeout
    def wait_for(key):
        while key not in out and t.is_alive() and time.monotonic() < deadline:
            t.join(0.1)
    try:
        p.stdin.write(json.dumps(msgs[0]) + "\n"); p.stdin.flush()
        wait_for(1)
        if 1 in out:
            p.stdin.write(json.dumps(msgs[1]) + "\n" + json.dumps(msgs[2]) + "\n"); p.stdin.flush()
            wait_for(2)
    except OSError:
        pass
    try:
        p.stdin.close()  # stdio servers exit on EOF; npx and its child go with them
        p.wait(2)
    except Exception:
        p.kill()
    if 1 not in out:
        return {"server": name, "error": "no initialize answer", "stderr": "".join(err)}
    info = out[1].get("result", {}).get("serverInfo", {})
    tools = out.get(2, {}).get("result", {}).get("tools", [])
    digest = hashlib.sha256(json.dumps(tools, sort_keys=True).encode()).hexdigest()[:12]
    return {"server": name, "command": " ".join(cmd), "name": info.get("name"),
            "version": info.get("version"), "tools": [x["name"] for x in tools], "tools_sha": digest}

def main():
    argv, expect, args = sys.argv[1:], {}, []
    i = 0
    while i < len(argv):
        if argv[i] == "--expect" and i + 1 < len(argv):
            k, _, v = argv[i + 1].partition("="); expect[k] = v; i += 2; continue
        if not argv[i].startswith("--"):
            args.append(argv[i])
        i += 1
    path = args[0] if args else ".mcp.json"
    with open(path) as f:
        servers = json.load(f).get("mcpServers", {})
    rows, bad = [], 0
    for name, cfg in servers.items():
        if cfg.get("type") in ("http", "sse") or "url" in cfg:
            rows.append({"server": name, "remote": cfg.get("url"), "version": "one version for everyone (remote)"})
            continue
        r = probe(name, cfg); rows.append(r); bad += "error" in r
        if name in expect and "error" not in r and r["version"] != expect[name]:
            r["mismatch"] = f"expected {expect[name]}"
    for name in expect:
        if name not in servers:  # a typo in --expect must not pass in CI
            rows.append({"server": name, "error": f"not in {path}"}); bad += 1
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            if "error" in r:
                print(f"{r['server']}: ERROR {r['error']}")
            elif "remote" in r:
                print(f"{r['server']}: remote {r['remote']}")
            else:
                flag = f"  MISMATCH ({r['mismatch']})" if "mismatch" in r else ""
                print(f"{r['server']}: {r['name']} {r['version']}  tools={','.join(r['tools'])}  sha={r['tools_sha']}{flag}")
    if bad:
        sys.exit(1)
    sys.exit(2 if any("mismatch" in r for r in rows) else 0)

if __name__ == "__main__":
    main()
