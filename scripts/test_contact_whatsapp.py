#!/usr/bin/env python3
"""The docs link the company's WhatsApp, never a person's own phone (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'

The footer, the Organization telephone of the JSON-LD and check-seo.py carry the business number the
team answers. A personal number that comes back anywhere in the repo's text files fails here, before the
build; the build itself fails on one in what it publishes (check-contact.py, same pattern).
"""
from __future__ import annotations

import importlib.util
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUSINESS_URL = "https://wa.me/554791787270"
BUSINESS_DISPLAY = "+55 47 99178-7270"
# #563: the wa.me id is the account's JID, registered before the ninth digit: the phone without the 9
# after the area code. The text always carries the 9; the JID is never a way to write the number.
BUSINESS_JID = BUSINESS_URL.rsplit("/", 1)[1]


def load_script(name: str, module: str):
    spec = importlib.util.spec_from_file_location(module, ROOT / "scripts" / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The personal number in any spelling (with or without 55, spaces, dashes, parentheses, entities),
# the build guard's own pattern, so the source scan and the build fail on the same spellings.
CONTACT = load_script("check-contact.py", "check_contact")
PERSONAL = CONTACT.PERSONAL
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
    return load_script("check-seo.py", "check_seo")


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

    def test_no_file_outside_the_tests_writes_the_business_number_with_eight_digits(self):
        # #563: the tests write the wrong form on purpose; everything else carries the 9.
        hits = [f"{f.relative_to(ROOT).as_posix()}:{n}"
                for f in repo_files()
                if not (f.parent == ROOT / "scripts" and f.name.startswith("test_"))
                for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
                if CONTACT.company_8_digits(line)]
        self.assertEqual(hits, [])
        self.assertEqual(CONTACT.COMPANY_DISPLAY, BUSINESS_DISPLAY)

    def test_the_guard_catches_the_personal_number_however_it_is_written(self):
        # Pieces split again inside: the guard reads up to six non-digits between them as separators.
        parts = ("47", "9", "91" + "58", "21" + "70")
        for spelling in ("55" + "".join(parts), "+55 {} {}{}-{}".format(*parts), "({}) {} {}-{}".format(*parts)):
            self.assertRegex(spelling, PERSONAL)
        self.assertNotRegex(BUSINESS_URL, PERSONAL)
        self.assertNotRegex(BUSINESS_DISPLAY, PERSONAL)

    def test_footer_and_seo_check_carry_the_business_number(self):
        footer = (ROOT / "components" / "site-footer.tsx").read_text(encoding="utf-8")
        self.assertIn(f"const WHATSAPP_URL = '{BUSINESS_URL}';", footer)
        self.assertIn(f"const WHATSAPP_DISPLAY = '{BUSINESS_DISPLAY}';", footer)
        phone = re.sub(r"\D", "", BUSINESS_DISPLAY)
        self.assertRegex(phone, r"^55\d{2}9\d{8}$")  # 55 + area code + nine digits starting with 9
        self.assertEqual(phone[:4] + phone[5:], BUSINESS_JID)  # #563: the JID is the phone without that 9
        self.assertNotEqual(phone, BUSINESS_JID)
        self.assertEqual(load_check_seo().CONTACT_WHATSAPP, BUSINESS_URL)

    def test_organization_telephone_is_the_footer_number_word_for_word(self):
        # The audit counts the schema telephone only when the page shows the same text (the footer).
        jsonld = (ROOT / "lib" / "jsonld.tsx").read_text(encoding="utf-8")
        self.assertIn(f"export const ORGANIZATION_TELEPHONE = '{BUSINESS_DISPLAY}';", jsonld)
        identity = jsonld[jsonld.index("export function identityJsonLd"):]
        organization = identity[:identity.index("'@type': 'Person'")]
        self.assertRegex(organization, r"\n\s+telephone: ORGANIZATION_TELEPHONE,\n")
        self.assertEqual(load_check_seo().ORGANIZATION_TELEPHONE, BUSINESS_DISPLAY)

    def test_organization_contact_point_and_description_are_rendered(self):
        # check-seo reads the built pages; this ties the source to what it expects.
        jsonld = (ROOT / "lib" / "jsonld.tsx").read_text(encoding="utf-8")
        identity = jsonld[jsonld.index("export function identityJsonLd"):]
        organization = identity[:identity.index("'@type': 'Person'")]
        self.assertRegex(organization, r"\n\s+description: t\.description,\n")
        self.assertRegex(
            organization,
            r"\n\s+contactPoint: \[\n\s+\{ '@type': 'ContactPoint', contactType: 'sales', email: ORGANIZATION_EMAIL, "
            r"telephone: ORGANIZATION_TELEPHONE \},\n\s+\],\n",
        )
        by_lang = jsonld[jsonld.index("const IDENTITY_BY_LANG"):jsonld.index("export type IdentityLang")]
        for lang, text in load_check_seo().ORGANIZATION_DESCRIPTION.items():
            block = by_lang[by_lang.index(f"{lang!r}:" if lang != "en" else "\n  en:"):]
            self.assertIn(f"'{text}'", block[:block.index("register:")], lang)


if __name__ == "__main__":
    unittest.main()
