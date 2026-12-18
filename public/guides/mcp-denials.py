#!/usr/bin/env python3
"""Fail a headless agent run whose MCP tool calls were denied or cancelled.

Both CLIs exit 0 when a call is refused for lack of approval, so the job stays green
and the write it was supposed to make never happened. Pipe the run's output into this.

  claude -p "..." --output-format stream-json --verbose 2>claude.err | tee run.jsonl
  python3 mcp-denials.py run.jsonl --stderr claude.err

  codex exec --json "..." | tee run.jsonl
  python3 mcp-denials.py run.jsonl

Reads Claude Code --output-format json or stream-json, and codex exec --json.
Exit 0: no MCP call was refused. Exit 3: at least one was. Exit 1: nothing it could read,
or the run stopped before its final event (killed, timed out, crashed), so its refusals may be missing.
Standard library only. Checked on December 18, 2026 with Claude Code 2.1.329 and codex-cli 0.178.0.
"""
import json, sys

def events(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8", errors="replace").read()
    text = text.strip()
    if text.startswith("[") or (text.startswith("{") and "\n{" not in text):
        # claude --output-format json: one result object, or (with --verbose) an array of events
        try:
            doc = json.loads(text)
            yield from (doc if isinstance(doc, list) else [doc]); return
        except ValueError:
            pass
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except ValueError:
                continue

def main():
    args = sys.argv[1:]
    err = None
    if "--stderr" in args:
        i = args.index("--stderr"); err = args[i + 1]; del args[i:i + 2]
    if not args:
        sys.exit(__doc__)
    refused, seen, ended = [], 0, False
    for ev in events(args[0]):
        seen += 1
        # the last event of a finished run: Claude's result, Codex's turn.completed or turn.failed
        if ev.get("type") in ("result", "turn.completed", "turn.failed"):
            ended = True
        # Claude Code: the final result lists every call it refused
        if ev.get("type") == "result":
            for d in ev.get("permission_denials") or []:
                name = d.get("tool_name", "")
                if name.startswith("mcp__"):
                    refused.append(f"claude: {name} denied")
        # Codex: an MCP call item that failed because nobody could approve it
        item = ev.get("item") or {}
        if ev.get("type") == "item.completed" and item.get("type") == "mcp_tool_call" and item.get("status") == "failed":
            msg = (item.get("error") or {}).get("message", "")
            if "approval" in msg.lower():
                refused.append(f"codex: {item.get('server')}/{item.get('tool')} cancelled ({msg})")
    if err:
        for line in open(err, encoding="utf-8", errors="replace"):
            if "permissions.allow" in line and "not been trusted" in line:
                print("warning: " + line.strip())
    if not seen:
        print("no JSON events found; run claude with --output-format stream-json --verbose, or codex exec with --json")
        sys.exit(1)
    if not ended:
        print("the run stopped before its final event (killed, timed out or crashed); its refusals may be missing")
        sys.exit(1)
    for r in refused:
        print(r)
    if refused:
        print(f"{len(refused)} MCP call(s) refused; the agent went on without them")
        sys.exit(3)
    print("no MCP call was refused")

if __name__ == "__main__":
    main()
