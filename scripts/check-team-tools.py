#!/usr/bin/env python3
"""A page that wires the team address only sends readers to the tools it lists.

`https://mcpbrain.valor.digital/mcp?profile=team` serves 15 tools (LISTING_TOOLS
in the engine's src/listing-profile.ts); a call to any other tool fails there as
an unknown tool. On a page (or lib/llms.ts) that gives the team address, every
block (text between blank lines; a code fence is one block) that names a tool
outside those 15 must also link `#two-addresses`, in the block or the one right
after it, the note that says the tool belongs to the full `/mcp`.

A tool counts when it is in backticks (`memory_used`), after the harness prefix
(mcp__valorbrain__memory_used) or, for names with an underscore, as a bare word.
The universe of names is the generated catalog page, without aliases and
deprecated tools (a page names those only to say not to use them).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "content" / "docs" / "$" / "api" / "generated-mcp.mdx"
TEAM_ADDRESS = "?profile=team"
NOTE = "#two-addresses"

# LISTING_TOOLS in the engine's src/listing-profile.ts.
TEAM_TOOLS = frozenset(
    {
        "memory_prepare",
        "memory_retrieve",
        "memory_grep",
        "memory_recent",
        "get",
        "keyed_facts_as_of",
        "memory_store",
        "upsert_keyed_fact",
        "memory_forget",
        "task_state",
        "team_roster",
        "team_handoff",
        "team_message",
        "team_inbox",
        "whoami",
    }
)


def catalog_tools() -> set[str]:
    """Tools a reader could be told to call: aliases and deprecated names only appear in a "do not use"."""
    pairs = re.findall(r"^<dt>`([a-z][a-z0-9_]*)`</dt>\n<dd>(.*)$", CATALOG.read_text(encoding="utf-8"), re.M)
    return {name for name, dd in pairs if not dd.startswith(("`alias`", "`deprecated`"))}


def blocks(text: str) -> list[tuple[int, str]]:
    """(first line number, block text): split on blank lines, a code fence kept whole."""
    out: list[tuple[int, str]] = []
    cur: list[str] = []
    start = 1
    fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not line.strip() and not fence:
            if cur:
                out.append((start, "\n".join(cur)))
            cur = []
            continue
        if not cur:
            start = n
        cur.append(line)
    if cur:
        out.append((start, "\n".join(cur)))
    return out


def outside(block: str, others: set[str]) -> list[str]:
    found = set()
    for name in others:
        quoted = rf"`{name}`|mcp__valorbrain__{name}\b"
        bare = rf"(?<![\w/.-]){name}(?![\w-])" if "_" in name else None
        if re.search(quoted, block) or (bare and re.search(bare, block)):
            found.add(name)
    return sorted(found)


def page_problems(text: str, others: set[str], llms_template: bool = False) -> list[tuple[int, list[str]]] | None:
    """(line, tools) of each block naming a tool outside the team list with no note; None when the page has no team address."""
    # lib/llms.ts prints MCP_URL, which is the team address (lib/shared.ts).
    if TEAM_ADDRESS not in text and not (llms_template and "${MCP_URL}" in text):
        return None
    parts = blocks(text)
    out = []
    for i, (n, block) in enumerate(parts):
        # The note may also be the caption right after the block (an image, a code fence).
        if NOTE in block or (i + 1 < len(parts) and NOTE in parts[i + 1][1]):
            continue
        names = outside(block, others)
        if names:
            out.append((n, names))
    return out


def main() -> int:
    others = catalog_tools() - TEAM_TOOLS
    if not others:
        print(f"check-team-tools: no tool names in {CATALOG.relative_to(ROOT)}")
        return 1
    files = [p for p in (ROOT / "content").rglob("*.mdx") if "/$/" not in p.as_posix()]
    files.append(ROOT / "lib" / "llms.ts")
    bad = []
    pages = 0
    for p in sorted(files):
        problems = page_problems(p.read_text(encoding="utf-8"), others, p.name == "llms.ts")
        if problems is None:
            continue
        pages += 1
        bad += [f"{p.relative_to(ROOT)}:{n}: {', '.join(names)}" for n, names in problems]
    if bad:
        print(
            "check-team-tools: pages with the team address name tools it does not list; "
            f"link {NOTE} in the same block (they are on the full /mcp) or drop them:"
        )
        print("\n".join(f"  {b}" for b in bad))
        return 1
    print(f"check-team-tools: ok — {pages} pages with the team address name only its {len(TEAM_TOOLS)} tools")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
