#!/usr/bin/env python3
"""Tests for the generated share image check of check-seo.py (stdlib unittest, no network).

    python3 -m unittest discover -s scripts -p 'test_*.py'

Pages are parsed from inline HTML; the image fetch and the page fetch are replaced by fakes.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-seo.py"
_spec = importlib.util.spec_from_file_location("check_seo", SCRIPT)
seo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seo)

HOST = seo.CANONICAL
TITLE = "Keyed facts"
DESCRIPTION = "A value with a stable key, a date and who decided it."
ALT = f"ValorBrain docs card: {TITLE}. {DESCRIPTION}"


def page(where: str, *, image: str | None = None, alt: str | None = ALT, twitter_alt: str | None = "same",
         twitter_image: str | None = "same", size: tuple[str, str] | None = ("1200", "630"),
         h1: str | None = TITLE, description: str | None = DESCRIPTION) -> str:
    """HTML of a docs page that shares the generated image, with each meta overridable."""
    image = image if image is not None else HOST + seo.generated_image_path(where)
    metas = [f'<meta property="og:image" content="{image}"/>']
    if description is not None:
        metas.append(f'<meta name="description" content="{description}"/>')
    if size:
        metas += [f'<meta property="og:image:width" content="{size[0]}"/>',
                  f'<meta property="og:image:height" content="{size[1]}"/>']
    if alt is not None:
        metas.append(f'<meta property="og:image:alt" content="{alt}"/>')
    if twitter_image is not None:
        metas.append(f'<meta name="twitter:image" content="{image if twitter_image == "same" else twitter_image}"/>')
    if twitter_alt is not None:
        metas.append(f'<meta name="twitter:image:alt" content="{alt if twitter_alt == "same" else twitter_alt}"/>')
    body = f"<h1>{h1}</h1>" if h1 is not None else ""
    return f"<html><head>{''.join(metas)}</head><body>{body}</body></html>"


def head_of(html: str):
    head = seo.Head()
    head.feed(html)
    return head


class GeneratedAltTest(unittest.TestCase):
    def setUp(self) -> None:
        self.images_ok = True
        self._image_ok = seo.image_ok
        seo.image_ok = lambda url: self.images_ok

    def tearDown(self) -> None:
        seo.image_ok = self._image_ok

    def problems(self, html: str, where: str = "/en/docs/concepts/keyed-facts") -> list[str]:
        out: list[str] = []
        seo.check_generated_alt(head_of(html), where, out)
        return out

    def test_image_path_of_each_language(self) -> None:
        self.assertEqual(seo.generated_image_path("/docs"), "/og/docs/image.png")
        self.assertEqual(seo.generated_image_path("/docs/api/auth"), "/og/docs/api/auth/image.png")
        self.assertEqual(seo.generated_image_path("/en/docs"), "/en/og/docs/image.png")
        self.assertEqual(seo.generated_image_path("/en/docs/guides/claim"), "/en/og/docs/guides/claim/image.png")

    def test_generated_pattern(self) -> None:
        for path in ("/og/docs/image.png", "/og/docs/a/b/image.png", "/en/og/docs/guides/claim/image.png"):
            self.assertTrue(seo.GENERATED_IMAGE.match(path), path)
        for path in ("/guides/claim-pt.png", "/og/home.png", "/og/docs/a/card.png", "/fr/og/docs/image.png"):
            self.assertFalse(seo.GENERATED_IMAGE.match(path), path)

    def test_good_page_passes_in_both_languages(self) -> None:
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts")), [])
        pt = "Card das docs do ValorBrain: Keyed facts. Um valor com chave estável."
        html = page("/docs/concepts/keyed-facts", alt=pt, description="Um valor com chave estável.")
        self.assertEqual(self.problems(html, "/docs/concepts/keyed-facts"), [])

    def test_missing_alt(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=None, twitter_alt=None))
        self.assertEqual(len(found), 1)
        self.assertIn("sem og:image:alt", found[0])

    def test_blank_alt(self) -> None:
        self.assertIn("sem og:image:alt", " ".join(self.problems(page("/en/docs/concepts/keyed-facts", alt="  "))))

    def test_missing_twitter_alt(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", twitter_alt=None))
        self.assertEqual(len(found), 1)
        self.assertIn("twitter:image:alt None", found[0])

    def test_different_twitter_alt(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", twitter_alt="ValorBrain docs card: Keyed facts."))
        self.assertEqual(len(found), 1)
        self.assertIn("≠ og:image:alt", found[0])

    def test_alt_of_421(self) -> None:
        start = f"ValorBrain docs card: {TITLE}. "
        body = "x" * (seo.SHARE_ALT_MAX + 1 - len(start))
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=start + body, description=body))
        self.assertEqual(len(found), 1)
        self.assertIn("421 caracteres", found[0])

    def test_alt_of_420_passes(self) -> None:
        start = f"ValorBrain docs card: {TITLE}. "
        body = "x" * (seo.SHARE_ALT_MAX - len(start))
        alt = start + body
        self.assertEqual(len(alt), seo.SHARE_ALT_MAX)
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts", alt=alt, description=body)), [])

    def test_alt_without_the_title(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt="ValorBrain docs card"))
        self.assertEqual(len(found), 1)
        self.assertIn("não traz o título", found[0])

    def test_title_compared_with_spaces_collapsed(self) -> None:
        html = page("/en/docs/concepts/keyed-facts", h1="Keyed\n   facts")
        self.assertEqual(self.problems(html), [])

    def test_alt_compared_with_spaces_collapsed(self) -> None:
        alt = f"ValorBrain docs card: Keyed  facts. {DESCRIPTION}"
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts", alt=alt)), [])

    def test_label_of_the_other_language(self) -> None:
        pt_label = f"Card das docs do ValorBrain: {TITLE}. {DESCRIPTION}"
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=pt_label))
        self.assertEqual(len(found), 1)
        self.assertIn("não é o que a imagem gerada desenha", found[0])
        found = self.problems(page("/docs/concepts/keyed-facts", alt=ALT), "/docs/concepts/keyed-facts")
        self.assertEqual(len(found), 1)
        self.assertIn("não é o que a imagem gerada desenha", found[0])

    def test_alt_without_the_description(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=f"ValorBrain docs card: {TITLE}"))
        self.assertEqual(len(found), 1)
        self.assertIn("não é o que a imagem gerada desenha", found[0])

    def test_description_compared_with_spaces_collapsed(self) -> None:
        html = page("/en/docs/concepts/keyed-facts", description="A value with a stable key,\n  a date and who decided it.")
        self.assertEqual(self.problems(html), [])

    def test_page_without_description_shares_the_title_alone(self) -> None:
        alt = f"ValorBrain docs card: {TITLE}"
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts", alt=alt, description=None)), [])

    def test_title_that_ends_a_sentence_takes_no_extra_period(self) -> None:
        title = "What does the agent remember?"
        good = f"ValorBrain docs card: {title} {DESCRIPTION}"
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts", alt=good, h1=title)), [])
        doubled = f"ValorBrain docs card: {title}. {DESCRIPTION}"
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=doubled, h1=title))
        self.assertEqual(len(found), 1)
        self.assertIn("não é o que a imagem gerada desenha", found[0])

    def test_long_alt_cut_like_a_card(self) -> None:
        start = f"ValorBrain docs card: {TITLE}."
        rest = " Second sentence that would not fit. " + "word " * 90
        html = page("/en/docs/concepts/keyed-facts", alt=start, description=rest.strip())
        self.assertEqual(self.problems(html), [])
        cut = f"ValorBrain docs card: {TITLE}. Second sentence…"
        self.assertEqual(self.problems(page("/en/docs/concepts/keyed-facts", alt=cut, description=rest.strip())), [])

    def test_short_alt_is_not_a_cut(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", alt=f"ValorBrain docs card: {TITLE}."))
        self.assertEqual(len(found), 1)
        self.assertIn("não é o que a imagem gerada desenha", found[0])

    def test_page_without_h1(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", h1=None))
        self.assertEqual(len(found), 1)
        self.assertIn("sem <h1>", found[0])

    def test_size_missing_or_wrong(self) -> None:
        for size in (None, ("1200", "600")):
            found = self.problems(page("/en/docs/concepts/keyed-facts", size=size))
            self.assertEqual(len(found), 1, size)
            self.assertIn("width/height", found[0])

    def test_image_of_another_page(self) -> None:
        other = HOST + "/en/og/docs/concepts/sessions/image.png"
        found = self.problems(page("/en/docs/concepts/keyed-facts", image=other))
        self.assertEqual(len(found), 1)
        self.assertIn("não é a imagem gerada desta página", found[0])

    def test_twitter_image_differs(self) -> None:
        found = self.problems(page("/en/docs/concepts/keyed-facts", twitter_image=HOST + "/og/home.png"))
        self.assertEqual(len(found), 1)
        self.assertIn("twitter:image ", found[0])

    def test_image_not_served(self) -> None:
        self.images_ok = False
        found = self.problems(page("/en/docs/concepts/keyed-facts"))
        self.assertEqual(len(found), 1)
        self.assertIn("não responde 200", found[0])


class CheckPageWiringTest(unittest.TestCase):
    """check_page runs the generated image check on every docs page, guide or not, and only there."""

    def setUp(self) -> None:
        self._parse, self._image_ok = seo.parse, seo.image_ok
        seo.image_ok = lambda url: True
        self.html = ""
        seo.parse = lambda url: (head_of(self.html), "")

    def tearDown(self) -> None:
        seo.parse, seo.image_ok = self._parse, self._image_ok

    def alt_problems(self, where: str) -> list[str]:
        return [p for p in seo.check_page(HOST + where, set()) if "image" in p]

    def test_reference_page_without_alt(self) -> None:
        self.html = page("/docs/api/authentication", alt=None, twitter_alt=None)
        found = self.alt_problems("/docs/api/authentication")
        self.assertTrue(any("sem og:image:alt" in p for p in found), found)

    def test_reference_page_with_alt(self) -> None:
        self.html = page("/en/docs/api/authentication")
        self.assertEqual(self.alt_problems("/en/docs/api/authentication"), [])

    def test_page_without_og_image(self) -> None:
        self.html = "<html><body><h1>x</h1></body></html>"
        self.assertIn("/docs/api/x: sem og:image", seo.check_page(HOST + "/docs/api/x", set()))

    def test_card_page_is_not_held_to_the_generated_rule(self) -> None:
        self.html = page("/docs/api/x", image=HOST + "/guides/x-pt.png", alt=None, twitter_alt=None, size=None)
        self.assertEqual(self.alt_problems("/docs/api/x"), [])


if __name__ == "__main__":
    unittest.main()
