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

    def web_page_problems(self, where: str, graphs: list[dict]) -> list[str]:
        self.html = jsonld_page(where, graphs)
        return [p for p in seo.check_page(HOST + where, set()) if "WebPage" in p]

    def test_reference_page_is_held_to_the_web_page_rule(self) -> None:
        self.assertEqual(self.web_page_problems("/docs/api/authentication", []), ["/docs/api/authentication: 0 WebPage (esperado 1)"])
        self.assertEqual(self.web_page_problems("/docs/api/authentication", [web_page()]), [])
        en = "/en/docs/concepts/keyed-facts"
        self.assertEqual(self.web_page_problems(en, [web_page(en, dateModified=None)]),
                         [f"{en}: WebPage sem dateModified ISO 8601 com fuso (None)"])

    def test_guide_is_not_held_to_the_web_page_rule(self) -> None:
        self.assertEqual(self.web_page_problems("/docs/guides/claim", []), [])
        self.assertEqual(self.web_page_problems("/en/docs/guides/claim", []), [])

    def test_blank_image_alt_on_a_docs_page(self) -> None:
        self.html = page("/docs/api/x").replace("<body>", '<body><img src="/brand/valorbrain-symbol.svg" alt=""/>')
        self.assertIn("/docs/api/x: 1 <img> sem alt (/brand/valorbrain-symbol.svg)", seo.check_page(HOST + "/docs/api/x", set()))

    def test_footer_year_on_a_docs_page(self) -> None:
        self.html = page("/docs/api/x")
        self.assertTrue(any("rodapé sem © do ano corrente" in p for p in seo.check_page(HOST + "/docs/api/x", set())))

    def last_modified_problems(self, where: str, graphs: list[dict], last_modified: str | None) -> list[str]:
        seo.parse = lambda url: (dated_head(where, graphs, last_modified), "")
        return [p for p in seo.check_page(HOST + where, set()) if "Last-Modified" in p]

    def test_every_docs_page_is_held_to_the_last_modified_rule(self) -> None:
        guide = "/en/docs/guides/claim"
        pages = {"/docs/api/authentication": [web_page()],
                 "/en/docs/concepts/keyed-facts": [web_page("/en/docs/concepts/keyed-facts")],
                 guide: [tech_article(guide, dateModified="2026-12-08T17:13:02-03:00")]}
        for where, graphs in pages.items():
            with self.subTest(where=where):
                self.assertEqual(self.last_modified_problems(where, graphs, LAST_MODIFIED), [])
                self.assertEqual(self.last_modified_problems(where, graphs, None), [f"{where}: sem header Last-Modified"])
                found = self.last_modified_problems(where, graphs, "Tue, 08 Dec 2026 20:13:03 GMT")
                self.assertEqual(len(found), 1, found)
                self.assertIn("≠ dateModified do JSON-LD", found[0])


def identity_graph(lang: str = "pt-BR") -> dict:
    """The Organization + founder Person the root layout renders (identityJsonLd)."""
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": seo.ORGANIZATION_ID,
                "name": "ValorBrain",
                "url": "https://valorbrain.com.br",
                "logo": "https://valorbrain.com.br/icon.svg",
                "description": seo.ORGANIZATION_DESCRIPTION[lang],
                "email": seo.ORGANIZATION_EMAIL,
                "telephone": "+55 47 99178-7270",
                "contactPoint": [
                    {
                        "@type": "ContactPoint",
                        "contactType": "sales",
                        "email": seo.ORGANIZATION_EMAIL,
                        "telephone": "+55 47 99178-7270",
                    }
                ],
                "sameAs": ["https://github.com/ValorBrain"],
                "founder": {"@id": seo.FOUNDER_ID},
                "potentialAction": [
                    {
                        "@type": "RegisterAction",
                        "target": {"@type": "EntryPoint", "urlTemplate": seo.REGISTER_URL + ("?lang=en" if lang == "en" else "")},
                        "object": {"@type": "Service", "name": "ValorBrain"},
                    }
                ],
            },
            {
                "@type": "Person",
                "@id": seo.FOUNDER_ID,
                "name": "Gustavo Iucksh Santos",
                "url": "https://valorbrain.com.br/autor/gustavo-iucksh-santos/",
                "jobTitle": seo.FOUNDER_TITLE[lang],
                "sameAs": ["https://x.com/iucksh"],
                "worksFor": {"@id": seo.ORGANIZATION_ID},
            },
        ],
    }


IDENTITY_LINKS = {
    "mcp": seo.DISCOVERY["mcp"],
    "agent-card": "/.well-known/agent-card.json",
    "service-desc": "/openapi.json",
}


def identity_page(*, author: str | None = "ValorBrain", links: dict[str, str] | None = None,
                  graphs: list[dict] | None = None, lang: str = "pt-BR") -> str:
    import json

    links = IDENTITY_LINKS if links is None else links
    graphs = [identity_graph(lang)] if graphs is None else graphs
    head = "".join(f'<link rel="{rel}" href="{href}"/>' for rel, href in links.items())
    if author is not None:
        head += f'<meta name="author" content="{author}"/>'
    body = "".join(f'<script type="application/ld+json">{json.dumps(g)}</script>' for g in graphs)
    return f"<html><head>{head}</head><body>{body}<h1>x</h1></body></html>"


