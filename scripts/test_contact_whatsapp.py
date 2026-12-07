#!/usr/bin/env python3
"""The docs link the company's WhatsApp, never a person's own phone (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'

The footer and check-seo.py carry the business number the team answers. A personal number that comes
back anywhere in the repo's text files fails here, before the build.
"""
from __future__ import annotations

import importlib.util
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUSINESS_URL = "https://wa.me/554791787270"
BUSINESS_DISPLAY = "+55 47 9178-7270"
# The personal number in any spelling (with or without 55, spaces, dashes, parentheses),
# written in pieces so this file never matches itself.
PERSONAL = re.compile(r"9\D{0,3}9158\D{0,3}2170")
TEXT = {".ts", ".tsx", ".js", ".mjs", ".py", ".md", ".mdx", ".json", ".yml", ".yaml", ".html", ".txt", ".css"}
SKIP_DIRS = {"node_modules", "__pycache__", "out", "build"}


def repo_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for name in filenames:
            if name.startswith(".") or Path(name).suffix not in TEXT:
                continue
            yield Path(dirpath, name)


def load_check_seo():
    spec = importlib.util.spec_from_file_location("check_seo", ROOT / "scripts" / "check-seo.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ContactWhatsapp(unittest.TestCase):
    def test_the_personal_number_is_nowhere_in_the_repo(self):
        files = list(repo_files())
        names = {f.relative_to(ROOT).as_posix() for f in files}
        self.assertLessEqual({"components/site-footer.tsx", "scripts/check-seo.py"}, names)  # the scan saw them
        hits = [f"{f.relative_to(ROOT).as_posix()}:{n}"
                for f in files
                for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
                if PERSONAL.search(line)]
        self.assertEqual(hits, [])

    def test_the_guard_catches_the_personal_number_however_it_is_written(self):
        parts = ("47", "9", "9158", "2170")
        for spelling in ("55" + "".join(parts), "+55 {} {}{}-{}".format(*parts), "({}) {} {}-{}".format(*parts)):
            self.assertRegex(spelling, PERSONAL)
        self.assertNotRegex(BUSINESS_URL, PERSONAL)
        self.assertNotRegex(BUSINESS_DISPLAY, PERSONAL)

    def test_footer_and_seo_check_carry_the_business_number(self):
        footer = (ROOT / "components" / "site-footer.tsx").read_text(encoding="utf-8")
        self.assertIn(f"const WHATSAPP_URL = '{BUSINESS_URL}';", footer)
        self.assertIn(f"const WHATSAPP_DISPLAY = '{BUSINESS_DISPLAY}';", footer)
        self.assertEqual(re.sub(r"\D", "", BUSINESS_DISPLAY), BUSINESS_URL.rsplit("/", 1)[1])
        self.assertEqual(load_check_seo().CONTACT_WHATSAPP, BUSINESS_URL)


if __name__ == "__main__":
    unittest.main()
