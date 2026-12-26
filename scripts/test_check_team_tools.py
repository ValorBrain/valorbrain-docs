#!/usr/bin/env python3
"""Tests for check-team-tools.py (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_team_tools", ROOT / "scripts" / "check-team-tools.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

OTHERS = {"memory_used", "feedback", "multi_get"}
TEAM = "Wire `https://mcpbrain.valor.digital/mcp?profile=team`.\n\n"


class PageProblemsTest(unittest.TestCase):
    def test_a_page_without_the_team_address_is_not_checked(self) -> None:
        self.assertIsNone(guard.page_problems("Then call `memory_used`.\n", OTHERS))

    def test_a_tool_outside_the_list_without_the_note_fails(self) -> None:
        text = TEAM + "1. `memory_prepare`\n2. `memory_used` after.\n"
        self.assertEqual(guard.page_problems(text, OTHERS), [(3, ["memory_used"])])

    def test_the_note_in_the_block_or_right_after_it_passes(self) -> None:
        same = TEAM + "The full address also has `memory_used` ([two](/docs/mcp#two-addresses)).\n"
        after = TEAM + "```\nmemory_used\n```\n\nThat is the full address ([two](#two-addresses)).\n"
        self.assertEqual(guard.page_problems(same, OTHERS), [])
        self.assertEqual(guard.page_problems(after, OTHERS), [])

    def test_a_note_two_blocks_away_does_not_count(self) -> None:
        text = TEAM + "Call `feedback`.\n\nOther text.\n\nSee [two](#two-addresses).\n"
        self.assertEqual(guard.page_problems(text, OTHERS), [(3, ["feedback"])])

    def test_a_plain_word_is_not_a_tool_but_an_identifier_is(self) -> None:
        text = TEAM + "Send us feedback.\n\nmcp__valorbrain__multi_get and memory_used run here.\n"
        self.assertEqual(guard.page_problems(text, OTHERS), [(5, ["memory_used", "multi_get"])])

    def test_llms_template_counts_as_a_team_page(self) -> None:
        text = "- MCP: ${MCP_URL}\n\n- After retrieve, call memory_used.\n"
        self.assertEqual(guard.page_problems(text, OTHERS, llms_template=True), [(3, ["memory_used"])])

    def test_the_catalog_has_tools_outside_the_team_list(self) -> None:
        others = guard.catalog_tools() - guard.TEAM_TOOLS
        self.assertIn("memory_used", others)
        self.assertNotIn("store", others)  # deprecated: named only in a "do not use"
        self.assertTrue(guard.TEAM_TOOLS <= guard.catalog_tools())


if __name__ == "__main__":
    unittest.main()