class IdentityTest(unittest.TestCase):
    def problems(self, html: str, where: str = "/docs/api/mcp-tools") -> list[str]:
        out: list[str] = []
        head = head_of(html)
        seo.check_identity(head, seo.nodes(head, where, out), where, out)
        return out

    def assertFlags(self, html: str, needle: str, where: str = "/docs/api/mcp-tools") -> None:
        found = self.problems(html, where)
        self.assertTrue(any(needle in p for p in found), found)

    def graph_with(self, org: dict | None = None, person: dict | None = None, lang: str = "pt-BR") -> dict:
        g = identity_graph(lang)
        if org is not None:
            g["@graph"][0] = {**g["@graph"][0], **org}
        if person is not None:
            g["@graph"][1] = {**g["@graph"][1], **person}
        return g

    def test_good_page_passes_in_both_languages(self) -> None:
        self.assertEqual(self.problems(identity_page()), [])
        self.assertEqual(self.problems(identity_page(lang="en"), "/en/docs/api/mcp-tools"), [])

    def test_home_and_404_paths_use_the_portuguese_title(self) -> None:
        self.assertEqual(self.problems(identity_page(), "/"), [])
        en_404 = "/en/docs/check-seo-missing-page (X-Forwarded-Proto: https)"
        self.assertEqual(self.problems(identity_page(lang="en"), en_404), [])

    def test_missing_or_blank_author(self) -> None:
        self.assertFlags(identity_page(author=None), 'sem <meta name="author">')
        self.assertFlags(identity_page(author="  "), 'sem <meta name="author">')

    def test_each_discovery_link_is_required(self) -> None:
        for rel in IDENTITY_LINKS:
            links = {r: h for r, h in IDENTITY_LINKS.items() if r != rel}
            self.assertFlags(identity_page(links=links), f'<link rel="{rel}"')

    def test_discovery_link_to_the_wrong_place(self) -> None:
        links = {**IDENTITY_LINKS, "service-desc": "https://valorbrain.valor.digital/openapi.json"}
        self.assertFlags(identity_page(links=links), '<link rel="service-desc"')

    def test_rel_list_with_several_values_counts(self) -> None:
        html = identity_page(links={}).replace(
            "<head>",
            '<head><link rel="mcp alternate" href="%s"/><link rel="agent-card" href="%s"/>'
            '<link rel="service-desc" href="%s"/>' % (seo.DISCOVERY["mcp"], seo.DISCOVERY["agent-card"], "/openapi.json"),
        )
        self.assertEqual(self.problems(html), [])

    def test_no_organization_or_two_of_them(self) -> None:
        only_person = {"@context": "https://schema.org", "@graph": [identity_graph()["@graph"][1]]}
        self.assertFlags(identity_page(graphs=[only_person]), "0 Organization")
        home_org = {"@context": "https://schema.org", **identity_graph()["@graph"][0]}
        self.assertFlags(identity_page(graphs=[identity_graph(), home_org]), "2 Organization")

    def test_organization_without_logo_email_or_sameas(self) -> None:
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"logo": ""})]), "sem name, url ou logo")
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"email": "x@y.z"})]), "Organization email")
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"sameAs": []})]), "Organization sem sameAs")
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"sameAs": ["github.com/x"]})]), "Organization sem sameAs")

    def test_organization_telephone_is_the_business_whatsapp(self) -> None:
        graph = self.graph_with()
        del graph["@graph"][0]["telephone"]
        self.assertFlags(identity_page(graphs=[graph]), "Organization telephone None")
        # #563: the JID (+554791787270) and the eight-digit form are not how the number is written.
        for other in ("", "+55 47 99178-7271", "+55-47-99178-7270", "(47) 99178-7270", "+554791787270", "+55 47 9178-7270"):
            with self.subTest(telephone=other):
                self.assertFlags(identity_page(graphs=[self.graph_with(org={"telephone": other})]), "Organization telephone")

    def test_organization_description_of_the_page_language(self) -> None:
        graph = self.graph_with()
        del graph["@graph"][0]["description"]
        self.assertFlags(identity_page(graphs=[graph]), "Organization description None")
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"description": ""})]), "Organization description")
        # Each language carries its own text: the other one is flagged on both hosts' paths.
        self.assertFlags(identity_page(lang="en"), "Organization description", "/docs/api/mcp-tools")
        self.assertFlags(identity_page(), "Organization description", "/en/docs/api/mcp-tools")
        self.assertEqual(len(set(seo.ORGANIZATION_DESCRIPTION.values())), 2)

    def test_organization_contact_point_with_email_and_whatsapp(self) -> None:
        good = identity_graph()["@graph"][0]["contactPoint"][0]
        single = self.graph_with(org={"contactPoint": good})
        self.assertEqual(self.problems(identity_page(graphs=[single])), [])
        graph = self.graph_with()
        del graph["@graph"][0]["contactPoint"]
        self.assertFlags(identity_page(graphs=[graph]), "sem contactPoint")
        for bad in (
            [],
            [{**good, "@type": "PostalAddress"}],
            [{k: v for k, v in good.items() if k != "@type"}],
            [{**good, "telephone": "+554791787270"}],
            [{**good, "telephone": ""}],
            [{k: v for k, v in good.items() if k != "telephone"}],
            [{**good, "email": "x@y.z"}],
            [{k: v for k, v in good.items() if k != "email"}],
            ["+55 47 99178-7270"],
        ):
            with self.subTest(contactPoint=bad):
                self.assertFlags(identity_page(graphs=[self.graph_with(org={"contactPoint": bad})]), "sem contactPoint")
        # One good ContactPoint among others is enough.
        other = {"@type": "ContactPoint", "contactType": "customer support", "email": "x@y.z"}
        self.assertEqual(self.problems(identity_page(graphs=[self.graph_with(org={"contactPoint": [other, good]})])), [])

    def test_organization_founder_must_be_the_person(self) -> None:
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"founder": None})]), "Organization founder")
        other = {"founder": {"@id": "https://valorbrain.com.br/#someone"}}
        self.assertFlags(identity_page(graphs=[self.graph_with(org=other)]), "Organization founder")

    def test_register_action(self) -> None:
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"potentialAction": []})]), "sem potentialAction RegisterAction")
        search = [{"@type": "SearchAction", "target": {"urlTemplate": "https://x/?q={q}"}}]
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"potentialAction": search})]), "RegisterAction")
        elsewhere = [{"@type": "RegisterAction", "target": {"urlTemplate": "https://example.com/register"}, "object": {}}]
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"potentialAction": elsewhere})]), "target.urlTemplate")
        no_object = [{"@type": "RegisterAction", "target": {"urlTemplate": seo.REGISTER_URL}}]
        self.assertFlags(identity_page(graphs=[self.graph_with(org={"potentialAction": no_object})]), "RegisterAction sem object")
        single = {"@type": "RegisterAction", "target": {"urlTemplate": seo.REGISTER_URL}, "object": {"@type": "Service"}}
        self.assertEqual(self.problems(identity_page(graphs=[self.graph_with(org={"potentialAction": single})])), [])

    def test_person_missing_or_twice(self) -> None:
        only_org = {"@context": "https://schema.org", "@graph": [identity_graph()["@graph"][0]]}
        self.assertFlags(identity_page(graphs=[only_org]), "0 Person")
        person = {"@context": "https://schema.org", **identity_graph()["@graph"][1]}
        self.assertFlags(identity_page(graphs=[identity_graph(), person]), "2 Person")

    def test_person_of_someone_else_is_not_the_founder(self) -> None:
        other = {"@id": "https://valorbrain.com.br/autor/outra-pessoa/#person"}
        self.assertFlags(identity_page(graphs=[self.graph_with(person=other)]), "0 Person")

    def test_person_fields(self) -> None:
        self.assertFlags(identity_page(graphs=[self.graph_with(person={"name": ""})]), "sem name")
        self.assertFlags(identity_page(graphs=[self.graph_with(person={"url": None})]), "sem url")
        self.assertFlags(identity_page(graphs=[self.graph_with(person={"sameAs": "https://x.com/iucksh"})]), "Person do fundador sem sameAs")
        self.assertFlags(identity_page(graphs=[self.graph_with(person={"worksFor": {"@id": "https://valor.digital/#organization"}})]), "worksFor")

    def test_job_title_of_the_other_language(self) -> None:
        self.assertFlags(identity_page(lang="en"), "jobTitle", "/docs/api/mcp-tools")
        self.assertFlags(identity_page(), "jobTitle", "/en/docs/api/mcp-tools")


