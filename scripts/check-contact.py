#!/usr/bin/env python3
"""Build guard: what the docs publish never carries a person's own phone, only the business WhatsApp,
and writes that WhatsApp with its ninth digit.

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

In the same read (#563) it fails on the company's WhatsApp written without the ninth digit: a mobile in
area 47 has nine digits since 2016, so the eight-digit form is a wrong number for whoever copies it.
The wa.me link keeps the account's id (JID), registered before the ninth digit, and passes: the pattern
needs a separator between the two blocks of four, which only the written form has.

Tests: python3 -m unittest discover -s scripts -p 'test_*.py'
"""
from __future__ import annotations

import html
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

# #563: the company's WhatsApp as it is written (WHATSAPP_DISPLAY in components/site-footer.tsx).
COMPANY_DISPLAY = "+55 47 99178-7270"
# The same number without the ninth digit: the two blocks of four with a separator between them, not
# right after a digit or after a 9 and up to six separators ("99178-7270", "9 9178-7270" are right).
# Python lookbehinds have a fixed width, hence one per separator count; entities and \\uXXXX escapes
# are decoded first (company_8_digits), so they read as the characters they stand for. In pieces, so
# this file never matches itself.
COMPANY_8_DIGITS = re.compile(
    r"(?<!\d)" + "".join(rf"(?<!9[^\d\n]{{{k}}})" for k in range(1, 7))
    + "91" + "78" + r"[^\d\n]{1,6}" + "72" + "70" + r"(?!\d)"
)
_JSON_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")


def company_8_digits(line: str) -> bool:
    """True when the line writes the company's WhatsApp without the ninth digit."""
    text = html.unescape(_JSON_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), line))
    return COMPANY_8_DIGITS.search(text) is not None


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


def find_hits(roots: list[Path]) -> tuple[list[str], list[str], int]:
    """file:line of every personal-number hit and of every eight-digit company WhatsApp under roots,
    and how many prerendered pages (.html) were read."""
    hits: list[str] = []
    short: list[str] = []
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
                if company_8_digits(line):
                    short.append(f"{path.as_posix()}:{n}")
    return hits, short, pages


def main(argv: list[str]) -> int:
    roots = [Path(a) if Path(a).is_absolute() else ROOT / a for a in (argv or DEFAULT_DIRS)]
    missing = [r.as_posix() for r in roots if not r.is_dir()]
    if missing:
        print(f"[contact] pasta ausente: {', '.join(missing)} (rode depois do next build)")
        return 1
    hits, short, pages = find_hits(roots)
    if hits:
        print(f"[contact] número pessoal em {len(hits)} linha(s) do que o build publica; troque pelo WhatsApp da empresa:")
        for hit in hits:
            print("  -", hit)
    if short:
        print(f"[contact] WhatsApp da empresa sem o nono dígito em {len(short)} linha(s) do que o build publica; "
              f"escreva {COMPANY_DISPLAY} (o link wa.me segue com o id da conta):")
        for hit in short:
            print("  -", hit)
    if hits or short:
        return 1
    if not pages:
        print("[contact] nenhuma página pré-renderizada (.html) lida: a trava não checou nada")
        return 1
    print(f"[contact] ok: {pages} páginas e os demais arquivos de texto de {', '.join(a.name for a in roots)} sem o número pessoal e sem o WhatsApp da empresa de 8 dígitos")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
