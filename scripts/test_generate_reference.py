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


class RegisteredToolDescriptions(unittest.TestCase):
    """public/mcp-schemas.md keeps a description for the tools described outside registerTool()."""

    PROFILE = """
const PLUGIN_TOOL_TEXT: Record<string, { title: string; description: string }> = {
  memory_draft: {
    title: "Prepare an entry",
    description:
      "Prepares an entry {not saved}. " +
      "Use when the user asks to \\"save\\" something.",
  },
  get: {
    title: "Open an entry",
    description: "Plugin text of get.",
  },
};
const OTHER = { get: { description: "not this one" } };
"""
    GET = """
server.registerTool("get", {
  description: "Default text of get.",
  inputSchema: { file: z.string() },
}, handler);
"""
    DRAFT = """
server.registerTool("memory_draft", {inputSchema:memoryDraftSchema}, // title and description: PLUGIN_TOOL_TEXT
  handler);
"""

    def tools(self, source: str, profile: str | None) -> dict[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "mcp-tools.ts"
            src.write_text(source, encoding="utf-8")
            if profile is not None:
                src.with_name("plugin-profile.ts").write_text(profile, encoding="utf-8")
            return {t["name"]: t["description"] for t in gr.extract_registered_tools(src)}

    def test_a_tool_described_only_in_the_plugin_map_takes_that_text(self) -> None:
        self.assertEqual(
            self.tools(self.DRAFT, self.PROFILE)["memory_draft"],
            'Prepares an entry {not saved}. Use when the user asks to "save" something.',
        )

    def test_the_plugin_map_never_replaces_the_registered_description(self) -> None:
        self.assertEqual(self.tools(self.GET, self.PROFILE)["get"], "Default text of get.")

    def test_a_single_quoted_description_is_read_and_wins_over_the_plugin_map(self) -> None:
        source = """
server.registerTool("get", {
  title: "Get",
  // The path's shape lives in the schema.
  description: 'Default "text" of get, it\\'s short.', // the engine's own words
  inputSchema: { file: z.string() },
}, handler);
"""
        self.assertEqual(self.tools(source, self.PROFILE)["get"], 'Default "text" of get, it\'s short.')

    def test_a_tool_described_nowhere_stops_the_generator(self) -> None:
        for profile in (None, self.PROFILE.replace("memory_draft", "memory_other")):
            with self.subTest(profile=profile is not None), self.assertRaises(SystemExit) as stop:
                self.tools(self.GET + self.DRAFT, profile)
            self.assertIn("memory_draft has no description", str(stop.exception))


class DefinitionLists(unittest.TestCase):
    """Reference fields are served as <dl>: one term and one non-empty definition per pair."""

    def test_emit_dl_drops_empty_definitions(self) -> None:
        self.assertEqual(
            gr.emit_dl([("Auth", "none"), ("Params", ""), ("operationId", "`x`")]),
            ["<dl>", "<dt>Auth</dt>", "<dd>none</dd>", "<dt>operationId</dt>", "<dd>`x`</dd>", "</dl>"],
        )

    def test_emit_dl_emits_nothing_without_a_definition(self) -> None:
        self.assertEqual(gr.emit_dl([("Params", ""), ("Body", "")]), [])

    def test_rest_operation_fields_are_a_definition_list(self) -> None:
        page = gr.emit_rest(fake_spec())
        self.assertIn("<dt>Auth</dt>\n<dd>bearer</dd>", page)
        self.assertIn("<dt>Body</dt>\n<dd>object( `content` (string) )</dd>", page)
        self.assertIn("<dt>operationId</dt>\n<dd>`storeMemory`</dd>", page)
        self.assertNotIn("<dt>Params</dt>", page)
        self.assertNotIn("- Auth:", page)

    def test_mcp_catalog_is_a_definition_list_with_the_tool_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "tool-catalog.ts"
            src.write_text(
                "\n".join(
                    [
                        '  E("memory_store", "agent", { restTwin: "POST /api/v1/memory/store" }),',
                        '  E("team_inbox", "agent"),',
                        '  E("diary_read", "agent", { status: "deprecated", aliasOf: "diary", note: "ledger:{session}" }),',
                    ]
                ),
                encoding="utf-8",
            )
            page = gr.emit_mcp(src)
        self.assertIn("**3 tools** in the catalog", page)
        self.assertIn("<dt>`memory_store`</dt>\n<dd>stable · REST `POST /api/v1/memory/store`</dd>", page)
        self.assertIn("<dt>`team_inbox`</dt>\n<dd>stable</dd>", page)
        self.assertIn(
            "<dt>`diary_read`</dt>\n<dd>`deprecated` · alias of `diary` · ledger:&#123;session&#125;</dd>", page
        )

    def test_cli_defaults_and_global_flags_are_definition_lists(self) -> None:
        data = json.loads(fake_help())
        data["global_flags"].append({"flag": "--help", "aliases": ["-h"], "description": "this <help>"})
        en = gr.emit_cli_reference(data, "en")
        pt = gr.emit_cli_reference(data, "pt")
        self.assertIn("<dt>Local config</dt>\n<dd>`~/.valorbrain/config.json`</dd>", en)
        self.assertNotIn("<dt>Default REST</dt>", en)
        self.assertIn("<dt>`--json`</dt>\n<dd>machine output</dd>", en)
        self.assertIn("<dt>`--help` (aliases: `-h`)</dt>\n<dd>this &lt;help></dd>", en)
        self.assertIn("<dt>`--help` (apelidos: `-h`)</dt>", pt)
        self.assertNotIn("|---|", en)

    def test_cli_usage_with_two_ways_prints_two_whole_commands(self) -> None:
        page = gr.emit_cli_reference(
            json.loads(fake_help(usage="init <text> | --file <path> [--key <name>] [--type <a|b>]")), "en"
        )
        self.assertIn(
            "```\n"
            "npx -y @valorbrain/cli init <text> [--key <name>] [--type <a|b>]\n"
            "npx -y @valorbrain/cli init --file <path> [--key <name>] [--type <a|b>]\n"
            "```",
            page,
        )
        # Sides that repeat the command name keep their own options.
        self.assertEqual(
            gr.cli_usage_lines("init", "init --agent [--ref <tag>] | init --email <address> [--otp <code>]"),
            ["init --agent [--ref <tag>]", "init --email <address> [--otp <code>]"],
        )
        self.assertEqual(gr.cli_usage_lines("init", "init <text> | --file <path>"), ["init <text>", "init --file <path>"])
        self.assertEqual(gr.cli_usage_lines("list", "list"), ["list"])

    def test_every_published_cli_command_line_starts_with_its_command(self) -> None:
        # The committed help of the published CLI: a line that starts with a flag fails when pasted.
        help_data = json.loads((SCRIPT.parent.parent / "public" / "cli-help.json").read_text(encoding="utf-8"))
        for command in help_data["commands"]:
            for line in gr.cli_usage_lines(command["name"], command["usage"]):
                with self.subTest(line=line):
                    self.assertEqual(line.split(" ")[0], command["name"])


if __name__ == "__main__":
    unittest.main()