YEAR = max(seo.current_years())
NOTICE = f"© {YEAR} ValorBrain · Documentação do ValorBrain"


def footer_page(phone: str | None = "+55 47 99178-7270", *, outside: str = "", notice: str = NOTICE) -> str:
    """A page whose <footer> has the notice, trust links, the mailto and the WhatsApp link (as the docs footer)."""
    links = "".join(f'<a href="{href}">{label}</a>' for label, href in seo.TRUST_LINKS.items())
    links += f'<a href="{seo.CONTACT_MAILTO}">valorbrain@valor.digital</a>'
    label = "WhatsApp" if phone is None else f"WhatsApp {phone}"
    links += f'<a href="{seo.CONTACT_WHATSAPP}">{label}</a>'
    return f"<html><body><main>{outside}</main><footer><p>{notice}</p><nav>{links}</nav></footer></body></html>"


class FooterTest(unittest.TestCase):
    def problems(self, html: str) -> list[str]:
        out: list[str] = []
        seo.check_footer_links(head_of(html), "/docs", out)
        return out

    def test_footer_with_the_telephone_passes(self) -> None:
        self.assertEqual(self.problems(footer_page()), [])
        # Spaces as React may write them (a line break, two spaces) still read as the same text.
        self.assertEqual(self.problems(footer_page("+55\n47  99178-7270")), [])

    def test_footer_must_show_the_organization_telephone(self) -> None:
        for phone in (None, "+55 47 99178-7271", "(47) 99178-7270", "+554791787270", "+55 47 9178-7270"):  # last: #563
            with self.subTest(phone=phone):
                found = self.problems(footer_page(phone))
                self.assertTrue(any("rodapé não mostra o telefone" in p for p in found), found)

    def test_telephone_outside_the_footer_does_not_count(self) -> None:
        found = self.problems(footer_page(None, outside="+55 47 99178-7270"))
        self.assertTrue(any("rodapé não mostra o telefone" in p for p in found), found)

    def test_telephone_inside_a_script_does_not_count(self) -> None:
        html = footer_page(None).replace("</nav>", "<script>var t='+55 47 99178-7270'</script></nav>")
        found = self.problems(html)
        self.assertTrue(any("rodapé não mostra o telefone" in p for p in found), found)

    def test_copyright_of_the_current_year_passes(self) -> None:
        self.assertEqual(self.problems(footer_page(notice=f"©{YEAR} ValorBrain")), [])
        self.assertEqual(self.problems(footer_page(notice=f"© 2019–{YEAR} ValorBrain")), [])
        self.assertEqual(self.problems(footer_page(notice=f"©\n  {YEAR} ValorBrain")), [])

    def test_footer_without_the_current_year(self) -> None:
        for notice in ("ValorBrain documentation", f"© {YEAR - 1} ValorBrain", f"Copyright {YEAR} ValorBrain",
                       f"ValorBrain {YEAR}", f"© {YEAR}0 ValorBrain", f"© {YEAR}–{YEAR - 1} ValorBrain"):
            with self.subTest(notice=notice):
                found = self.problems(footer_page(notice=notice))
                self.assertEqual(len(found), 1, found)
                self.assertIn("rodapé sem © do ano corrente", found[0])

    def test_copyright_outside_the_footer_does_not_count(self) -> None:
        found = self.problems(footer_page(notice="", outside=NOTICE))
        self.assertTrue(any("rodapé sem © do ano corrente" in p for p in found), found)

    def test_copyright_inside_a_script_does_not_count(self) -> None:
        html = footer_page(notice="<script>var c='%s'</script>" % NOTICE)
        found = self.problems(html)
        self.assertTrue(any("rodapé sem © do ano corrente" in p for p in found), found)

    def test_current_years_take_utc_and_brasilia(self) -> None:
        from datetime import datetime, timezone

        class NewYearsEve(datetime):
            """22:00 on Dec 31 in Brasília, already Jan 1 in UTC where CI builds."""

            @classmethod
            def now(cls, tz=None):
                return datetime(2027, 1, 1, 1, 0, tzinfo=timezone.utc).astimezone(tz)

        real, seo.datetime = seo.datetime, NewYearsEve
        try:
            self.assertEqual(seo.current_years(), {2026, 2027})
        finally:
            seo.datetime = real


