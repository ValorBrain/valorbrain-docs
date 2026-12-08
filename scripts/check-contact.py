#!/usr/bin/env python3
"""Build guard: what the docs publish never carries a person's own phone, only the business WhatsApp.

    python3 scripts/check-contact.py [dir ...]      # default: .next and public

`bun run build` runs it after `next build`, over the prerendered pages, RSC payloads, route bodies,
chunks and the public/ files the server hands out as they are (openapi, cli-help, llms*.txt). A hit
fails the build, listing file:line, so the deploy never ships it. Exit 1 also when there is no
prerendered page to read: a guard that read nothing proves nothing.

The pattern is the one valor.digital's build uses (vd-redesign site/scripts/contact.py, #423), widened
where that one let a spelling through: the 55 and the area code may come with separators of their own
("+55 (47) 9…", or 47 glued to the number with a dash before the last four), and a separator may be an
HTML entity or a JSON escape ("&#160;", "\\u00a0"), and the eight-digit form without the leading 9
still counts. It stays anchored on digits, so a longer number that
only contains the sequence is not a hit. The number is never written whole here (nor in the tests), so
the repo scan of test_contact_whatsapp.py never matches this file.

Tests: python3 -m unittest discover -s scripts -p 'test_*.py'
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIRS = (".next", "public")

# One separator: any non-digit but a newline, an HTML character reference or a \\uXXXX escape.
_SEP = r"(?:[^\d\n]|&#[xX]?[0-9a-fA-F]+;|\\u[0-9a-fA-F]{4})"
_AREA = r"(?:\+?55" + _SEP + r"{0,3})?(?:\(?47\)?" + _SEP + r"{0,3})?"
# The leading 9 is optional: before the ninth digit (2015 in area 47) the number had eight digits,
# and old copy may still carry it that way.
PERSONAL = re.compile(
    r"(?<!\d)" + _AREA + "(?:9" + _SEP + "{0,6})?" + "91" + "58" + _SEP + "{0,6}" + "21" + "70" + r"(?!\d)"
)

# Text the server sends: pages, RSC payloads and route bodies, JSON-LD and cards, JS, feeds, markdown.
TEXT_SUFFIXES = frozenset({
    ".html", ".htm", ".rsc", ".body", ".meta", ".json", ".js", ".mjs", ".cjs", ".txt", ".md", ".mdx",
    ".xml", ".yaml", ".yml", ".webmanifest", ".svg", ".css",
})
# Build caches hold earlier builds, not what this build publishes.
SKIP_DIRS = frozenset({"cache", "dev", "node_modules"})


def text_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath, name)
            # No suffix too: .well-known files are JSON without an extension.
            if path.suffix == "" or path.suffix.lower() in TEXT_SUFFIXES:
                yield path


def find_personal(roots: list[Path]) -> tuple[list[str], int]:
    """file:line of every hit under roots, and how many prerendered pages (.html) were read."""
    hits: list[str] = []
    pages = 0
    for root in roots:
        for path in text_files(root):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            pages += path.suffix == ".html"
            for n, line in enumerate(text.splitlines(), 1):
                if PERSONAL.search(line):
                    hits.append(f"{path.as_posix()}:{n}")
    return hits, pages


def main(argv: list[str]) -> int:
    roots = [Path(a) if Path(a).is_absolute() else ROOT / a for a in (argv or DEFAULT_DIRS)]
    missing = [r.as_posix() for r in roots if not r.is_dir()]
    if missing:
        print(f"[contact] pasta ausente: {', '.join(missing)} (rode depois do next build)")
        return 1
    hits, pages = find_personal(roots)
    if hits:
        print(f"[contact] número pessoal em {len(hits)} linha(s) do que o build publica; troque pelo WhatsApp da empresa:")
        for hit in hits:
            print("  -", hit)
        return 1
    if not pages:
        print("[contact] nenhuma página pré-renderizada (.html) lida: a trava não checou nada")
        return 1
    print(f"[contact] ok: {pages} páginas e os demais arquivos de texto de {', '.join(a.name for a in roots)} sem o número pessoal")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
