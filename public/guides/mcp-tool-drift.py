#!/usr/bin/env python3
"""mcp-tool-drift.py: notice when an MCP server changes how its tools are called.

Takes a snapshot of tools/list (names, properties, required fields, enums),
compares it with the last snapshot you saved and prints what changed.
With --grep it also searches your agent's memory files for fields that were
removed or renamed, so the old way of calling the tool doesn't stay in memory.

Python 3.9+, standard library only.

  # HTTP server (streamable HTTP)
  python3 mcp-tool-drift.py --url https://example.com/mcp --snapshot cal.json
  # stdio server
  python3 mcp-tool-drift.py --snapshot cal.json -- npx -y some-mcp-server
  # also look for removed fields in memory files
  python3 mcp-tool-drift.py --url ... --snapshot cal.json --grep CLAUDE.md --grep .agent/memory

Exit codes: 0 no change (or first snapshot), 1 something changed, 2 error.
Headers for HTTP (auth): --header "Authorization: Bearer $TOKEN".
"""
import argparse, json, os, re, subprocess, sys, urllib.request

PROTOCOL = "2025-06-18"


class HttpClient:
    def __init__(self, url, headers):
        self.url, self.headers, self.session = url, headers, None

    def _post(self, msg):
        h = {"Content-Type": "application/json",
             "Accept": "application/json, text/event-stream",
             "MCP-Protocol-Version": PROTOCOL, **self.headers}
        if self.session:
            h["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(self.url, json.dumps(msg).encode(), h, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            self.session = r.headers.get("Mcp-Session-Id") or self.session
            body = r.read().decode()
            ctype = r.headers.get("Content-Type", "")
        if "id" not in msg or not body.strip():
            return None
        if "text/event-stream" in ctype:
            for line in body.splitlines():
                if line.startswith("data:"):
                    m = json.loads(line[5:].strip())
                    if m.get("id") == msg["id"]:
                        return m
            raise RuntimeError("no response in event stream")
        return json.loads(body)

    def request(self, i, method, params):
        return self._post({"jsonrpc": "2.0", "id": i, "method": method, "params": params})

    def notify(self, method):
        self._post({"jsonrpc": "2.0", "method": method})

    def close(self):
        pass


class StdioClient:
    def __init__(self, cmd):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def _send(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def request(self, i, method, params):
        self._send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("server closed stdout")
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("id") == i and "method" not in m:
                return m

    def notify(self, method):
        self._send({"jsonrpc": "2.0", "method": method})

    def close(self):
        self.p.terminate()


def fetch_tools(client):
    r = client.request(1, "initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                          "clientInfo": {"name": "mcp-tool-drift", "version": "1"}})
    if "error" in r:
        raise RuntimeError(f"initialize: {r['error']}")
    server = r["result"].get("serverInfo", {})
    client.notify("notifications/initialized")
    tools, cursor, i = [], None, 2
    while True:
        r = client.request(i, "tools/list", {"cursor": cursor} if cursor else {})
        if "error" in r:
            raise RuntimeError(f"tools/list: {r['error']}")
        tools += r["result"].get("tools", [])
        cursor, i = r["result"].get("nextCursor"), i + 1
        if not cursor:
            return server, tools


def type_of(schema):
    """Type of a field, ignoring the "or null" that Python SDKs add to optional fields."""
    t = schema.get("type")
    if t is None:
        alts = [s.get("type") for k in ("anyOf", "oneOf") for s in schema.get(k, []) if isinstance(s, dict)]
        alts = [x for x in alts if x and x != "null"]
        t = alts[0] if len(alts) == 1 else (sorted(alts) or None)
    if isinstance(t, list):
        t = [x for x in t if x != "null"]
        t = t[0] if len(t) == 1 else sorted(t)
    return t


def walk(schema, path, out, defs):
    """Flatten a JSON Schema into {path: description} with type, enum, required."""
    if not isinstance(schema, dict):
        return
    if "$ref" in schema and schema["$ref"].startswith("#/$defs/"):
        schema = defs.get(schema["$ref"].split("/")[-1], {})
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in schema.get(key, []):
            if sub.get("type") != "null":
                walk(sub, path, out, defs)
    req = set(schema.get("required", []))
    for name, sub in (schema.get("properties") or {}).items():
        p = f"{path}.{name}" if path else name
        sub_r = defs.get(sub["$ref"].split("/")[-1], sub) if "$ref" in sub else sub
        out[p] = {"type": type_of(sub_r), "required": name in req}
        if "enum" in sub_r:
            out[p]["enum"] = sub_r["enum"]
        walk(sub_r, p, out, defs)
    if isinstance(schema.get("items"), dict):
        walk(schema["items"], path + "[]", out, defs)


def normalize(server, tools):
    snap = {"server": {"name": server.get("name"), "version": server.get("version")}, "tools": {}}
    for t in tools:
        s = t.get("inputSchema") or {}
        fields = {}
        walk(s, "", fields, s.get("$defs", {}))
        snap["tools"][t["name"]] = {"fields": fields,
                                    "closed": s.get("additionalProperties") is False}
    return snap


def diff(old, new):
    changes, removed_fields = [], set()
    ot, nt = old["tools"], new["tools"]
    for name in sorted(set(ot) - set(nt)):
        changes.append(f"- tool removed: {name}")
    for name in sorted(set(nt) - set(ot)):
        changes.append(f"+ tool added: {name}")
    for name in sorted(set(ot) & set(nt)):
        of, nf = ot[name]["fields"], nt[name]["fields"]
        for f in sorted(set(of) - set(nf)):
            changes.append(f"- {name}: field removed: {f}")
            removed_fields.add(f.split(".")[-1].rstrip("[]"))
        for f in sorted(set(nf) - set(of)):
            changes.append(f"+ {name}: field added: {f}" + (" (required)" if nf[f]["required"] else ""))
        for f in sorted(set(of) & set(nf)):
            a, b = of[f], nf[f]
            if a.get("type") != b.get("type"):
                changes.append(f"~ {name}.{f}: type {a.get('type')} -> {b.get('type')}")
            if a.get("enum") != b.get("enum"):
                changes.append(f"~ {name}.{f}: values {a.get('enum')} -> {b.get('enum')}")
                removed_fields.update(str(v) for v in (a.get("enum") or []) if v not in (b.get("enum") or []))
            if a["required"] != b["required"]:
                changes.append(f"~ {name}.{f}: required {a['required']} -> {b['required']}")
    if old["server"] != new["server"]:
        changes.append(f"~ server: {old['server']} -> {new['server']}")
    return changes, removed_fields


def grep(paths, words):
    hits = []
    pattern = re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(words)) + r")\b")
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n) for n in names]
        elif os.path.exists(p):
            files.append(p)
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for n, line in enumerate(fh, 1):
                    if pattern.search(line):
                        hits.append(f"{f}:{n}: {line.strip()[:160]}")
        except OSError:
            pass
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url")
    ap.add_argument("--header", action="append", default=[])
    ap.add_argument("--snapshot", required=True, help="JSON file with the last snapshot (created if missing)")
    ap.add_argument("--grep", action="append", default=[], help="memory file or folder to search for removed fields")
    ap.add_argument("--no-save", action="store_true", help="compare only, keep the old snapshot")
    ap.add_argument("cmd", nargs="*", help="stdio server command (after --)")
    a = ap.parse_args()
    if bool(a.url) == bool(a.cmd):
        ap.error("give either --url or a stdio command after --")
    client = HttpClient(a.url, dict(h.split(":", 1) for h in a.header)) if a.url else StdioClient(a.cmd)
    try:
        server, tools = fetch_tools(client)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    finally:
        client.close()
    new = normalize(server, tools)
    if not os.path.exists(a.snapshot):
        with open(a.snapshot, "w") as fh:
            json.dump(new, fh, indent=2, sort_keys=True)
        print(f"first snapshot: {len(new['tools'])} tools saved to {a.snapshot}")
        return 0
    with open(a.snapshot) as fh:
        old = json.load(fh)
    changes, removed = diff(old, new)
    if not changes:
        print(f"no change in {len(new['tools'])} tools")
        return 0
    print("\n".join(changes))
    if removed and a.grep:
        hits = grep(a.grep, removed)
        print(f"\nmemory still mentions removed names {sorted(removed)}: {len(hits)} line(s)")
        print("\n".join(hits))
    if not a.no_save:
        with open(a.snapshot, "w") as fh:
            json.dump(new, fh, indent=2, sort_keys=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