class ImgAltTest(unittest.TestCase):
    def problems(self, body: str) -> list[str]:
        out: list[str] = []
        seo.check_img_alt(head_of(f"<html><body>{body}</body></html>"), "/docs", out)
        return out

    def test_every_image_named_passes(self) -> None:
        body = '<img src="/brand/valorbrain-symbol.svg" alt="ValorBrain" aria-hidden="true"/><img src="/a.png" alt="A"/>'
        self.assertEqual(self.problems(body), [])
        self.assertEqual(self.problems("<p>no images</p>"), [])

    def test_empty_blank_or_missing_alt(self) -> None:
        for img in ('<img src="/brand/valorbrain-symbol.svg" alt="" aria-hidden="true"/>',
                    '<img src="/a.png" alt="  "/>', '<img src="/a.png"/>'):
            with self.subTest(img=img):
                found = self.problems(img)
                self.assertEqual(len(found), 1, found)
                self.assertIn("<img> sem alt", found[0])

    def test_one_line_per_page_listing_each_image_once(self) -> None:
        body = '<img src="/b.svg" alt=""/><img src="/a.png" alt=""/><img src="/b.svg" alt=""/><img src="/c.png" alt="C"/>'
        found = self.problems(body)
        self.assertEqual(found, ["/docs: 2 <img> sem alt (/a.png, /b.svg)"])


def web_page(where: str = "/docs/api/authentication", **override) -> dict:
    """The WebPage webPageJsonLd renders for a docs page that is not a guide."""
    url = HOST + where
    node = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": url,
        "url": url,
        "name": "Autenticação",
        "inLanguage": seo.expected_lang(where),
        "dateModified": "2026-12-08T17:13:02-03:00",
        "isPartOf": {"@id": HOST + "/#website"},
    }
    for key, value in override.items():
        if value is None:
            node.pop(key, None)
        else:
            node[key] = value
    return node


def jsonld_page(where: str, graphs: list[dict], *, canonical: bool = True) -> str:
    import json

    head = f'<link rel="canonical" href="{HOST + where}"/>' if canonical else ""
    body = "".join(f'<script type="application/ld+json">{json.dumps(g)}</script>' for g in graphs)
    return f"<html><head>{head}</head><body>{body}<h1>x</h1></body></html>"


