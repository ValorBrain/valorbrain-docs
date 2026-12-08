#!/usr/bin/env python3
"""premise-guard: memory notes reach a subagent as labelled leads, not as facts.

Claude Code hook, two events (stdlib only):
  PreToolUse, matcher "Agent": the delegation prompt needs a "Premises:" block.
    Every line under it starts with  [checked: how]  or  [memory: where, date].
    "Premises: none" is fine. Anything else is denied, and Claude reads why.
  SubagentStart: tells every subagent what the two labels mean. This also reaches
    Explore and Plan, which start without your CLAUDE.md.
Guide: https://docs.valorbrain.com.br/en/docs/guides/memory-notes-subagent-premises
PREMISE_GUARD_LOG=<file> appends one JSON line per decision (no prompt text beyond the premises).
"""
import json, os, re, sys

LABELS = ("[checked:", "[memory:")
FORMAT = (
    "Add a 'Premises:' block to the delegation prompt. One line per thing you are "
    "telling the subagent to take as given:\n"
    "  [checked: <how, in this session>] <claim>\n"
    "  [memory: <where it came from, date>] <claim>\n"
    "Write 'Premises: none' when there are none. Memory notes are leads: label them, "
    "don't state them as fact."
)
BRIEF = (
    "Premises in your task are labelled. [checked: ...] was verified in the parent "
    "session. [memory: ...] comes from saved notes and may be stale or too broad: "
    "check it against the code or the source before you rely on it. End your summary "
    "with one line per [memory] premise: confirmed, contradicted (with the evidence), "
    "or not checked."
)

def premises(prompt):
    lines = prompt.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"\s*[*_]*premises[*_]*\s*:[*_]*\s*(.*)$", line, re.I)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest.lower().rstrip(".") == "none":
            return "none", []
        items = [rest] if rest else []
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                break
            items.append(nxt.strip())
        return "block", [re.sub(r"^[-*]\s*", "", x) for x in items]
    return "missing", []

def log(event):
    path = os.environ.get("PREMISE_GUARD_LOG")
    if path:
        with open(path, "a") as f:
            f.write(json.dumps(event) + "\n")

def main():
    data = json.load(sys.stdin)
    name = data.get("hook_event_name")
    if name == "SubagentStart":
        log({"event": name, "agent_type": data.get("agent_type")})
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "SubagentStart", "additionalContext": BRIEF}}))
        return
    if name != "PreToolUse" or data.get("tool_name") not in ("Agent", "Task"):
        return
    prompt = (data.get("tool_input") or {}).get("prompt") or ""
    state, items = premises(prompt)
    bad = [x for x in items if not x.lower().startswith(LABELS)]
    if state == "none" or (state == "block" and items and not bad):
        log({"event": name, "decision": "pass", "premises": items})
        return
    why = "No 'Premises:' block." if state == "missing" else (
        "Empty 'Premises:' block." if not items else
        "Unlabelled premise(s): " + " | ".join(bad[:3]))
    log({"event": name, "decision": "deny", "why": why})
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": why + "\n" + FORMAT}}))

if __name__ == "__main__":
    main()
