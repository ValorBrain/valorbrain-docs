#!/usr/bin/env python3
"""What an agent reads of an MCP server's instructions and tool descriptions.

  python3 mcp-text-limits.py --rule "memory_search" -- npx -y your-mcp-server
  python3 mcp-text-limits.py --url https://mcp.example.com/mcp --bearer-env MCP_TOKEN

Calls initialize and tools/list, never a tool. Limits measured on Claude Code
2.1.329 and codex-cli 0.178.0 (December 22, 2026). Standard library only.
Exit: 0 nothing is cut and both clients show the main session the rule upfront,
1 something is lost, 2 no usable answer. A Claude Code subagent starts without the
instructions whatever the exit code.
"""
import argparse, json, os, queue, subprocess, sys, threading, time, urllib.error, urllib.request

CLAUDE = 4096          # UTF-16 units: instructions, and a description loaded upfront
CLAUDE_SEARCH = 16384  # UTF-16 units: a description loaded through tool search
CODEX_LINE = 250       # characters of the first line, in the deferred list


class Failed(Exception):
    pass


def units(s):
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def first_units(s, n):
    return s.encode("utf-16-le", "surrogatepass")[: n * 2].decode("utf-16-le", "ignore")


def codex_preview(s):
    line = s.strip().split("\n")[0].strip()
    return line if len(line) <= CODEX_LINE else line[: CODEX_LINE - 3] + "..."


def clean(s):
    # Server text goes to a terminal or a CI log: no control characters.
    return "".join(c if c.isprintable() else "?" for c in str(s))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Following a redirect would send the token to another address.
    def redirect_request(self, *a, **k):
        return None


class Stdio:
    def __init__(self, cmd, timeout):
        self.timeout, self.q = timeout, queue.Queue()
        try:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError as e:
            raise Failed(f"could not start the server: {e.strerror}")
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            try:
                self.q.put(json.loads(line))
            except ValueError:
                pass
        self.q.put(None)

    def send(self, msg):
        try:
            self.p.stdin.write((json.dumps(msg) + "\n").encode())
            self.p.stdin.flush()
        except OSError:
            raise Failed("the server closed its input")
        end = time.monotonic() + self.timeout
        while "id" in msg:
            try:
                r = self.q.get(timeout=max(0, end - time.monotonic()))
            except queue.Empty:
                raise Failed(f"no answer to {msg['method']} in {self.timeout} s")
            if r is None:
                raise Failed(f"the server exited before answering {msg['method']}")
            if isinstance(r, dict) and r.get("id") == msg["id"] and "method" not in r:
                return r

    def close(self):
        self.p.kill()


class Http:
    def __init__(self, url, token, timeout):
        self.url, self.timeout = url, timeout
        self.open = urllib.request.build_opener(NoRedirect).open
        self.h = {"content-type": "application/json", "accept": "application/json, text/event-stream"}
        if token:
            self.h["authorization"] = "Bearer " + token

    def send(self, msg):
        req = urllib.request.Request(self.url, json.dumps(msg).encode(), self.h)
        end = time.monotonic() + self.timeout
        try:
            with self.open(req, timeout=self.timeout) as r:
                if r.headers.get("mcp-session-id"):
                    self.h["mcp-session-id"] = r.headers["mcp-session-id"]
                if "id" not in msg:
                    return None
                if "event-stream" not in r.headers.get("content-type", ""):
                    return json.loads(r.read())
                data = []
                for raw in r:
                    if time.monotonic() > end:
                        raise Failed(f"no answer to {msg['method']} in {self.timeout} s")
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("data:"):
                        data.append(line[5:].lstrip())
                    elif not line and data:
                        m = json.loads("\n".join(data))
                        data = []
                        if isinstance(m, dict) and m.get("id") == msg["id"] and "method" not in m:
                            return m
        except urllib.error.HTTPError as e:
            to = e.headers.get("location") if 300 <= e.code < 400 else None
            raise Failed(f"HTTP {e.code} on {msg['method']}" + (f", redirects to {clean(to)}: pass the final URL" if to else ""))
        except (OSError, ValueError) as e:
            raise Failed(f"{type(e).__name__} on {msg['method']}")
        raise Failed(f"no answer to {msg['method']}")

    def close(self):
        pass