class WebPageTest(unittest.TestCase):
    def problems(self, graphs: list[dict], where: str = "/docs/api/authentication", canonical: bool = True) -> list[str]:
        out: list[str] = []
        head = head_of(jsonld_page(where, graphs, canonical=canonical))
        seo.check_web_page(head, seo.nodes(head, where, out), where, out)
        return out

    def assertFlags(self, graphs: list[dict], needle: str, where: str = "/docs/api/authentication") -> None:
        found = self.problems(graphs, where)
        self.assertEqual(len(found), 1, found)
        self.assertIn(needle, found[0])

    def test_good_page_passes_in_both_languages(self) -> None:
        self.assertEqual(self.problems([web_page()]), [])
        self.assertEqual(self.problems([web_page("/en/docs/api/authentication")], "/en/docs/api/authentication"), [])
        self.assertEqual(self.problems([web_page(dateModified="2026-12-08T20:13:02Z")]), [])

    def test_inside_a_graph_counts(self) -> None:
        node = web_page()
        del node["@context"]
        self.assertEqual(self.problems([{"@context": "https://schema.org", "@graph": [node]}]), [])

    def test_missing_or_twice(self) -> None:
        self.assertFlags([], "0 WebPage")
        self.assertFlags([web_page(), web_page()], "2 WebPage")

    def test_nested_web_page_of_an_article_is_not_one(self) -> None:
        article = {"@context": "https://schema.org", "@type": "TechArticle",
                   "mainEntityOfPage": {"@type": "WebPage", "@id": HOST + "/docs/api/authentication"}}
        self.assertFlags([article], "0 WebPage")

    def test_url_or_id_of_another_page(self) -> None:
        other = HOST + "/docs/api/x"
        self.assertFlags([web_page(url=other)], "url/@id")
        self.assertFlags([web_page(**{"@id": other + "#webpage"})], "url/@id")
        found = self.problems([web_page()], canonical=False)
        self.assertTrue(any("canonical ausente" in p for p in found), found)

    def test_without_name(self) -> None:
        self.assertFlags([web_page(name=None)], "WebPage sem name")
        self.assertFlags([web_page(name="  ")], "WebPage sem name")

    def test_language_of_the_other_page(self) -> None:
        self.assertFlags([web_page(inLanguage="en")], "inLanguage")
        self.assertFlags([web_page("/en/docs/api/authentication", inLanguage="pt-BR")], "inLanguage",
                         "/en/docs/api/authentication")

    def test_date_modified_missing_without_offset_or_not_a_date(self) -> None:
        for value in (None, "2026-12-08", "2026-12-08T17:13:02", "ontem", 20261208):
            with self.subTest(dateModified=value):
                self.assertFlags([web_page(dateModified=value)], "WebPage sem dateModified")


# web_page()'s dateModified, 2026-12-08T17:13:02-03:00, as the HTTP-date of a response header.
LAST_MODIFIED = "Tue, 08 Dec 2026 20:13:02 GMT"


def dated_head(where: str, graphs: list[dict], last_modified: str | None = LAST_MODIFIED):
    """The page as parse() hands it over: the HTML plus its Last-Modified response header."""
    head = head_of(jsonld_page(where, graphs))
    head.last_modified = last_modified
    return head


def tech_article(where: str, **dates: str) -> dict:
    url = HOST + where
    return {"@context": "https://schema.org", "@type": "TechArticle", "url": url,
            "mainEntityOfPage": {"@type": "WebPage", "@id": url}, **dates}


class LastModifiedTest(unittest.TestCase):
    def problems(self, last_modified: str | None, graphs: list[dict] | None = None,
                 where: str = "/docs/api/authentication") -> list[str]:
        out: list[str] = []
        head = dated_head(where, [web_page(where)] if graphs is None else graphs, last_modified)
        seo.check_last_modified(head, seo.nodes(head, where, out), where, out)
        return out

    def assertFlags(self, last_modified: str | None, needle: str, graphs: list[dict] | None = None) -> None:
        found = self.problems(last_modified, graphs)
        self.assertEqual(len(found), 1, found)
        self.assertIn(needle, found[0])

    def test_header_at_the_second_of_date_modified_passes(self) -> None:
        self.assertEqual(self.problems(LAST_MODIFIED), [])
        self.assertEqual(self.problems(LAST_MODIFIED, where="/en/docs/api/authentication"), [])
        self.assertEqual(self.problems(LAST_MODIFIED, [web_page(dateModified="2026-12-08T20:13:02Z")]), [])
        # An HTTP-date has no fraction of a second: the JSON-LD's is dropped, not rounded.
        self.assertEqual(self.problems(LAST_MODIFIED, [web_page(dateModified="2026-12-08T20:13:02.900Z")]), [])

    def test_missing_header(self) -> None:
        for value in (None, ""):
            with self.subTest(last_modified=value):
                self.assertEqual(self.problems(value), ["/docs/api/authentication: sem header Last-Modified"])

    def test_not_an_http_date_in_gmt(self) -> None:
        for value in ("2026-12-08T20:13:02Z", "Tue, 08 Dec 2026 17:13:02 -0300", "Tue, 08 Dec 2026 20:13:02 +0000",
                      "Tue, 08 Dec 2026 20:13:02 -0000", "Tue, 08 Dec 2026 20:13:02", "ontem"):
            with self.subTest(last_modified=value):
                self.assertFlags(value, "não é uma data HTTP em GMT")

    def test_another_second_hour_or_day(self) -> None:
        for value in ("Tue, 08 Dec 2026 20:13:03 GMT", "Tue, 08 Dec 2026 20:13:01 GMT",
                      "Tue, 08 Dec 2026 17:13:02 GMT", "Mon, 07 Dec 2026 20:13:02 GMT"):
            with self.subTest(last_modified=value):
                self.assertFlags(value, "≠ dateModified do JSON-LD (2026-12-08 20:13:02 UTC)")

    def test_newest_date_modified_of_the_page_counts(self) -> None:
        guide = "/docs/guides/claim"
        article = tech_article(guide, datePublished="2026-11-20T10:00:00-03:00",
                               dateModified="2026-12-08T17:13:02-03:00")
        older = web_page(guide, dateModified="2026-11-30T09:00:00-03:00")
        self.assertEqual(self.problems(LAST_MODIFIED, [article, older], guide), [])
        self.assertEqual(len(self.problems("Mon, 30 Nov 2026 12:00:00 GMT", [article, older], guide)), 1)

    def test_page_without_a_json_ld_date_is_held_only_to_the_header(self) -> None:
        # The WebPage and TechArticle rules flag the missing date; this one only asks for the header.
        undated = [web_page(dateModified=None)]
        self.assertEqual(self.problems(LAST_MODIFIED, undated), [])
        self.assertEqual(self.problems(None, undated), ["/docs/api/authentication: sem header Last-Modified"])
        self.assertFlags("ontem", "não é uma data HTTP em GMT", undated)


