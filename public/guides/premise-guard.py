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
The hook checks the shape of the block, not the rest of the prompt.
"""
import json, os, re, sys

# A label with something inside the brackets, then the claim itself.
LABELLED = re.compile(r"\[(checked|memory):[^\]]*[^\s\]][^\]]*\]\s*\S", re.I)
ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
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
            text = nxt.strip()
            if not text:
                break
            # An indented line that isn't a new list item continues the one above.
            if items and nxt[:1].isspace() and not ITEM.match(text) and not text.startswith("["):
                items[-1] += " " + text
            else:
                items.append(ITEM.sub("", text))
        return "block", items
    return "missing", []

def log(event):
    # Logging never decides: a path that can't be written must not drop the decision.
    path = os.environ.get("PREMISE_GUARD_LOG")
    if not path:
        return
    try:
        with open(path, "a") as f:
            f.write(json.dumps(event) + "\n")
    except OSError as e:
        print(f"premise-guard: log not written: {e}", file=sys.stderr)

def main():
    data = json.load(sys.stdin)
    name = data.get("hook_event_name")
    if name == "SubagentStart":
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "SubagentStart", "additionalContext": BRIEF}}))
        log({"event": name, "agent_type": data.get("agent_type")})
        return
    if name != "PreToolUse" or data.get("tool_name") not in ("Agent", "Task"):
        return
    prompt = (data.get("tool_input") or {}).get("prompt") or ""
    state, items = premises(prompt)
    bad = [x for x in items if not LABELLED.match(x)]
    if state == "none" or (state == "block" and items and not bad):
        log({"event": name, "decision": "pass", "premises": items})
        return
    why = "No 'Premises:' block." if state == "missing" else (
        "Empty 'Premises:' block." if not items else
        "Unlabelled premise(s), or a label with no source or no claim after it: " + " | ".join(bad[:3]))
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": why + "\n" + FORMAT}}))
    log({"event": name, "decision": "deny", "why": why})

if __name__ == "__main__":
    main()