def ask(conn, i, method, params):
    r = conn.send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
    if isinstance(r, dict) and isinstance(r.get("error"), dict):
        raise Failed(f"{method}: {clean(r['error'].get('message', 'error'))}")
    if not isinstance(r, dict) or not isinstance(r.get("result"), dict):
        raise Failed(f"the answer to {method} is not a JSON-RPC result")
    return r["result"]


def main():
    a = argparse.ArgumentParser(description="What an agent reads of an MCP server's instructions and descriptions.")
    a.add_argument("--url")
    a.add_argument("--bearer-env", metavar="VAR", help="environment variable that holds the token")
    a.add_argument("--rule", help="text of the rule the agent must read, exact match")
    a.add_argument("--timeout", type=float, default=30)
    a.add_argument("--json", action="store_true")
    a.add_argument("cmd", nargs="*", help="stdio command, after --")
    o = a.parse_args()
    if bool(o.url) == bool(o.cmd):
        a.error("pass --url or a command after --")
    token = os.environ.get(o.bearer_env) if o.bearer_env else None
    if o.bearer_env and not token:
        a.error(f"{o.bearer_env} is not set")

    conn = None
    try:
        conn = Http(o.url, token, o.timeout) if o.url else Stdio(o.cmd, o.timeout)
        init = ask(conn, 1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                           "clientInfo": {"name": "mcp-text-limits", "version": "1.0"}})
        if o.url:
            conn.h["mcp-protocol-version"] = init.get("protocolVersion", "2025-06-18")
        conn.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools, cursor, i = [], None, 2
        while "tools" in (init.get("capabilities") or {}):
            page = ask(conn, i, "tools/list", {"cursor": cursor} if cursor else {})
            tools += page.get("tools", [])
            cursor, i = page.get("nextCursor"), i + 1
            if not cursor or i > 100:
                break
    except Failed as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    finally:
        if conn:
            conn.close()

    text = init.get("instructions") or ""
    preview, kept = codex_preview(text), first_units(text, CLAUDE)
    size = units(text)
    long_tools = [(t["name"], units(t.get("description") or "")) for t in tools
                  if units(t.get("description") or "") > CLAUDE]
    problems = []
    if not text:
        problems.append("the server sends no instructions")
    if size > CLAUDE:
        problems.append(f"Claude Code drops the last {size - CLAUDE} of {size} characters of the instructions")
    for name, n in long_tools:
        problems.append(f"description of {clean(name)}: {n} characters, cut at {CLAUDE} when it loads upfront"
                        + (f" and at {CLAUDE_SEARCH} through tool search" if n > CLAUDE_SEARCH else ""))
    if o.rule and text:
        if o.rule not in text:
            problems.append("the rule is not in the instructions")
        else:
            if o.rule not in kept:
                problems.append("the rule is past Claude Code's cut")
            if o.rule not in preview:
                problems.append("the rule is not in what Codex lists upfront")

    if o.json:
        print(json.dumps({"instructions": size, "codex_preview": preview, "tools": len(tools),
                          "long_descriptions": dict(long_tools), "problems": problems}, ensure_ascii=False, indent=2))
    else:
        print(f"instructions: {size} characters (UTF-16), {len(text.splitlines())} lines")
        main_view = "nothing" if not size else "whole" if size <= CLAUDE else f"first {CLAUDE}"
        print(f"  Claude Code, main session: {main_view}")
        if size:
            print("  Claude Code, subagent: nothing until its first tool call returns")
            print(f"  Codex, before it searches for a tool: {json.dumps(preview, ensure_ascii=False)}")
        longest = max((units(t.get("description") or "") for t in tools), default=0)
        print(f"tools: {len(tools)}, longest description {longest} characters")
        print("problems:" if problems else "problems: none")
        for p in problems:
            print("  - " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