class ParseTest(unittest.TestCase):
    """parse() hands the page's Last-Modified response header to the checks."""

    def setUp(self) -> None:
        self._fetch_with_headers = seo.fetch_with_headers
        self.response: tuple[int, dict[str, str], bytes] = (0, {}, b"")
        seo.fetch_with_headers = lambda url, headers=None, follow=True: self.response

    def tearDown(self) -> None:
        seo.fetch_with_headers = self._fetch_with_headers

    def test_header_reaches_the_head(self) -> None:
        self.response = (200, {"Content-Type": "text/html; charset=utf-8", "Last-Modified": LAST_MODIFIED},
                         b"<html><body><h1>x</h1></body></html>")
        head, err = seo.parse(HOST + "/docs")
        self.assertEqual((head.last_modified, head.h1, err), (LAST_MODIFIED, ["x"], ""))

    def test_page_without_the_header(self) -> None:
        self.response = (200, {"Content-Type": "text/html"}, b"<html><body><h1>x</h1></body></html>")
        head, _ = seo.parse(HOST + "/docs")
        self.assertIsNone(head.last_modified)

    def test_error_not_html_or_unreachable(self) -> None:
        self.response = (404, {"Content-Type": "text/html", "Last-Modified": LAST_MODIFIED}, b"")
        self.assertEqual(seo.parse(HOST + "/docs/x"), (None, "404 text/html"))
        self.response = (200, {"Content-Type": "application/json"}, b"{}")
        self.assertEqual(seo.parse(HOST + "/docs"), (None, "200 application/json"))
        self.response = (0, {"error": "timed out"}, b"")
        self.assertEqual(seo.parse(HOST + "/docs"), (None, "0 timed out"))

    def test_fetch_keeps_its_status_type_body_shape(self) -> None:
        self.response = (200, {"Content-Type": "image/png"}, b"png")
        self.assertEqual(seo.fetch(HOST + "/og/home.png"), (200, "image/png", b"png"))
        self.response = (404, {}, b"")
        self.assertEqual(seo.fetch(HOST + "/x"), (404, "", b""))
        self.response = (0, {"error": "connection refused"}, b"")
        self.assertEqual(seo.fetch(HOST + "/x"), (0, "connection refused", b""))


class SameUrlTest(unittest.TestCase):
    def test_host_root_with_or_without_the_slash_is_one_url(self) -> None:
        self.assertTrue(seo.same_url(HOST + "/", HOST))
        self.assertTrue(seo.same_url(HOST, HOST + "/"))
        self.assertTrue(seo.same_url(HOST + "/docs/x", HOST + "/docs/x"))

    def test_only_the_empty_path_is_normalized(self) -> None:
        self.assertFalse(seo.same_url(HOST + "/docs/x/", HOST + "/docs/x"))
        self.assertFalse(seo.same_url(HOST + "/docs", HOST + "/"))
        self.assertFalse(seo.same_url("https://valorbrain.com.br/", HOST))
        self.assertFalse(seo.same_url(None, HOST))


def home_page(graphs: list[dict], *, img_alt: str = "ValorBrain") -> str:
    """The docs home as Next renders it: canonical without the root "/", the symbol, JSON-LD."""
    import json

    metas = "".join(f'<meta property="{k}" content="{v}"/>' for k, v in (
        ("og:title", "ValorBrain Docs"), ("og:description", DESCRIPTION), ("og:image", HOST + "/og/home.png")))
    blocks = "".join(f'<script type="application/ld+json">{json.dumps(g)}</script>' for g in graphs)
    return (f'<html lang="pt-BR"><head><link rel="canonical" href="{HOST}"/>{metas}</head><body>'
            f'<img src="/brand/valorbrain-symbol.svg" alt="{img_alt}" aria-hidden="true"/>{blocks}'
            f"<h1>Construa com o ValorBrain</h1></body></html>")


def home_web_page(**override) -> dict:
    return web_page("/", **{"@id": HOST + "/", "url": HOST + "/", "name": "ValorBrain Docs", **override})


