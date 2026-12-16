#!/usr/bin/env python3
"""Tests for check-search.py (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'

Search answers and pages are inline data; nothing is fetched.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-search.py"
_spec = importlib.util.spec_from_file_location("check_search", SCRIPT)
search = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(search)


def flight(*locales: str) -> str:
    """HTML with one RootProvider per locale, as Next inlines its props (escaped JSON in a JS string)."""
    props = "".join(
        f'self.__next_f.push([1,"8:[\\"$\\",\\"$L1b\\",null,{{\\"i18n\\":{{\\"locale\\":\\"{loc}\\",'
        f'\\"translations\\":{{}}}},\\"children\\":[]}}]\\n"])'
        for loc in locales
    )
    return f"<html><body><script>{props}</script></body></html>"


def hits(*urls: str) -> list[dict[str, str]]:
    return [{"id": f"{u}#{i}", "url": u, "type": "page", "content": "x"} for i, u in enumerate(urls)]


class TreeOf(unittest.TestCase):
    def test_trees(self) -> None:
        self.assertEqual(search.tree_of("/docs"), "pt")
        self.assertEqual(search.tree_of("/docs/quickstart#install"), "pt")
        self.assertEqual(search.tree_of("/en/docs"), "en")
        self.assertEqual(search.tree_of("/en/docs/api/mcp-tools"), "en")
        self.assertEqual(search.tree_of("https://docs.valorbrain.com.br/en/docs/x"), "en")

    def test_lookalikes_are_no_tree(self) -> None:
        for url in ("/", "/docsx", "/en/docsx", "/en", "/blog/docs"):
            self.assertEqual(search.tree_of(url), "", url)


class PageLocales(unittest.TestCase):
    def test_one_provider(self) -> None:
        self.assertEqual(search.page_locales(flight("pt")), ["pt"])

    def test_nested_providers_before_564(self) -> None:
        # Production before #564: the root provider had no i18n, the pt layout one said pt-BR.
        self.assertEqual(search.page_locales(flight("pt-BR")), ["pt-BR"])
        self.assertEqual(search.page_locales(flight("pt", "pt-BR")), ["pt", "pt-BR"])

    def test_unescaped_json(self) -> None:
        self.assertEqual(search.page_locales('{"i18n":{"locale":"en"}}'), ["en"])

    def test_none(self) -> None:
        self.assertEqual(search.page_locales("<html><body>no provider props</body></html>"), [])


class CheckPage(unittest.TestCase):
    def problems(self, html: str, expected: str) -> list[str]:
        out: list[str] = []
        search.check_page(html, expected, "/x", out)
        return out

    def test_ok(self) -> None:
        self.assertEqual(self.problems(flight("pt"), "pt"), [])
        self.assertEqual(self.problems(flight("en"), "en"), [])

    def test_bcp47_tag_fails(self) -> None:
        self.assertEqual(len(self.problems(flight("pt-BR"), "pt")), 1)

    def test_missing_fails(self) -> None:
        # The en tree before #564: no i18n, the dialog sent no locale and got pt results.
        [problem] = self.problems("<html></html>", "en")
        self.assertIn("not set", problem)

    def test_two_providers_fail(self) -> None:
        self.assertEqual(len(self.problems(flight("pt", "pt"), "pt")), 1)

    def test_other_locale_fails(self) -> None:
        self.assertEqual(len(self.problems(flight("pt"), "en")), 1)


class CheckResults(unittest.TestCase):
    def run_check(self, results: object, expected: str) -> tuple[list[str], list[str]]:
        out: list[str] = []
        ids = search.check_results(results, expected, "/api/search?x", out)
        return ids, out

    def test_ok(self) -> None:
        ids, problems = self.run_check(hits("/docs/a", "/docs/b#h"), "pt")
        self.assertEqual(problems, [])
        self.assertEqual(ids, ["/docs/a#0", "/docs/b#h#1"])

    def test_empty_fails(self) -> None:
        # The bug: ?locale=pt-BR answered 200 [].
        _, problems = self.run_check([], "pt")
        self.assertEqual(problems, ["/api/search?x: no results"])

    def test_other_tree_fails(self) -> None:
        # The en side before #564: pt pages in the English search.
        _, problems = self.run_check(hits("/en/docs/a", "/docs/a"), "en")
        self.assertEqual(len(problems), 1)
        self.assertIn("/docs/a", problems[0])

    def test_not_a_list_fails(self) -> None:
        _, problems = self.run_check({"error": "x"}, "pt")
        self.assertEqual(len(problems), 1)


class Cases(unittest.TestCase):
    def test_source_locales_come_first(self) -> None:
        # main() compares each tag with its source locale, so pt and en must be asked before their tags.
        seen: set[str] = set()
        for tag, expected in search.LOCALE_CASES:
            if tag == expected:
                seen.add(expected)
            elif tag is not None:
                self.assertIn(expected, seen, f"{tag} before {expected}")

    def test_the_tags_of_the_report_are_covered(self) -> None:
        tags = {tag for tag, _ in search.LOCALE_CASES}
        self.assertTrue({None, "pt", "pt-BR", "en", "en-US"} <= tags)


if __name__ == "__main__":
    unittest.main()
