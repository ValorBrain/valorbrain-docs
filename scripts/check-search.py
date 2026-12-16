#!/usr/bin/env python3
"""Docs search answers in the language of the page that asks (#564).

  python3 scripts/check-search.py [BASE_URL]   (default http://127.0.0.1:3012)

API: /api/search with each locale a client may send (none, the source locales pt
and en, BCP 47 tags in any case such as pt-BR, pt-br, en-US, en-GB, and es,
which the docs do not have) answers 200 with results for ValorBrain and
memory_prepare, every result in the tree of the locale it maps to (pt: /docs,
en: /en/docs; es falls back to pt), and a tag answers exactly what its source
locale answers.

Pages: the pt pages (/, /docs) and the en pages (/en/docs) set the search locale
once, to the source locale of the page, in the fumadocs-ui context the search
dialog reads (the RootProvider `i18n` in the RSC payload). Once: a second
RootProvider mounts a second search dialog.

Tests: python3 -m unittest discover -s scripts -p 'test_*.py'
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

QUERIES = ("ValorBrain", "memory_prepare")
# locale sent → source locale whose results it must return (None: no locale param)
LOCALE_CASES: tuple[tuple[str | None, str], ...] = (
    (None, "pt"),
    ("pt", "pt"),
    ("pt-BR", "pt"),
    ("pt-br", "pt"),
    ("PT_br", "pt"),
    ("en", "en"),
    ("en-US", "en"),
    ("en-GB", "en"),
    ("EN", "en"),
    ("es", "pt"),
)
PAGES: tuple[tuple[str, str], ...] = (("/", "pt"), ("/docs", "pt"), ("/docs/quickstart", "pt"),
                                      ("/en/docs", "en"), ("/en/docs/quickstart", "en"))

# The RootProvider props in the flight data inlined in the HTML (escaped JSON in a JS string).
_I18N = re.compile(r'\\?"i18n\\?":\{\\?"locale\\?":\\?"([^"\\]*)\\?"')


def tree_of(url: str) -> str:
    """Source locale of a docs URL: /en/docs/... is en, /docs/... is pt, anything else ''."""
    path = urllib.parse.urlsplit(url).path
    if path == "/en/docs" or path.startswith("/en/docs/"):
        return "en"
    if path == "/docs" or path.startswith("/docs/"):
        return "pt"
    return ""


def page_locales(html: str) -> list[str]:
    """Search locales the page's RootProvider(s) set, in order."""
    return _I18N.findall(html)


def check_results(results: object, expected: str, where: str, problems: list[str]) -> list[str]:
    """Problems of one /api/search answer; returns the result ids, in order."""
    if not isinstance(results, list):
        problems.append(f"{where}: not a JSON list")
        return []
    if not results:
        problems.append(f"{where}: no results")
        return []
    wrong = sorted({r.get("url", "") for r in results if tree_of(r.get("url", "")) != expected})
    if wrong:
        problems.append(f"{where}: {len(wrong)} result URL(s) outside the {expected} tree, e.g. {wrong[:3]}")
    return [r.get("id", "") for r in results]


def check_page(html: str, expected: str, where: str, problems: list[str]) -> None:
    found = page_locales(html)
    if found != [expected]:
        problems.append(f"{where}: search locale {found or 'not set'}, want exactly ['{expected}']")


def fetch(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "valorbrain-docs-check-search"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def main(base: str) -> int:
    base = base.rstrip("/")
    problems: list[str] = []
    for query in QUERIES:
        by_locale: dict[str, list[str]] = {}
        for tag, expected in LOCALE_CASES:
            params = {"query": query, **({"locale": tag} if tag is not None else {})}
            where = f"/api/search?{urllib.parse.urlencode(params)}"
            status, body = fetch(base + where)
            if status != 200:
                problems.append(f"{where}: HTTP {status}")
                continue
            ids = check_results(json.loads(body), expected, where, problems)
            print(f"{where}: {len(ids)} results, want the {expected} tree")
            if tag == expected:
                by_locale[expected] = ids
            elif expected in by_locale and ids != by_locale[expected]:
                problems.append(f"{where}: differs from locale={expected}")
    for path, expected in PAGES:
        status, body = fetch(base + path)
        if status != 200:
            problems.append(f"{path}: HTTP {status}")
            continue
        check_page(body.decode("utf-8", "replace"), expected, path, problems)
        print(f"{path}: search locale {page_locales(body.decode('utf-8', 'replace'))}")
    for problem in problems:
        print(f"FAIL: {problem}")
    print("search: ok" if not problems else f"search: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3012"))