class HomeTest(unittest.TestCase):
    """check_home holds the home to the img alt and dated WebPage rules of a docs page."""

    def setUp(self) -> None:
        self._parse, self._fetch = seo.parse, seo.fetch
        self.html, self.last_modified = "", None
        seo.parse = lambda url: (self.head(), "")
        seo.fetch = lambda url, headers=None, follow=True: (200, "image/png", b"")

    def head(self):
        head = head_of(self.html)
        head.last_modified = self.last_modified
        return head

    def tearDown(self) -> None:
        seo.parse, seo.fetch = self._parse, self._fetch

    def problems(self, needle: str) -> list[str]:
        out: list[str] = []
        seo.check_home(out)
        return [p for p in out if needle in p]

    def test_dated_web_page_of_the_root_passes(self) -> None:
        self.html = home_page([home_web_page()])
        self.assertEqual(self.problems("WebPage"), [])
        self.html = home_page([home_web_page(url=HOST, **{"@id": HOST})])
        self.assertEqual(self.problems("WebPage"), [])

    def test_home_without_web_page(self) -> None:
        self.html = home_page([])
        self.assertEqual(self.problems("WebPage"), ["/: 0 WebPage (esperado 1)"])

    def test_home_web_page_undated_in_english_or_of_another_page(self) -> None:
        self.html = home_page([home_web_page(dateModified=None)])
        self.assertEqual(self.problems("WebPage"), ["/: WebPage sem dateModified ISO 8601 com fuso (None)"])
        self.html = home_page([home_web_page(inLanguage="en")])
        self.assertEqual(self.problems("WebPage"), ["/: WebPage inLanguage 'en' (esperado 'pt-BR')"])
        self.html = home_page([home_web_page(url=HOST + "/docs", **{"@id": HOST + "/docs"})])
        self.assertEqual(len(self.problems("WebPage url/@id")), 1)

    def test_blank_image_alt_on_the_home(self) -> None:
        self.html = home_page([home_web_page()], img_alt="")
        self.assertEqual(self.problems("<img>"), ["/: 1 <img> sem alt (/brand/valorbrain-symbol.svg)"])
        self.html = home_page([home_web_page()])
        self.assertEqual(self.problems("<img>"), [])

    def test_home_is_held_to_the_last_modified_rule(self) -> None:
        self.html = home_page([home_web_page()])
        self.assertEqual(self.problems("Last-Modified"), ["/: sem header Last-Modified"])
        self.last_modified = LAST_MODIFIED
        self.assertEqual(self.problems("Last-Modified"), [])
        self.last_modified = "Wed, 09 Dec 2026 20:13:02 GMT"
        self.assertEqual(len(self.problems("≠ dateModified do JSON-LD")), 1)


class NotFoundAltTest(unittest.TestCase):
    """check_one_not_found holds both 404s to the img alt rule."""

    def setUp(self) -> None:
        self._fetch = seo.fetch
        self.html = ""
        seo.fetch = lambda url, headers=None, follow=True: (404, "text/html; charset=utf-8", self.html.encode())

    def tearDown(self) -> None:
        seo.fetch = self._fetch

    def problems(self, alt: str, path: str = "/docs/check-seo-pagina-inexistente") -> list[str]:
        self.html = (f'<html lang="{seo.expected_lang(path)}"><body>'
                     f'<img src="/brand/valorbrain-symbol.svg" alt="{alt}"/><h1>{seo.NOT_FOUND[path]}</h1></body></html>')
        out: list[str] = []
        seo.check_one_not_found(path, path, seo.NOT_FOUND[path], None, out)
        return [p for p in out if "<img>" in p]

    def test_blank_image_alt_on_each_404(self) -> None:
        for path in seo.NOT_FOUND:
            with self.subTest(path=path):
                self.assertEqual(self.problems("", path), [f"{path}: 1 <img> sem alt (/brand/valorbrain-symbol.svg)"])
                self.assertEqual(self.problems("ValorBrain", path), [])


class DiscoveryTargetsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.responses: dict[str, tuple[int, str, bytes]] = {}
        self._fetch = seo.fetch
        seo.fetch = lambda url, headers=None, follow=True: self.responses.get(url, (404, "text/html", b""))

    def tearDown(self) -> None:
        seo.fetch = self._fetch

    def run_check(self) -> list[str]:
        out: list[str] = []
        seo.check_discovery_targets(out)
        return out

    def test_both_served_as_json(self) -> None:
        for rel in seo.LOCAL_DISCOVERY:
            self.responses[seo.to_base(seo.DISCOVERY[rel])] = (200, "application/json; charset=utf-8", b"{}")
        self.assertEqual(self.run_check(), [])

    def test_missing_target_and_broken_json(self) -> None:
        card, spec = (seo.to_base(seo.DISCOVERY[rel]) for rel in seo.LOCAL_DISCOVERY)
        self.responses[card] = (200, "application/json", b"{")
        found = self.run_check()
        self.assertTrue(any("agent-card.json: JSON inválido" in p for p in found), found)
        self.assertTrue(any("openapi.json: 404" in p for p in found), found)

    def test_error_answered_as_json_is_not_served(self) -> None:
        card, spec = (seo.to_base(seo.DISCOVERY[rel]) for rel in seo.LOCAL_DISCOVERY)
        self.responses[card] = (404, "application/json", b'{"error": "not_found"}')
        self.responses[spec] = (200, "application/json", b"{}")
        found = self.run_check()
        self.assertTrue(any("agent-card.json: 404" in p for p in found), found)


STEPS = ["Make a key from the thing being done.", "Take the claim atomically.", "Mark the claim done."]


def howto(where: str, steps: list[str] | None = None, **override) -> dict:
    """A HowTo as lib/jsonld.tsx writes it, for the page at `where`."""
    url = HOST + where
    node = {
        "@context": "https://schema.org",
        "@type": "HowTo",
        "@id": f"{url}#howto",
        "name": "Claim an action before a scheduled agent runs it",
        "url": url,
        "inLanguage": seo.expected_lang(where),
        "step": [{"@type": "HowToStep", "position": i, "text": text} for i, text in enumerate(STEPS if steps is None else steps, 1)],
    }
    node.update(override)
    return {k: v for k, v in node.items() if v is not None}


