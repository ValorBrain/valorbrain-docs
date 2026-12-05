#!/usr/bin/env python3
"""Tests for the public-reference check of generate-reference.py (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'

The public spec and the npm CLI are replaced by fakes, and the script's ROOT points at a temporary
tree, so the tests never touch the committed files nor reach the network.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "generate-reference.py"
_spec = importlib.util.spec_from_file_location("generate_reference", SCRIPT)
gr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gr)

PUBLIC_FILES = [
    "content/docs/$/api/generated-rest.mdx",
    "content/docs/cli-reference.mdx",
    "content/docs/en/cli-reference.mdx",
    "public/cli-help.json",
    "public/openapi.json",
    "public/openapi.yaml",
]


def fake_spec(summary: str = "Store a memory") -> dict:
    return {
        "openapi": "3.1.0",
        "info": {"title": "ValorBrain", "version": "1"},
        "paths": {
            "/memories": {
                "post": {
                    "tags": ["Memories"],
                    "summary": summary,
                    "operationId": "storeMemory",
                    "requestBody": {
                        "content": {"application/json": {"schema": {"type": "object", "properties": {"content": {"type": "string"}}}}}
                    },
                }
            }
        },
    }


def fake_help(version: str = "0.2.3", usage: str = "init --agent [--ref <tag>]") -> str:
    data = {
        "name": "@valorbrain/cli",
        "version": version,
        "config": "~/.valorbrain/config.json",
        "global_flags": [{"flag": "--json", "aliases": [], "description": "machine output"}],
        "commands": [{"name": "init", "usage": usage, "description": "connect an agent"}],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


class PublicReferenceCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for rel in ("public", "content/docs/en", "content/docs/$/api"):
            (self.root / rel).mkdir(parents=True)
        self.saved = {name: getattr(gr, name) for name in ("ROOT", "load_spec", "emit_cli_help", "engine_outputs")}
        gr.ROOT = self.root
        self.spec = fake_spec()
        self.help = fake_help()
        gr.load_spec = lambda: None if self.spec is None else json.loads(json.dumps(self.spec))
        gr.emit_cli_help = lambda: self.help
        # The write mode also regenerates the engine pages; no engine in these tests.
        gr.engine_outputs = lambda: ({}, ["engine (not in this test)"])
        self.generate()

    def tearDown(self) -> None:
        for name, value in self.saved.items():
            setattr(gr, name, value)
        self.tmp.cleanup()

    def generate(self) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return gr.main([])

    def check_public(self) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = gr.main(["--check-public"])
        return rc, out.getvalue()

    def snapshot(self) -> dict[str, str]:
        return {rel: (self.root / rel).read_text(encoding="utf-8") for rel in PUBLIC_FILES}

    def test_write_mode_writes_the_six_files(self) -> None:
        for rel in PUBLIC_FILES:
            self.assertTrue((self.root / rel).is_file(), rel)

    def test_passes_when_the_committed_files_match(self) -> None:
        rc, out = self.check_public()
        self.assertEqual(rc, 0, out)
        self.assertIn("ok — 6 files match", out)
        self.assertIn("@valorbrain/cli 0.2.3", out)

    def test_check_writes_nothing(self) -> None:
        before = self.snapshot()
        self.spec = fake_spec("Store a memory, deduplicated")
        self.help = fake_help("0.2.4")
        self.check_public()
        self.assertEqual(self.snapshot(), before)

    def test_new_spec_text_fails_on_the_three_rest_files_only(self) -> None:
        self.spec = fake_spec("Store a memory, deduplicated")
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("3 of 6 committed files differ", out)
        for rel in ("content/docs/$/api/generated-rest.mdx", "public/openapi.json", "public/openapi.yaml"):
            self.assertIn(f"  {rel}: ", out)
        for rel in ("public/cli-help.json", "content/docs/cli-reference.mdx", "content/docs/en/cli-reference.mdx"):
            self.assertNotIn(f"  {rel}: ", out)
        self.assertIn('+        "summary": "Store a memory, deduplicated",', out)

    def test_new_cli_release_fails_on_the_three_cli_files_only(self) -> None:
        self.help = fake_help("0.2.4", "init --agent [--ref <tag>] [--force]")
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("3 of 6 committed files differ", out)
        self.assertIn("@valorbrain/cli 0.2.4 (npm latest)", out)
        for rel in ("public/cli-help.json", "content/docs/cli-reference.mdx", "content/docs/en/cli-reference.mdx"):
            self.assertIn(f"  {rel}: ", out)
        self.assertNotIn("  public/openapi.json: ", out)
        self.assertIn('+  "version": "0.2.4",', out)

    def test_both_sources_moved_fails_on_all_six(self) -> None:
        self.spec = fake_spec("Store a memory, deduplicated")
        self.help = fake_help("0.2.4")
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("6 of 6 committed files differ", out)
        self.assertIn(", ".join(PUBLIC_FILES), out)

    def test_hand_edit_of_one_file_is_named(self) -> None:
        page = self.root / "content/docs/en/cli-reference.mdx"
        page.write_text(page.read_text(encoding="utf-8") + "hand edit\n", encoding="utf-8")
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("1 of 6 committed files differ", out)
        self.assertIn("  content/docs/en/cli-reference.mdx: 1 lines differ", out)
        self.assertIn("-hand edit", out)

    def test_unreachable_spec_fails_and_still_compares_the_cli(self) -> None:
        self.spec = None
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("cannot compare, unreachable: the public spec", out)
        self.assertNotIn("committed files differ", out)
        self.help = fake_help("0.2.4")
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("3 of 3 committed files differ", out)

    def test_unreachable_npm_fails(self) -> None:
        self.help = None
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("cannot compare, unreachable: help --json of the npm latest @valorbrain/cli", out)

    def test_write_mode_keeps_the_snapshot_when_the_sources_are_down(self) -> None:
        before = self.snapshot()
        self.spec = None
        self.help = None
        self.assertEqual(self.generate(), 0)
        self.assertEqual(self.snapshot(), before)

    def test_deleted_committed_file_is_drift(self) -> None:
        (self.root / "public/openapi.yaml").unlink()
        rc, out = self.check_public()
        self.assertEqual(rc, 1)
        self.assertIn("1 of 6 committed files differ", out)
        self.assertIn("  public/openapi.yaml: ", out)

    def test_published_spec_lists_our_servers_not_the_engine_ones(self) -> None:
        self.spec = fake_spec()
        self.spec["servers"] = [{"url": "https://mcpbrain.valor.digital"}]
        self.assertEqual(self.generate(), 0)
        want = [gr.PUBLIC_REST, "http://localhost:7438"]
        as_json = json.loads((self.root / "public/openapi.json").read_text(encoding="utf-8"))
        as_yaml = gr.yaml.safe_load((self.root / "public/openapi.yaml").read_text(encoding="utf-8"))
        self.assertEqual([s["url"] for s in as_json["servers"]], want)
        self.assertEqual([s["url"] for s in as_yaml["servers"]], want)
        self.assertEqual(self.check_public()[0], 0)

    def test_write_mode_rebuilds_the_cli_pages_from_the_committed_help_when_npm_is_down(self) -> None:
        pages = [self.root / "content/docs/cli-reference.mdx", self.root / "content/docs/en/cli-reference.mdx"]
        want = [page.read_text(encoding="utf-8") for page in pages]
        for page in pages:
            page.write_text("stale\n", encoding="utf-8")
        self.help = None
        self.assertEqual(self.generate(), 0)
        self.assertEqual([page.read_text(encoding="utf-8") for page in pages], want)

    def test_write_mode_and_check_agree_after_a_regeneration(self) -> None:
        self.spec = fake_spec("Store a memory, deduplicated")
        self.help = fake_help("0.2.4")
        self.assertEqual(self.check_public()[0], 1)
        self.assertEqual(self.generate(), 0)
        rc, out = self.check_public()
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
