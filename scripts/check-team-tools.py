#!/usr/bin/env python3
"""A page that wires a new user says how to reach each tool the team address does not list.

A new install gets `https://mcpbrain.valor.digital/mcp?profile=team`, which
lists 19 tools: the 16 of LISTING_TOOLS in the engine's src/listing-profile.ts
and the gateway of src/tool-gateway.ts (`tool_help`, `run_read_tool`,
`run_write_tool`). Every other tool of the full `/mcp` runs there only through
the gateway; called by its own name, it fails as an unknown tool. A page wires
a new user when it gives that address, runs `@valorbrain/connect` without
`--profile full`, runs `init --agent` (it saves the team address) or sends the
reader to the Quickstart; lib/llms.ts prints MCP_URL, the team address.

On such a page, each unit that names an unlisted tool must say how it runs:
name `run_read_tool` or `run_write_tool`, or link `#two-addresses`, the
section on the two addresses.
A unit is one sentence of a paragraph, one list item, one table row, one
frontmatter line, or a whole code fence or HTML/JSX block; a fence or HTML
block may take the note from the block right after it (its caption). The note
covers its own unit only, never the rest of a list.

A section (heading to heading) that gives `?profile=chatgpt` is judged by that
address instead: it lists the 9 tools of CHATGPT_PLUGIN_TOOLS in the engine's
src/plugin-profile.ts and has no gateway, so any other tool fails there and no
note excuses it.

A tool counts when it is in backticks (`multi_get`), after a harness prefix
(mcp__valorbrain__multi_get, mcp_valorbrain_multi_get) or, for names with
an underscore, as a bare word. The names come from the generated catalog page,
without aliases and deprecated tools (a page names those only to say not to
use them). Blocks generated from the engine (between `{/* … generated … */}`
and its closing comment) are skipped: they are fixed in the engine.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "content" / "docs" / "$" / "api" / "generated-mcp.mdx"
NOTE = "#two-addresses"
NOTE_PATTERN = re.compile(r"#two-addresses|\brun_(?:read|write)_tool\b")

# LISTING_TOOLS in the engine's src/listing-profile.ts.
LISTING_TOOLS = frozenset(
    {
        "memory_prepare",
        "memory_retrieve",
        "memory_grep",
        "memory_recent",
        "get",
        "keyed_facts_as_of",
        "memory_store",
        "upsert_keyed_fact",
        "memory_used",
        "memory_forget",
        "task_state",
        "team_roster",
        "team_handoff",
        "team_message",
        "team_inbox",
        "whoami",
    }
)
# GATEWAY_TOOLS in the engine's src/tool-gateway.ts: they run every other tool.
GATEWAY_TOOLS = frozenset({"tool_help", "run_read_tool", "run_write_tool"})
TEAM_TOOLS = LISTING_TOOLS | GATEWAY_TOOLS
# CHATGPT_PLUGIN_TOOLS in the engine's src/plugin-profile.ts.
CHATGPT_TOOLS = frozenset(
    {
        "whoami",
        "memory_prepare",
        "memory_retrieve",
        "get",
        "multi_get",
        "memory_draft",
        "memory_store",
        "memory_used",
        "task_state",
    }
)
CHATGPT_ADDRESS = "?profile=chatgpt"

QUICKSTART_LINK = re.compile(r"\]\((?:/en)?/docs/quickstart(?:[#)])")
CONNECT = re.compile(r"@valorbrain/connect\b")
HEADING = re.compile(r"^#{1,6}\s")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9`*\[(\"“ÁÉÍÓÚÂÊÔÃÕÇ])")
GENERATED_OPEN = re.compile(r"^\{/\*\s*([\w-]+)\b.*generated.*\*/\}\s*$")


def catalog_tools() -> set[str]:
    """Tools a reader could be told to call: aliases and deprecated names only appear in a "do not use"."""
    pairs = re.findall(r"^<dt>`([a-z][a-z0-9_]*)`</dt>\n<dd>(.*)$", CATALOG.read_text(encoding="utf-8"), re.M)
    return {name for name, dd in pairs if not dd.startswith(("`alias`", "`deprecated`"))}


def wires_new_user(text: str, llms_template: bool = False) -> bool:
    if "?profile=team" in text or "init --agent" in text or QUICKSTART_LINK.search(text):
        return True
    if llms_template and "${MCP_URL}" in text:
        return True
    return any(CONNECT.search(line) and "--profile full" not in line for line in text.splitlines())


def without_generated(lines: list[str]) -> list[str]:
    """The lines with engine-generated regions blanked (numbering kept)."""
    out, closing = [], None
    for line in lines:
        if closing:
            out.append("")
            if line.strip() == closing:
                closing = None
            continue
        m = GENERATED_OPEN.match(line.strip())
        if m and "do not edit" in line:
            closing = f"{{/* /{m.group(1)} */}}"
            out.append("")
            continue
        out.append(line)
    return out


def blocks(lines: list[str]) -> list[tuple[int, list[str]]]:
    """(first line number, lines): split on blank lines, a code fence kept whole."""
    out: list[tuple[int, list[str]]] = []
    cur: list[str] = []
    start = 1
    fence = False
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not line.strip() and not fence:
            if cur:
                out.append((start, cur))
            cur = []
            continue
        if not cur:
            start = n
        cur.append(line)
    if cur:
        out.append((start, cur))
    return out


def sentences(start: int, lines: list[str]) -> list[tuple[int, str]]:
    """A wrapped paragraph as sentences, each with the line it starts on."""
    out = []
    joined, starts = "", []
    for i, line in enumerate(lines):
        starts.append((len(joined), start + i))
        joined += line.strip() + " "
    pos = 0
    for piece in SENTENCE_END.split(joined):
        at = joined.find(piece, pos)
        line_no = max(n for offset, n in starts if offset <= at)
        out.append((line_no, piece))
        pos = at + len(piece)
    return out


def units(start: int, lines: list[str]) -> tuple[bool, list[tuple[int, str]]]:
    """(takes a caption, units) of one block."""
    first = lines[0].lstrip()
    if first.startswith("```") or first.startswith("<"):
        return True, [(start, "\n".join(lines))]
    if first.startswith("---") or all(line.lstrip().startswith("|") for line in lines):
        return False, [(start + i, line) for i, line in enumerate(lines)]
    out: list[tuple[int, str]] = []
    para: list[str] = []
    para_start = start
    item: tuple[int, list[str]] | None = None
    for i, line in enumerate(lines):
        if LIST_ITEM.match(line):
            if item:
                out.append((item[0], " ".join(item[1])))
            item = (start + i, [line])
        elif item:
            item[1].append(line)
        else:
            if not para:
                para_start = start + i
            para.append(line)
    if item:
        out.append((item[0], " ".join(item[1])))
    if para:
        out = sentences(para_start, para) + out
    return False, out


def outside(text: str, others: set[str]) -> list[str]:
    found = set()
    for name in others:
        quoted = rf"`{name}`|mcp_{{1,2}}valorbrain_{{1,2}}{name}\b"
        bare = rf"(?<![\w/.-]){name}(?![\w-])" if "_" in name else None
        if re.search(quoted, text) or (bare and re.search(bare, text)):
            found.add(name)
    return sorted(found)


def chatgpt_sections(parts: list[tuple[int, list[str]]]) -> set[int]:
    """Indexes of the blocks under a heading whose section gives the ChatGPT address."""
    out: set[int] = set()
    section: list[int] = []
    for i, (_, lines) in enumerate([*parts, (0, ["# end"])]):
        if HEADING.match(lines[0]):
            if any(CHATGPT_ADDRESS in line for j in section for line in parts[j][1]):
                out.update(section)
            section = []
        section.append(i)
    return out


def page_problems(text: str, others: set[str], llms_template: bool = False) -> list[tuple[int, list[str]]] | None:
    """(line, tools) of each unit naming an unlisted tool and not how it runs; None when the page wires nobody."""
    if not wires_new_user(text, llms_template):
        return None
    parts = blocks(without_generated(text.splitlines()))
    chatgpt = chatgpt_sections(parts)
    out = []
    for i, (start, lines) in enumerate(parts):
        caption, block_units = units(start, lines)
        if i in chatgpt:
            named = [(n, outside(unit, (others | TEAM_TOOLS) - CHATGPT_TOOLS)) for n, unit in block_units]
            out += [(n, names) for n, names in named if names]
            continue
        captioned = caption and i + 1 < len(parts) and NOTE_PATTERN.search("\n".join(parts[i + 1][1]))
        for n, unit in block_units:
            if NOTE_PATTERN.search(unit) or captioned:
                continue
            names = outside(unit, others)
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
            "check-team-tools: pages that wire a new user (team address) name tools it does not list; "
            "in that sentence, list item or row say they run through run_read_tool or run_write_tool, "
            f"or link {NOTE}, or drop them (a section with {CHATGPT_ADDRESS} names only its {len(CHATGPT_TOOLS)} tools):"
        )
        print("\n".join(f"  {b}" for b in bad))
        return 1
    print(f"check-team-tools: ok — {pages} pages that wire a new user say how each tool beyond the team address's {len(TEAM_TOOLS)} runs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