def howto_page(where: str, graphs: list[dict], visible: list[str] | None = None) -> str:
    """A page with `graphs` as JSON-LD and `visible` (the steps by default) as an ordered list."""
    items = "".join(f"<li>{text}</li>" for text in (STEPS if visible is None else visible))
    return jsonld_page(where, graphs).replace("<h1>x</h1>", f"<h1>x</h1><ol>{items}</ol>")


class HowToTest(unittest.TestCase):
    def problems(self, where: str, graphs: list[dict], visible: list[str] | None = None) -> list[str]:
        out: list[str] = []
        head = head_of(howto_page(where, graphs, visible))
        seo.check_howto(head, seo.nodes(head, where, out), where, out)
        return out

    def assertFlags(self, where: str, graphs: list[dict], needle: str, visible: list[str] | None = None) -> None:
        found = self.problems(where, graphs, visible)
        self.assertEqual(len(found), 1, found)
        self.assertIn(needle, found[0])

    def test_good_page_passes_in_both_languages(self) -> None:
        for where in ("/docs/guides/claim", "/en/docs/guides/claim", "/en/docs/integrations/x"):
            with self.subTest(where=where):
                self.assertEqual(self.problems(where, [howto(where)]), [])

    def test_page_without_howto_passes(self) -> None:
        self.assertEqual(self.problems("/en/docs/guides/claim", []), [])

    def test_required_page_without_howto(self) -> None:
        where = "/en/docs/quickstart"
        self.assertEqual(self.problems(where, []), [f"{where}: sem HowTo (esperado 1, com 4 passos)"])

    def test_required_page_with_other_step_count(self) -> None:
        self.assertFlags("/en/docs/quickstart", [howto("/en/docs/quickstart")], "HowTo com 3 passos (esperado 4)")

    def test_page_without_steps_must_not_carry_one(self) -> None:
        where = "/en/docs/guides/claude-side-sessions-cant-write-dotclaude"
        self.assertEqual(self.problems(where, [howto(where)]), [f"{where}: HowTo numa página sem passos"])

    def test_fewer_than_three_steps(self) -> None:
        where = "/en/docs/guides/claim"
        self.assertFlags(where, [howto(where, STEPS[:2])], "HowTo com 2 passos (mínimo 3)")
        self.assertFlags(where, [howto(where, step=None)], "HowTo com 0 passos (mínimo 3)")

    def test_two_howtos(self) -> None:
        where = "/en/docs/guides/claim"
        self.assertFlags(where, [howto(where), howto(where)], "2 HowTo (esperado 1)")

    def test_id_url_language_and_name(self) -> None:
        where = "/en/docs/guides/claim"
        self.assertFlags(where, [howto(where, **{"@id": HOST + where})], "HowTo @id")
        self.assertFlags(where, [howto(where, url=HOST + "/en/docs/guides/other")], "HowTo url")
        self.assertFlags(where, [howto(where, inLanguage="pt-BR")], "HowTo inLanguage 'pt-BR' (esperado 'en')")
        self.assertFlags(where, [howto(where, name=" ")], "HowTo sem name")

    def test_step_type_position_and_text(self) -> None:
        where = "/en/docs/guides/claim"
        node = howto(where)
        node["step"][1]["position"] = 3
        self.assertFlags(where, [node], "HowToStep 2 com position 3")
        node = howto(where)
        node["step"][0]["@type"] = "ListItem"
        self.assertFlags(where, [node], "HowTo step 1 não é HowToStep")
        node = howto(where)
        node["step"][2]["text"] = ""
        self.assertFlags(where, [node], "HowToStep 3 sem text")

    def test_step_text_must_be_visible(self) -> None:
        where = "/en/docs/guides/claim"
        self.assertFlags(where, [howto(where)], "texto do HowToStep 3 não aparece visível", visible=STEPS[:2])

    def test_step_text_compared_without_whitespace(self) -> None:
        where = "/en/docs/guides/claim"
        visible = [STEPS[0].replace(" ", "\n  "), STEPS[1], STEPS[2]]
        self.assertEqual(self.problems(where, [howto(where)], visible), [])

    def test_step_name_and_url(self) -> None:
        where = "/en/docs/guides/claim"
        node = howto(where)
        node["step"][0].update(name="Build the claim key", url=f"{HOST + where}#1-build-the-claim-key")
        self.assertEqual(self.problems(where, [node], ["Build the claim key"] + STEPS), [])
        self.assertFlags(where, [node], "name do HowToStep 1 não aparece visível", visible=STEPS)
        node["step"][0]["url"] = HOST + "/en/docs/guides/other#1-build-the-claim-key"
        self.assertFlags(where, [node], "HowToStep 1 url", visible=["Build the claim key"] + STEPS)

    def test_check_page_runs_it_on_every_docs_page(self) -> None:
        parse = seo.parse
        try:
            for where in ("/en/docs/guides/claude-side-sessions-cant-write-dotclaude", "/docs/integrations/x"):
                with self.subTest(where=where):
                    html = howto_page(where, [howto(where, STEPS[:2])])
                    seo.parse = lambda url, html=html: (head_of(html), "")
                    found = [p for p in seo.check_page(HOST + where, set()) if "HowTo" in p]
                    self.assertEqual(len(found), 1, found)
        finally:
            seo.parse = parse


if __name__ == "__main__":
    unittest.main()
