#!/usr/bin/env python3
"""save-guard.py: don't let a Claude Code session end with work that never reached the team memory.

One script, five hook events (stdlib only, Python 3.8+):
  PostToolUse / PostToolUseFailure  a work tool (Bash, Edit, Write...) marks the session "unsaved";
                                    reads and other MCP calls (a memory search) don't;
                                    a successful call of the save tool clears the mark. A failed save keeps it.
  Stop                              mark still there: block once and tell Claude what to save.
                                    Second time (stop_hook_active): let it end, warn, leave a note for the next session.
  SessionEnd                        mark still there (max turns, /clear, exit): leave the same note.
  SessionStart                      notes from OTHER sessions: hand Claude their transcript paths, once.
  A later successful save in the same session deletes that session's note.

Settings: SAVE_GUARD_TOOLS  regex for the tool that counts as "saved" (default: an MCP tool on a server or tool
                            name with memory/brain whose tool name has store, save, write, add, upsert, create or
                            remember as a whole word: memory_store, upsert_keyed_fact, add_observations; not
                            keyed_facts_as_of or lifecycle_restore)
          SAVE_GUARD_WORK   regex for the tools that count as work (default: Bash, Edit, Write, MultiEdit, NotebookEdit)
          SAVE_GUARD_FILE   optional: a tracker file whose Edit/Write also counts as saved (TRACKER.md, a handoff)
State lives in <project>/.claude/save-guard/ (add it to .gitignore), one note per session, so parallel
sessions don't overwrite each other. Never prints tool inputs or outputs.
"""
import glob, json, os, re, sys, time

SAVE_TOOLS = re.compile(os.environ.get("SAVE_GUARD_TOOLS")
                        or r"^mcp__(?=.*(memory|brain))[\w-]+__(?:[\w-]*_)?"
                           r"(store|save|write|add|upsert|create|remember)(?:_[\w-]*)?$", re.I)
WORK_TOOLS = re.compile(os.environ.get("SAVE_GUARD_WORK") or r"^(Bash|Edit|Write|MultiEdit|NotebookEdit)$")

def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0                                   # never break a session over bad input
    root = os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or "."
    state = os.path.join(root, ".claude", "save-guard")
    os.makedirs(state, exist_ok=True)
    sid = str(d.get("session_id", "unknown"))
    safe_sid = re.sub(r"[^A-Za-z0-9_-]", "_", sid)
    mark = os.path.join(state, "unsaved-" + safe_sid)
    pending = os.path.join(state, "pending-" + safe_sid + ".json")
    event = d.get("hook_event_name")
    tracker = os.environ.get("SAVE_GUARD_FILE")

    def is_save(tool, tool_input):
        if SAVE_TOOLS.search(tool or ""):
            return True
        path = (tool_input or {}).get("file_path") or ""
        return bool(tracker and path and os.path.realpath(path) ==
                    os.path.realpath(os.path.join(root, os.path.expanduser(tracker))))

    def leave_note(why):
        with open(pending, "w") as f:
            json.dump({"session_id": sid, "transcript_path": d.get("transcript_path"),
                       "why": why, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f)

    if event in ("PostToolUse", "PostToolUseFailure"):
        if is_save(d.get("tool_name"), d.get("tool_input")):
            if event == "PostToolUse":             # the save really went through
                for f in (mark, pending):
                    if os.path.exists(f):
                        os.remove(f)
        elif WORK_TOOLS.search(d.get("tool_name") or ""):
            open(mark, "w").close()                # work the memory doesn't have yet
    elif event == "Stop" and os.path.exists(mark):
        if not d.get("stop_hook_active"):
            print(json.dumps({"decision": "block", "reason":
                "Before you finish: save what this session decided or learned (verdicts, fixes, test results, "
                "open questions) with the team memory's save tool"
                + (f" or in {tracker}" if tracker else "") + ". One entry per decision, with the date."}))
        else:                                      # asked once already: no loop, but say it and leave a note
            leave_note("stop: asked once, nothing saved")
            print(json.dumps({"systemMessage": "save-guard: this session's work was NOT saved to the team memory."}))
    elif event == "SessionEnd":
        if os.path.exists(mark):
            leave_note("session ended (" + str(d.get("reason")) + ") with unsaved work")
            os.remove(mark)
    elif event == "SessionStart" and d.get("source") != "compact":
        lines = []
        for path in sorted(glob.glob(os.path.join(state, "pending-*.json"))):
            if path == pending:
                continue                           # this session's own note (a resume): keep it for another one
            try:
                with open(path) as f:
                    note = json.load(f)
                os.remove(path)
            except Exception:
                continue                           # another session took it first, or a half-written file
            lines.append(f"{note.get('session_id')} ({note.get('at')}): transcript {note.get('transcript_path')}")
        if lines:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext":
                "save-guard: earlier sessions ended with work that was not saved to the team memory. "
                + " | ".join(lines) + ". Before new work, read the end of each transcript and save the "
                "decisions and results that matter."}}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
