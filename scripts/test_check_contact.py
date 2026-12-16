#!/usr/bin/env python3
"""Tests for the build guard check-contact.py (stdlib unittest, no network, temporary trees).

    python3 -m unittest discover -s scripts -p 'test_*.py'

The personal number is only ever assembled here at run time, from pieces, so the repo scan of
test_contact_whatsapp.py never matches this file.
"""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_contact", ROOT / "scripts" / "check-contact.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

A, B, C = "9", "91" + "58", "21" + "70"  # the personal number is 47 + A + B + C


def personal(sep9: str = "", sep: str = "-", area: str = "") -> str:
    return f"{area}{A}{sep9}{B}{sep}{C}"


class PatternTest(unittest.TestCase):
    def test_every_spelling_of_the_personal_number(self) -> None:
        spellings = [
            "https://wa.me/55" + "47" + personal(sep=""),               # wa.me link
            "tel:+55" + "47" + personal(sep=""),
            '"telephone":"+55-47-' + personal() + '"',                # JSON-LD of the old snapshot
            "WhatsApp: +55 47 " + personal(),
            "WhatsApp (47) " + personal(),
            "47" + personal(sep=""),
            personal(sep=""),
            personal(sep=" "),
            "(47) " + personal(sep9=" "),                             # the 9 apart (#423)
            "- WhatsApp: (47) " + personal(sep9=" "),
            "(47) " + personal(sep9="&nbsp;"),                        # what contact.py of #423 catches too
            personal(sep="‑"),
            personal(sep9=" ", sep=" - "),
            # Wider than #423: area code with its own separators, entities and JSON escapes.
            "+55 (47) " + personal(),
            "+55 (47)" + personal(),
            "47" + personal(),
            "+5547" + personal(),
            "(47) " + personal(sep9="&#160;"),
            "(47) " + personal(sep9="&#xA0;"),
            '{"t":"(47) ' + personal(sep9="\\u00a0") + '"}',
            json.dumps("(47) " + personal(sep9=" ")),
            # The eight-digit form, before the ninth digit: no leading 9.
            "(47) " + B + "-" + C,
            "+55 47 " + B + "-" + C,
            "https://wa.me/5547" + B + C,
            B + " " + C,
        ]
        for text in spellings:
            with self.subTest(text=text):
                self.assertIsNotNone(guard.PERSONAL.search(text))

    def test_business_number_and_longer_numbers_pass(self) -> None:
        for text in (
            "https://wa.me/554791787270",
            "+55 47 99178-7270",                        # the business WhatsApp as written (#563)
            "5547991787270",                            # its E.164 digits
            "(47) 99178-7270",
            "+55-47-99178-7270",
            "id 1" + "5547" + personal(sep="") + "1",   # a longer number that only contains it
            "x" + personal(sep="") + "123",
            "1" + personal(sep=""),
            "1" + B + C,                                # eight-digit form inside a longer number
            B + C + "9",
            personal(sep="\n"),                         # a line break is not a separator
        ):
            with self.subTest(text=text):
                self.assertIsNone(guard.PERSONAL.search(text))


# #563: the business WhatsApp without the ninth digit, in pieces like the personal number above.
SHORT = "91" + "78", "72" + "70"  # the eight-digit form is SHORT[0] + separator + SHORT[1]


def short(sep: str = "-") -> str:
    return f"{SHORT[0]}{sep}{SHORT[1]}"


class Company8DigitsTest(unittest.TestCase):
    def test_the_eight_digit_form_is_flagged_however_it_is_written(self) -> None:
        for text in (
            "WhatsApp +55 47 " + short(),
            "WhatsApp (47) " + short(),                                   # what valor.digital showed
            '"telephone":"+55 47 ' + short() + '"',                       # JSON-LD
            '"telephone":"+55-47-' + short() + '"',
            short(" "),
            short("."),
            short("‑"),                                                  # non-breaking hyphen
            "+55&nbsp;47&nbsp;" + short("&#8209;"),                       # HTML entities
            "+55\\u002047\\u0020" + short("\\u002d"),                    # JSON escapes (RSC payload)
            json.dumps("WhatsApp " + "+55 47 " + short()),
        ):
            with self.subTest(text=text):
                self.assertTrue(guard.company_8_digits(text))

    def test_the_written_number_with_the_nine_and_the_wa_me_id_pass(self) -> None:
        for text in (
            guard.COMPANY_DISPLAY,
            "+55 47 99178-7270",
            "(47) 99178-7270",
            "(47) 9 " + short(),                                          # the 9 apart is still the 9
            "+55 47 9&nbsp;" + short(),
            "5547991787270",
            "https://wa.me/554791787270",                                 # the JID: no separator between blocks
            '{"href":"https://wa.me/554791787270"}',
            "1" + short(),                                                # inside a longer number
            short() + "1",
            short("\n"),                                                 # a line break is not a separator
        ):
            with self.subTest(text=text):
                self.assertFalse(guard.company_8_digits(text))

    def test_the_display_is_the_footer_text(self) -> None:
        footer = (ROOT / "components" / "site-footer.tsx").read_text(encoding="utf-8")
        self.assertIn(f"const WHATSAPP_DISPLAY = '{guard.COMPANY_DISPLAY}';", footer)
        self.assertFalse(guard.PERSONAL.search(guard.COMPANY_DISPLAY))


class FindPersonalTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.app = self.root / ".next" / "server" / "app"
        self.app.mkdir(parents=True)
        (self.root / "public").mkdir()
        (self.app / "index.html").write_text("<footer>WhatsApp +55 47 99178-7270</footer>", encoding="utf-8")
        (self.app / "index.rsc").write_text('1:["$","a",null,{"href":"https://wa.me/554791787270"}]', encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_main(self, *dirs: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = guard.main([str(self.root / d) for d in (dirs or guard.DEFAULT_DIRS)])
        return code, out.getvalue()

    def test_clean_build_passes(self) -> None:
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertIn("1 páginas", out)

    def test_hit_in_each_kind_of_published_file_fails_the_build(self) -> None:
        cases = {
            ".next/server/app/docs/x.html": "<p>WhatsApp (47) " + personal(sep9=" ") + "</p>",
            ".next/server/app/docs/x.rsc": '3:"(47) ' + personal(sep9="\\u00a0") + '"',
            ".next/server/app/llms.txt.body": "WhatsApp: +55 47 " + personal(),
            ".next/static/chunks/app.js": 'const w="https://wa.me/55' + "47" + personal(sep="") + '";',
            "public/openapi.json": '{"contact":{"telephone":"+55-47-' + personal() + '"}}',
            "public/.well-known/agent-card": '{"phone":"+55 (47) ' + personal() + '"}',
        }
        for rel, text in cases.items():
            with self.subTest(file=rel):
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("ok\n" + text + "\n", encoding="utf-8")
                code, out = self.run_main()
                self.assertEqual(code, 1, out)
                self.assertIn(f"{rel}:2", out)
                path.unlink()
        self.assertEqual(self.run_main()[0], 0)

    def test_eight_digit_company_whatsapp_in_published_files_fails_the_build(self) -> None:
        # #563: what valor.digital and the docs served before the fix, in each kind of file.
        cases = {
            ".next/server/app/index.html": "<footer>WhatsApp +55 47 " + short() + "</footer>",
            ".next/server/app/docs/x.html": '<script type="application/ld+json">{"telephone":"+55 47 ' + short() + '"}</script>',
            ".next/server/app/docs/x.rsc": '3:"+55\\u002047\\u0020' + short() + '"',
            ".next/server/app/llms.txt.body": "WhatsApp: (47) " + short(),
            ".next/static/chunks/app.js": 'const d="+55 47 ' + short() + '";',
            "public/openapi.json": '{"contact":{"telephone":"+55-47-' + short() + '"}}',
        }
        for rel, text in cases.items():
            with self.subTest(file=rel):
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                before = path.read_text(encoding="utf-8") if path.exists() else None
                path.write_text("ok\n" + text + "\n", encoding="utf-8")
                code, out = self.run_main()
                self.assertEqual(code, 1, out)
                self.assertIn("sem o nono dígito", out)
                self.assertIn(f"{rel}:2", out)
                self.assertIn(guard.COMPANY_DISPLAY, out)
                if before is None:
                    path.unlink()
                else:
                    path.write_text(before, encoding="utf-8")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertIn("sem o WhatsApp da empresa de 8 dígitos", out)

    def test_build_cache_and_binaries_are_not_read(self) -> None:
        cache = self.root / ".next" / "cache" / "old.html"
        cache.parent.mkdir(parents=True)
        cache.write_text(personal(), encoding="utf-8")
        (self.root / "public" / "icon.png").write_bytes(b"\x89PNG" + personal().encode())
        self.assertEqual(self.run_main()[0], 0)

    def test_nothing_built_is_a_failure(self) -> None:
        (self.app / "index.html").unlink()
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("nenhuma página", out)
        code, out = self.run_main(".next", "missing")
        self.assertEqual(code, 1)
        self.assertIn("pasta ausente", out)


class BuildWiringTest(unittest.TestCase):
    def test_the_build_runs_the_guard_after_next_build(self) -> None:
        build = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]["build"]
        steps = [s.strip() for s in build.split("&&")]
        self.assertIn("next build", steps)
        self.assertIn("python3 scripts/check-contact.py", steps)
        self.assertGreater(steps.index("python3 scripts/check-contact.py"), steps.index("next build"))
        self.assertEqual(guard.DEFAULT_DIRS, (".next", "public"))


if __name__ == "__main__":
    unittest.main()
