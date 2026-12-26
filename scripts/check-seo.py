#!/usr/bin/env python3
"""Structured data and share tags the GEO audit reads, on every page.

  python3 scripts/check-seo.py [BASE_URL]   (default http://127.0.0.1:3012)

Home (/): one canonical, og:title, og:description and an og:image that answers
200 image/*; JSON-LD with an Organization (name, url, logo), a WebSite whose
publisher points at that Organization's @id and the same dated WebPage as a
docs page that is not a guide (below), in pt-BR.

Every docs page in the sitemap (pt and en): every JSON-LD block parses, and
there is a BreadcrumbList with at least two items, positions 1..n, every item
an absolute URL on the canonical host that is in the sitemap (or the home),
every page of the sitemap above it by URL in between, the last one equal to
the page's own canonical.

Every guide (/docs/guides/<slug>, /en/docs/guides/<slug>): one TechArticle
with headline, inLanguage of the page, url and mainEntityOfPage equal to the
canonical, datePublished <= dateModified (ISO 8601 with offset), author and
publisher the Organization (@id, name, url, logo); an image equal to the
page's og:image, which answers 200 image/* (the guide's card when it embeds
one, else the generated image); when it is the card (under /guides/), an
og:image:alt and an equal twitter:image:alt of at most 420 characters (X's
limit) that start the card's alt on the page; Open Graph marks the guide as
an article and repeats those dates in article:published_time and
article:modified_time; and a visible <time> with datePublished, plus one with
dateModified when it falls on a later day in Brasília. A guide that carries
FAQPage JSON-LD has one such node, and every Question name and acceptedAnswer
text appears in the visible text of the same page.

Every docs page that is not a guide, and the home: one WebPage with url and @id
equal to the canonical (the host with or without its root "/" is one URL), a
name, inLanguage of the page and a dateModified in ISO 8601 with an offset
(the freshness signal the Agent Readiness audit reads from JSON-LD; guides
carry theirs on the TechArticle).

Home and every docs page: a Last-Modified response header, an HTTP-date in GMT
(RFC 9110), at the same second as the newest dateModified of the page's JSON-LD
(the freshness signal the audit reads from the response headers; one date per
page, so the header, the JSON-LD and the sitemap agree).

Every docs page has an og:image. A page that shares the generated image
(/og/docs/<slug>/image.png, /en/og/docs/<slug>/image.png: every page without a
card) shares its own page's image, 1200x630 in og:image:width/height, which
answers 200 image/*, the same twitter:image, and an og:image:alt of at most
420 characters that says what the image draws: the card label of the page's
language, its <h1> and its meta description, whole or cut like a card's alt;
twitter:image:alt is equal.

Home and every docs page: the <footer> links to Sobre, Contato and Privacidade
and has the mailto and the WhatsApp link (two contact signals for the audit),
and its text shows the Organization telephone as the JSON-LD writes it (the
Agent Readiness audit counts a schema telephone only when the page shows it)
and a copyright notice of the current year, "© <year>" (the audit's freshness
signal from the site footer). Every <img> on the home, every docs page and
both 404s has a non-empty alt (the audit counts an empty alt as a missing one, even on a
decorative image hidden from screen readers).

Home, every docs page and both 404s (authorship and agent discovery, the
E-E-A-T and agent-skill-exposure signals of the Agent Readiness audit): a
non-empty <meta name="author">; <link rel="mcp">, <link rel="agent-card"> and
<link rel="service-desc"> to the MCP server card, this host's agent card and
its OpenAPI document; exactly one Organization with the shared @id, name, url,
logo, the description of the page's language, the contact email and telephone (also as
a sales ContactPoint), sameAs profiles, founder pointing at the founder's
Person and a RegisterAction whose target has a urlTemplate on the sign-up
page; exactly one Person with the founder's @id, name, url, sameAs, worksFor
the Organization and the jobTitle of the page's language. The agent card and
the OpenAPI document answer 200 JSON.

<html lang> of the language of the page: pt-BR on the home and /docs, en on
/en/docs (screen readers and crawlers read the document's language from it).

A missing page inside /docs and /en/docs: 404 text/html, the language's
<html lang> (not Next's bare error document, <html id="__next_error__">), the
docs footer and an <h1> in that language, inside the layout's main grid area
([grid-area:main]; outside it the grid puts the 404 beside the header).

Exit 1 on any failure, listing each one.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlparse, urlunparse

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3012").rstrip("/")
CANONICAL = "https://docs.valorbrain.com.br"
UA = "valorbrain-docs-seocheck/1.0"
LOC = re.compile(r"<loc>([^<]+)</loc>")
TRUST_LINKS = {
    "Sobre": "https://valorbrain.com.br/about/",
    "Contato": "https://valorbrain.com.br/contact/",
    "Privacidade": "https://valorbrain.com.br/legal/privacy/",
}
CONTACT_MAILTO = "mailto:valorbrain@valor.digital"
# The public sales WhatsApp (valorbrain.com.br src/content/sales-channels.ts): the company's business
# number, the one the team answers. With the mailto it makes the two contact signals the GEO audit asks for.
CONTACT_WHATSAPP = "https://wa.me/554791787270"
ORGANIZATION_ID = "https://valorbrain.com.br/#organization"
ORGANIZATION_EMAIL = "valorbrain@valor.digital"
# The business WhatsApp (CONTACT_WHATSAPP) as the footer shows it; ORGANIZATION_TELEPHONE in lib/jsonld.tsx.
ORGANIZATION_TELEPHONE = "+55 47 99178-7270"
# The description valorbrain.com.br / valorbrain.si give the same @id, per language (IDENTITY_BY_LANG in
# lib/jsonld.tsx). With it and the ContactPoint the Organization has 6 of the 7 fields the Agent Readiness
# schema-completeness counts (86%, "strong"); without them it had 4 (57%, page score 55).
ORGANIZATION_DESCRIPTION = {
    "pt-BR": "Company Brain para pessoas e agentes de IA: a memória compartilhada que faz o trabalho continuar"
    " quando a pessoa, o agente ou o modelo muda.",
    "en": "Company Brain for people and AI agents: the shared memory that keeps work moving when the person,"
    " the agent or the model changes.",
}
# Same @id as the Person valorbrain-site publishes (identityJsonLd in lib/jsonld.tsx).
FOUNDER_ID = "https://valorbrain.com.br/autor/gustavo-iucksh-santos/#person"
FOUNDER_TITLE = {"pt-BR": "Fundador do ValorBrain", "en": "Founder of ValorBrain"}
REGISTER_URL = "https://valorbrain.valor.digital/auth/register"
# rel -> absolute href (DISCOVERY_LINKS in components/root-document.tsx).
DISCOVERY = {
    "mcp": "https://valorbrain.valor.digital/.well-known/mcp/server-card.json",
    "agent-card": CANONICAL + "/.well-known/agent-card.json",
    "service-desc": CANONICAL + "/openapi.json",
}
# Served by this build (the MCP server card is the SaaS's, outside the build under test).
LOCAL_DISCOVERY = ("agent-card", "service-desc")
GUIDE = re.compile(r"^(/en)?/docs/guides/[^/]+$")
# A guide's card lives in public/guides/; the generated share image under /og/.
CARD_DIR = "/guides/"
# X takes at most 420 characters in twitter:image:alt (SHARE_ALT_MAX in lib/guide-card.ts).
SHARE_ALT_MAX = 420
# The image app/og/docs and app/en/og/docs render for a page, and its size
# (DOCS_OG_SIZE in lib/og.tsx).
GENERATED_IMAGE = re.compile(r"^(/en)?/og/docs(/[^?#]*)?/image\.png$")
GENERATED_SIZE = ("1200", "630")
# What the alt calls the generated image, per <html lang> (ALT_PREFIX in lib/og.tsx).
GENERATED_ALT_LABEL = {"pt-BR": "Card das docs do ValorBrain", "en": "ValorBrain docs card"}
BRASILIA = timezone(timedelta(hours=-3))  # no DST since 2019
# "© 2026" as the footer writes it (SiteFooter in components/site-footer.tsx); a range counts by its end
# year, as the audit reads it.
COPYRIGHT_YEAR = re.compile(r"©\s*((?:19|20)\d{2})(?!\d)(?:\s*[-–—]\s*((?:19|20)\d{2})(?!\d))?")
# A path no docs page will ever have, per language, and the <h1> its 404 shows.
NOT_FOUND = {
    "/docs/check-seo-pagina-inexistente": "Página não encontrada",
    "/en/docs/check-seo-missing-page": "Page not found",
}
FAQ_REQUIRED = {
    "/docs/guides/claude-dispatch-retirement-what-to-save": 6,
    "/en/docs/guides/claude-dispatch-retirement-what-to-save": 6,
    "/docs/guides/mcp-skills-which-team-sessions-load-them": 6,
    "/en/docs/guides/mcp-skills-which-team-sessions-load-them": 6,
    "/docs/guides/team-mcp-server-different-version-on-each-machine": 5,
    "/en/docs/guides/team-mcp-server-different-version-on-each-machine": 5,
    "/docs/guides/mcp-tool-allowed-on-your-machine-denied-in-ci": 5,
    "/en/docs/guides/mcp-tool-allowed-on-your-machine-denied-in-ci": 5,
    "/docs/guides/mcp-server-same-name-personal-and-project-config": 5,
    "/en/docs/guides/mcp-server-same-name-personal-and-project-config": 5,
    "/docs/guides/mcp-json-in-a-parent-folder-starts-its-servers": 5,
    "/en/docs/guides/mcp-json-in-a-parent-folder-starts-its-servers": 5,
    "/docs/guides/mcp-server-instructions-what-the-agent-reads": 5,
    "/en/docs/guides/mcp-server-instructions-what-the-agent-reads": 5,
    "/docs/guides/characters-per-token-claude": 4,
    "/en/docs/guides/characters-per-token-claude": 4,
    "/docs/guides/claude-code-denied-mcp-server-still-sends-instructions": 4,
    "/en/docs/guides/claude-code-denied-mcp-server-still-sends-instructions": 4,
}
# Pages whose procedure must be published as a HowTo (`howto` in the frontmatter, steps read from
# the page by lib/howto.ts), with their number of steps, and pages that hold no procedure and must
# not carry one: a HowTo with no real steps behind it is worse than none.
HOWTO_REQUIRED = {
    "/docs/guides/scheduled-agent-ran-twice-claim-before-side-effects": 6,
    "/en/docs/guides/scheduled-agent-ran-twice-claim-before-side-effects": 6,
    "/docs/guides/size-memory-layer-for-agent-team": 5,
    "/en/docs/guides/size-memory-layer-for-agent-team": 5,
    "/docs/integrations/claude-code": 4,
    "/en/docs/integrations/claude-code": 4,
    "/docs/quickstart": 4,
    "/en/docs/quickstart": 4,
    "/docs/guides/scoped-token-one-collection-read-another-write": 5,
    "/en/docs/guides/scoped-token-one-collection-read-another-write": 5,
    "/docs/guides/org-claude-md-changes-running-sessions": 3,
    "/en/docs/guides/org-claude-md-changes-running-sessions": 3,
    "/docs/guides/agents-md-size-limit-what-codex-cuts": 3,
    "/en/docs/guides/agents-md-size-limit-what-codex-cuts": 3,
    "/docs/guides/claude-code-auto-memory-what-the-team-does-not-get": 3,
    "/en/docs/guides/claude-code-auto-memory-what-the-team-does-not-get": 3,
    "/docs/guides/mcp-tool-result-too-large-what-the-model-sees": 3,
    "/en/docs/guides/mcp-tool-result-too-large-what-the-model-sees": 3,
    "/docs/guides/agent-remembers-old-tool-call-mcp-schema-change": 3,
    "/en/docs/guides/agent-remembers-old-tool-call-mcp-schema-change": 3,
    "/docs/guides/secrets-coding-agents-write-into-repo-files": 3,
    "/en/docs/guides/secrets-coding-agents-write-into-repo-files": 3,
    "/docs/guides/claude-dispatch-retirement-what-to-save": 3,
    "/en/docs/guides/claude-dispatch-retirement-what-to-save": 3,
    "/docs/guides/mcp-skills-which-team-sessions-load-them": 3,
    "/en/docs/guides/mcp-skills-which-team-sessions-load-them": 3,
    "/docs/guides/decisions-across-repositories-what-agents-read": 3,
    "/en/docs/guides/decisions-across-repositories-what-agents-read": 3,
    "/docs/guides/memory-mcp-server-context-cost": 3,
    "/en/docs/guides/memory-mcp-server-context-cost": 3,
    "/docs/guides/when-the-mcp-server-is-slow-or-fails-mid-run": 3,
    "/en/docs/guides/when-the-mcp-server-is-slow-or-fails-mid-run": 3,
    "/docs/guides/save-before-session-ends-stop-hook": 3,
    "/en/docs/guides/save-before-session-ends-stop-hook": 3,
    "/docs/guides/obsidian-connectors-or-team-memory-for-agents": 3,
    "/en/docs/guides/obsidian-connectors-or-team-memory-for-agents": 3,
    "/docs/guides/claude-code-projects-what-your-team-can-share": 3,
    "/en/docs/guides/claude-code-projects-what-your-team-can-share": 3,
    "/docs/guides/memory-notes-subagent-premises": 3,
    "/en/docs/guides/memory-notes-subagent-premises": 3,
    "/docs/guides/rest-cookbook": 3,
    "/en/docs/guides/rest-cookbook": 3,
    "/docs/guides/team-mcp-server-different-version-on-each-machine": 3,
    "/en/docs/guides/team-mcp-server-different-version-on-each-machine": 3,
    "/docs/guides/mcp-tool-allowed-on-your-machine-denied-in-ci": 3,
    "/en/docs/guides/mcp-tool-allowed-on-your-machine-denied-in-ci": 3,
    "/docs/guides/mcp-server-same-name-personal-and-project-config": 4,
    "/en/docs/guides/mcp-server-same-name-personal-and-project-config": 4,
    "/docs/guides/mcp-json-in-a-parent-folder-starts-its-servers": 4,
    "/en/docs/guides/mcp-json-in-a-parent-folder-starts-its-servers": 4,
    "/docs/guides/mcp-server-instructions-what-the-agent-reads": 4,
    "/en/docs/guides/mcp-server-instructions-what-the-agent-reads": 4,
    "/docs/guides/characters-per-token-claude": 4,
    "/en/docs/guides/characters-per-token-claude": 4,
    "/docs/guides/claude-code-denied-mcp-server-still-sends-instructions": 4,
    "/en/docs/guides/claude-code-denied-mcp-server-still-sends-instructions": 4,
}
HOWTO_FORBIDDEN = {
    "/docs/guides/claude-side-sessions-cant-write-dotclaude",
    "/en/docs/guides/claude-side-sessions-cant-write-dotclaude",
    "/docs/guides/agent-governance-checklist",
    "/en/docs/guides/agent-governance-checklist",
}
HOWTO_MIN_STEPS = 3  # MIN_STEPS in lib/howto.ts


class Head(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.canonicals: list[str] = []
        self.links: list[tuple[str, str]] = []  # (rel, href) of every <link>
        self.html_lang: str | None = None
        self.html_id = ""
        self.h1: list[str] = []
        # Per <h1>: inside the element that takes the docs layout's main grid
        # area ([grid-area:main]). Outside it the grid auto-places the element
        # in the first free cell, next to the header.
        self.h1_in_main: list[bool] = []
        self._in_h1 = False
        self._main_tag = ""
        self._main_depth = 0
        self.meta: dict[str, str] = {}
        # The page's Last-Modified response header (set by parse, not by the HTML).
        self.last_modified: str | None = None
        self.jsonld: list[str] = []
        self.footer_hrefs: list[str] = []
        self.footer_text: list[str] = []
        self.times: list[str] = []
        self.imgs: list[tuple[str, str]] = []  # (src, alt) of every <img>
        self.text_parts: list[str] = []
        self._footer_depth = 0
        self._hidden_text_depth = 0
        self._in_ld = False
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self._hidden_text_depth += 1
        if tag == "html" and self.html_lang is None:
            self.html_lang = a.get("lang", "")
            self.html_id = a.get("id", "")
        if self._main_depth and tag == self._main_tag:
            self._main_depth += 1
        elif not self._main_depth and "[grid-area:main]" in a.get("class", "").split():
            self._main_tag, self._main_depth = tag, 1
        if tag == "h1":
            self._in_h1 = True
            self.h1.append("")
            self.h1_in_main.append(self._main_depth > 0)
        if tag == "footer":
            self._footer_depth += 1
        if tag == "time" and a.get("datetime"):
            self.times.append(a["datetime"])
        if tag == "img" and a.get("src"):
            self.imgs.append((a["src"], a.get("alt", "")))
        if tag == "link":
            for rel in a.get("rel", "").split():
                self.links.append((rel, a.get("href", "")))
        if tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a.get("href", ""))
        elif tag == "meta" and (a.get("property") or a.get("name")):
            self.meta.setdefault(a.get("property") or a.get("name"), a.get("content", ""))
        elif tag == "a" and a.get("href"):
            if self._footer_depth:
                self.footer_hrefs.append(a["href"])
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld, self._buf = True, []

    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)
        if self._hidden_text_depth == 0:
            self.text_parts.append(data)
            if self._footer_depth:
                self.footer_text.append(data)
        if self._in_h1:
            self.h1[-1] += data

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_h1 = False
        if self._main_depth and tag == self._main_tag:
            self._main_depth -= 1
        if tag == "footer" and self._footer_depth:
            self._footer_depth -= 1
        if tag == "script" and self._in_ld:
            self.jsonld.append("".join(self._buf))
            self._in_ld = False
        if tag in ("script", "style") and self._hidden_text_depth:
            self._hidden_text_depth -= 1


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # the 3xx itself is the answer under test


_no_redirect = urllib.request.build_opener(_NoRedirect)


def fetch(url: str, headers: dict[str, str] | None = None, follow: bool = True) -> tuple[int, str, bytes]:
    status, response_headers, body = fetch_with_headers(url, headers, follow)
    if status == 0:  # network error, in the place of the content type
        return 0, response_headers.get("error", ""), b""
    return status, response_headers.get("Content-Type", ""), body


def fetch_with_headers(
    url: str, headers: dict[str, str] | None = None, follow: bool = True
) -> tuple[int, Mapping[str, str], bytes]:
    """Status, response headers and body; on a network error, status 0 and the error under "error"."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    try:
        with (urllib.request.urlopen if follow else _no_redirect.open)(req, timeout=30) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except Exception as e:  # network error
        return 0, {"error": str(e)}, b""


def to_base(url: str) -> str:
    return BASE + url[len(CANONICAL):] if url.startswith(CANONICAL) else url


_images: dict[str, bool] = {}


def image_ok(url: str) -> bool:
    """200 image/* at the build under test, cached per URL."""
    if url not in _images:
        status, ctype, _ = fetch(to_base(url))
        _images[url] = status == 200 and ctype.startswith("image/")
    return _images[url]


def parse(url: str) -> tuple[Head | None, str]:
    status, headers, body = fetch_with_headers(to_base(url))
    ctype = headers.get("Content-Type", "") if status else headers.get("error", "")
    if status != 200 or "text/html" not in ctype:
        return None, f"{status} {ctype}"
    head = Head()
    head.last_modified = headers.get("Last-Modified")
    head.feed(body.decode("utf-8", "replace"))
    return head, ""


def normalized_href(href: str) -> str:
    if href.startswith("mailto:"):
        return href.lower()
    parsed = urlparse(href)
    path = parsed.path or "/"
    if not path.endswith("/"):
        path += "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def expected_lang(path: str) -> str:
    return "en" if path == "/en" or path.startswith("/en/") else "pt-BR"


def check_html_lang(head: Head, where: str, problems: list[str]) -> None:
    want = expected_lang(where)
    if head.html_lang != want:
        problems.append(f"{where}: <html lang={head.html_lang!r}> (esperado {want!r})")


def check_footer_links(head: Head, where: str, problems: list[str]) -> None:
    hrefs = {normalized_href(href) for href in head.footer_hrefs}
    for label, target in TRUST_LINKS.items():
        if normalized_href(target) not in hrefs:
            problems.append(f"{where}: rodapé sem link para {label} ({target})")
    if CONTACT_MAILTO not in hrefs:
        problems.append(f"{where}: rodapé sem mailto para valorbrain@valor.digital")
    if normalized_href(CONTACT_WHATSAPP) not in hrefs:
        problems.append(f"{where}: rodapé sem link de WhatsApp ({CONTACT_WHATSAPP})")
    # Spaces collapsed, not removed: the audit compares the telephone with the page text as written.
    text = " ".join("".join(head.footer_text).split())
    if ORGANIZATION_TELEPHONE not in text:
        problems.append(f"{where}: rodapé não mostra o telefone {ORGANIZATION_TELEPHONE!r} da Organization")
    years = {int(end or start) for start, end in COPYRIGHT_YEAR.findall(text)}
    if not years & current_years():
        problems.append(f"{where}: rodapé sem © do ano corrente ({sorted(current_years())}; achado {sorted(years) or 'nenhum'})")


def current_years() -> set[int]:
    """The year now, in UTC (where CI builds) and in Brasília: on New Year's Eve the two differ for three hours."""
    return {datetime.now(timezone.utc).year, datetime.now(BRASILIA).year}


def check_img_alt(head: Head, where: str, problems: list[str]) -> None:
    """Every <img> names what it shows: the audit counts an empty alt as missing, aria-hidden or not."""
    blank = sorted({src for src, alt in head.imgs if not alt.strip()})
    if blank:
        problems.append(f"{where}: {len(blank)} <img> sem alt ({', '.join(blank)})")


def check_web_page(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    """A docs page that is not a guide: one dated WebPage of its canonical, in its language."""
    pages = of_type(found, "WebPage")
    if len(pages) != 1:
        problems.append(f"{where}: {len(pages)} WebPage (esperado 1)")
        return
    node = pages[0]
    canonical = head.canonicals[0] if head.canonicals else ""
    if not (canonical and same_url(node.get("url"), canonical) and same_url(node.get("@id"), canonical)):
        problems.append(f"{where}: WebPage url/@id ({node.get('url')!r}, {node.get('@id')!r}) ≠ canonical {canonical or 'ausente'}")
    if not isinstance(node.get("name"), str) or not node["name"].strip():
        problems.append(f"{where}: WebPage sem name")
    if node.get("inLanguage") != expected_lang(where):
        problems.append(f"{where}: WebPage inLanguage {node.get('inLanguage')!r} (esperado {expected_lang(where)!r})")
    if not iso(node.get("dateModified")):
        problems.append(f"{where}: WebPage sem dateModified ISO 8601 com fuso ({node.get('dateModified')!r})")
    else:
        _dated_pages.add(where)


_dated_pages: set[str] = set()


def check_last_modified(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    """Last-Modified: an HTTP-date in GMT at the second of the newest JSON-LD dateModified of the page."""
    raw = head.last_modified
    if not raw:
        problems.append(f"{where}: sem header Last-Modified")
        return
    try:
        sent = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        sent = None
    if sent is None or not raw.rstrip().endswith(" GMT"):  # GMT parses as UTC; no zone or -0000 don't
        problems.append(f"{where}: Last-Modified {raw!r} não é uma data HTTP em GMT")
        return
    dates = [d for d in (iso(node.get("dateModified")) for node in found) if d]
    if not dates:
        return  # the WebPage / TechArticle rules already flag a page without dateModified
    newest = max(dates)
    if sent != newest.replace(microsecond=0):
        problems.append(
            f"{where}: Last-Modified {raw!r} ≠ dateModified do JSON-LD "
            f"({newest.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC)"
        )
        return
    _last_modified_pages.add(where)


_last_modified_pages: set[str] = set()


def same_url(a: object, b: str) -> bool:
    """Equal URLs, where an empty path is "/" (RFC 3986 §6.2.3): Next writes the home canonical without it."""
    if not isinstance(a, str):
        return False

    def with_root(url: str) -> str:
        parsed = urlparse(url)
        return url if parsed.path else urlunparse(parsed._replace(path="/"))

    return with_root(a) == with_root(b)


def nodes(head: Head, where: str, problems: list[str]) -> list[dict]:
    out: list[dict] = []
    for raw in head.jsonld:
        try:
            data = json.loads(raw)
        except ValueError as e:
            problems.append(f"{where}: JSON-LD inválido ({e})")
            continue
        for node in data if isinstance(data, list) else data.get("@graph", [data]):
            if isinstance(node, dict):
                out.append(node)
    return out


def of_type(found: list[dict], name: str) -> list[dict]:
    return [n for n in found if name in (n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")])]


def compact_text(value: object) -> str:
    return "".join(str(value).split())


_faq_pages: set[str] = set()


def check_faq(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    faqs = of_type(found, "FAQPage")
    required = FAQ_REQUIRED.get(where)
    if required and not faqs:
        problems.append(f"{where}: sem FAQPage (esperado 1, com {required} perguntas)")
        return
    if not faqs:
        return
    if len(faqs) != 1:
        problems.append(f"{where}: {len(faqs)} FAQPage (esperado 1)")
        return
    faq = faqs[0]
    canonical = head.canonicals[0] if head.canonicals else ""
    if faq.get("url") != canonical:
        problems.append(f"{where}: FAQPage url {faq.get('url')!r} ≠ canonical {canonical or 'ausente'}")
    if faq.get("@id") != f"{canonical}#faq":
        problems.append(f"{where}: FAQPage @id {faq.get('@id')!r} (esperado {canonical}#faq)")
    if faq.get("inLanguage") != expected_lang(where):
        problems.append(f"{where}: FAQPage inLanguage {faq.get('inLanguage')!r} (esperado {expected_lang(where)!r})")
    entities = faq.get("mainEntity")
    if not isinstance(entities, list) or not entities:
        problems.append(f"{where}: FAQPage mainEntity ausente ou vazio")
        return
    if required and len(entities) != required:
        problems.append(f"{where}: FAQPage com {len(entities)} perguntas (esperado {required})")

    visible = compact_text(" ".join(head.text_parts))
    names: list[str] = []
    for pos, entity in enumerate(entities, 1):
        if not isinstance(entity, dict) or entity.get("@type") != "Question":
            problems.append(f"{where}: FAQPage mainEntity {pos} não é Question")
            continue
        name = entity.get("name")
        answer = entity.get("acceptedAnswer")
        answer_text = answer.get("text") if isinstance(answer, dict) else None
        if not isinstance(name, str) or not name.strip():
            problems.append(f"{where}: FAQPage Question {pos} sem name")
            continue
        names.append(name)
        if not isinstance(answer, dict) or answer.get("@type") != "Answer" or not isinstance(answer_text, str) or not answer_text.strip():
            problems.append(f"{where}: FAQPage Question {name!r} sem acceptedAnswer Answer/text")
            continue
        if compact_text(name) not in visible:
            problems.append(f"{where}: pergunta do FAQPage não aparece visível na página ({name!r})")
        if compact_text(answer_text) not in visible:
            problems.append(f"{where}: resposta do FAQPage não aparece visível na página ({name!r})")
    if len(names) != len(set(names)):
        problems.append(f"{where}: FAQPage com pergunta repetida")
    if names:
        _faq_pages.add(where)


_howto_pages: set[str] = set()


def check_howto(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    """A HowTo, when the page has one, is the page's own procedure: at least 3 steps in order, each visible on the page."""
    howtos = of_type(found, "HowTo")
    required = HOWTO_REQUIRED.get(where)
    if howtos and where in HOWTO_FORBIDDEN:
        problems.append(f"{where}: HowTo numa página sem passos")
        return
    if required and not howtos:
        problems.append(f"{where}: sem HowTo (esperado 1, com {required} passos)")
        return
    if not howtos:
        return
    if len(howtos) != 1:
        problems.append(f"{where}: {len(howtos)} HowTo (esperado 1)")
        return
    howto = howtos[0]
    before = len(problems)
    canonical = head.canonicals[0] if head.canonicals else ""
    if howto.get("url") != canonical:
        problems.append(f"{where}: HowTo url {howto.get('url')!r} ≠ canonical {canonical or 'ausente'}")
    if howto.get("@id") != f"{canonical}#howto":
        problems.append(f"{where}: HowTo @id {howto.get('@id')!r} (esperado {canonical}#howto)")
    if howto.get("inLanguage") != expected_lang(where):
        problems.append(f"{where}: HowTo inLanguage {howto.get('inLanguage')!r} (esperado {expected_lang(where)!r})")
    name = howto.get("name")
    if not isinstance(name, str) or not name.strip():
        problems.append(f"{where}: HowTo sem name")
    steps = howto.get("step")
    if not isinstance(steps, list) or len(steps) < HOWTO_MIN_STEPS:
        count = len(steps) if isinstance(steps, list) else 0
        problems.append(f"{where}: HowTo com {count} passos (mínimo {HOWTO_MIN_STEPS})")
        return
    if required and len(steps) != required:
        problems.append(f"{where}: HowTo com {len(steps)} passos (esperado {required})")

    visible = compact_text(" ".join(head.text_parts))
    for pos, step in enumerate(steps, 1):
        if not isinstance(step, dict) or step.get("@type") != "HowToStep":
            problems.append(f"{where}: HowTo step {pos} não é HowToStep")
            continue
        if step.get("position") != pos:
            problems.append(f"{where}: HowToStep {pos} com position {step.get('position')!r}")
        text = step.get("text")
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{where}: HowToStep {pos} sem text")
        elif compact_text(text) not in visible:
            problems.append(f"{where}: texto do HowToStep {pos} não aparece visível na página ({text[:60]!r})")
        step_name = step.get("name")
        if step_name is not None and (not isinstance(step_name, str) or compact_text(step_name) not in visible):
            problems.append(f"{where}: name do HowToStep {pos} não aparece visível na página ({step_name!r})")
        step_url = step.get("url")
        if step_url is not None and (not isinstance(step_url, str) or not step_url.startswith(f"{canonical}#")):
            problems.append(f"{where}: HowToStep {pos} url {step_url!r} fora da página {canonical or 'ausente'}")
    if len(problems) == before:
        _howto_pages.add(where)


def check_home(problems: list[str]) -> None:
    head, err = parse(CANONICAL + "/")
    if head is None:
        problems.append(f"/: {err}")
        return
    if len(set(head.canonicals)) != 1 or head.canonicals[0].rstrip("/") != CANONICAL:
        problems.append(f"/: canonical {head.canonicals or 'ausente'} (esperado {CANONICAL}/)")
    for key in ("og:title", "og:description", "og:image"):
        if not head.meta.get(key):
            problems.append(f"/: {key} ausente")
    image = head.meta.get("og:image", "")
    if image:
        status, ctype, _ = fetch(to_base(image))
        if status != 200 or not ctype.startswith("image/"):
            problems.append(f"/: og:image {image} responde {status} {ctype}")
    check_html_lang(head, "/", problems)
    check_footer_links(head, "/", problems)
    check_img_alt(head, "/", problems)
    found = nodes(head, "/", problems)
    check_identity(head, found, "/", problems)
    check_web_page(head, found, "/", problems)
    check_last_modified(head, found, "/", problems)
    orgs = [n for n in of_type(found, "Organization") if all(n.get(k) for k in ("name", "url", "logo"))]
    if not orgs:
        problems.append("/: sem Organization com name, url e logo no JSON-LD")
    sites = of_type(found, "WebSite")
    if not sites:
        problems.append("/: sem WebSite no JSON-LD")
    elif orgs and not any((s.get("publisher") or {}).get("@id") == orgs[0].get("@id") for s in sites):
        problems.append("/: WebSite.publisher não aponta para o @id da Organization")


def check_not_found(problems: list[str]) -> None:
    # Also as the tunnel sends it (X-Forwarded-Proto: https to the plain-http
    # origin): a proxy rewrite to an absolute URL breaks only there (EPROTO).
    # No redirects followed: a 308 to the public host would test production.
    for tunnel in (False, True):
        for path, title in NOT_FOUND.items():
            where = f"{path} (X-Forwarded-Proto: https)" if tunnel else path
            headers = {"X-Forwarded-Proto": "https"} if tunnel else None
            check_one_not_found(path, where, title, headers, problems)


def check_one_not_found(
    path: str, where: str, title: str, headers: dict[str, str] | None, problems: list[str]
) -> None:
    status, ctype, body = fetch(BASE + path, headers, follow=False)
    if status != 404 or "text/html" not in ctype:
        problems.append(f"{where}: {status} {ctype} (esperado 404 text/html)")
        return
    head = Head()
    head.feed(body.decode("utf-8", "replace"))
    if head.html_id == "__next_error__":
        problems.append(f"{where}: documento de erro do Next (<html id=\"__next_error__\">), fora do layout dos docs")
    check_html_lang(head, where, problems)
    check_footer_links(head, where, problems)
    check_img_alt(head, where, problems)
    check_identity(head, nodes(head, where, problems), where, problems)
    h1 = [" ".join(t.split()) for t in head.h1]
    if title not in h1:
        problems.append(f"{where}: <h1> {h1} (esperado {title!r})")
    elif not head.h1_in_main[h1.index(title)]:
        problems.append(
            f"{where}: <h1> fora do [grid-area:main] do layout dos docs "
            "(o grid põe o 404 na primeira célula livre, ao lado do cabeçalho)"
        )


def iso(value: object) -> datetime | None:
    """ISO 8601 with an offset (a date without one can't be placed on a day)."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def is_organization(node: object) -> bool:
    return (
        isinstance(node, dict)
        and node.get("@id") == ORGANIZATION_ID
        and all(node.get(k) for k in ("name", "url", "logo"))
    )


def absolute(href: str) -> str:
    return CANONICAL + href if href.startswith("/") else href


def is_https_list(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(v, str) and v.startswith("https://") for v in value)


def check_identity(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    """Author meta, agent discovery links, and the Organization + founder Person of every document."""
    if not head.meta.get("author", "").strip():
        problems.append(f'{where}: sem <meta name="author">')
    for rel, want in DISCOVERY.items():
        hrefs = [absolute(href) for r, href in head.links if r == rel]
        if want not in hrefs:
            problems.append(f'{where}: sem <link rel="{rel}" href="{want}"> ({hrefs or "ausente"})')

    orgs = [n for n in of_type(found, "Organization") if n.get("@id") == ORGANIZATION_ID]
    if len(orgs) != 1:
        problems.append(f"{where}: {len(orgs)} Organization com @id {ORGANIZATION_ID} (esperado 1)")
    else:
        org = orgs[0]
        if not is_organization(org):
            problems.append(f"{where}: Organization sem name, url ou logo")
        if org.get("email") != ORGANIZATION_EMAIL:
            problems.append(f"{where}: Organization email {org.get('email')!r} (esperado {ORGANIZATION_EMAIL!r})")
        if org.get("telephone") != ORGANIZATION_TELEPHONE:
            problems.append(
                f"{where}: Organization telephone {org.get('telephone')!r} (esperado {ORGANIZATION_TELEPHONE!r})"
            )
        description = ORGANIZATION_DESCRIPTION[expected_lang(where)]
        if org.get("description") != description:
            problems.append(f"{where}: Organization description {org.get('description')!r} (esperado {description!r})")
        contacts = org.get("contactPoint")
        contacts = contacts if isinstance(contacts, list) else [contacts]
        if not any(
            isinstance(c, dict)
            and c.get("@type") == "ContactPoint"
            and c.get("email") == ORGANIZATION_EMAIL
            and c.get("telephone") == ORGANIZATION_TELEPHONE
            for c in contacts
        ):
            problems.append(
                f"{where}: Organization sem contactPoint ContactPoint com email {ORGANIZATION_EMAIL!r}"
                f" e telephone {ORGANIZATION_TELEPHONE!r}"
            )
        if not is_https_list(org.get("sameAs")):
            problems.append(f"{where}: Organization sem sameAs (lista de perfis https)")
        if (org.get("founder") or {}).get("@id") != FOUNDER_ID:
            problems.append(f"{where}: Organization founder {org.get('founder')!r} (esperado @id {FOUNDER_ID})")
        actions = org.get("potentialAction")
        actions = actions if isinstance(actions, list) else [actions]
        register = [a for a in actions if isinstance(a, dict) and a.get("@type") == "RegisterAction"]
        if not register:
            problems.append(f"{where}: Organization sem potentialAction RegisterAction")
        else:
            target = register[0].get("target") or {}
            template = target.get("urlTemplate") if isinstance(target, dict) else None
            if not isinstance(template, str) or not template.startswith(REGISTER_URL):
                problems.append(f"{where}: RegisterAction target.urlTemplate {template!r} (esperado {REGISTER_URL}…)")
            if not register[0].get("object"):
                problems.append(f"{where}: RegisterAction sem object")

    people = [n for n in of_type(found, "Person") if n.get("@id") == FOUNDER_ID]
    if len(people) != 1:
        problems.append(f"{where}: {len(people)} Person com @id {FOUNDER_ID} (esperado 1)")
        return
    person = people[0]
    for key in ("name", "url"):
        if not person.get(key):
            problems.append(f"{where}: Person do fundador sem {key}")
    title = FOUNDER_TITLE[expected_lang(where)]
    if person.get("jobTitle") != title:
        problems.append(f"{where}: Person jobTitle {person.get('jobTitle')!r} (esperado {title!r})")
    if not is_https_list(person.get("sameAs")):
        problems.append(f"{where}: Person do fundador sem sameAs (lista de perfis https)")
    if (person.get("worksFor") or {}).get("@id") != ORGANIZATION_ID:
        problems.append(f"{where}: Person worksFor {person.get('worksFor')!r} (esperado @id {ORGANIZATION_ID})")


def check_discovery_targets(problems: list[str]) -> None:
    """The agent card and the OpenAPI document this build links answer 200 JSON."""
    for rel in LOCAL_DISCOVERY:
        status, ctype, body = fetch(to_base(DISCOVERY[rel]))
        if status != 200 or "json" not in ctype:
            problems.append(f"{DISCOVERY[rel]}: {status} {ctype} (esperado 200 JSON, alvo do rel={rel})")
            continue
        try:
            json.loads(body)
        except ValueError as e:
            problems.append(f"{DISCOVERY[rel]}: JSON inválido ({e})")


_card_guides: set[str] = set()


def check_share_alt(head: Head, card: str, where: str, problems: list[str]) -> None:
    """A guide that shares its card shares the start of the card's alt with it."""
    alt = head.meta.get("og:image:alt", "")
    if not alt.strip():
        problems.append(f"{where}: guia com card ({card}) sem og:image:alt")
        return
    if len(alt) > SHARE_ALT_MAX:
        problems.append(f"{where}: og:image:alt com {len(alt)} caracteres (máximo {SHARE_ALT_MAX})")
    twitter = head.meta.get("twitter:image:alt")
    if twitter != alt:
        problems.append(f"{where}: twitter:image:alt {twitter!r} ≠ og:image:alt {alt!r}")
    # Whole sentences from the start of the card's alt, or its first one cut
    # at a word with an ellipsis.
    start = alt[:-1] if alt.endswith("…") else alt
    card_alts = [" ".join(a.split()) for src, a in head.imgs if urlparse(src).path == card]
    if not any(a.startswith(start) for a in card_alts):
        problems.append(f"{where}: og:image:alt não é o começo do alt do card ({card}) na página")


_generated_pages: set[str] = set()


def generated_image_path(where: str) -> str:
    """The generated image of the page at where: /docs/a -> /og/docs/a/image.png."""
    lang, rest = ("/en", where[3:]) if where.startswith("/en/") else ("", where)
    return f"{lang}/og{rest}/image.png"


def check_generated_alt(head: Head, where: str, problems: list[str]) -> None:
    """A page that shares the generated image says in the alt what it draws: the page's title."""
    _generated_pages.add(where)
    og_image = head.meta.get("og:image", "")
    path = urlparse(og_image).path
    if path != generated_image_path(where):
        problems.append(f"{where}: og:image {og_image} não é a imagem gerada desta página ({generated_image_path(where)})")
    if head.meta.get("twitter:image") != og_image:
        problems.append(f"{where}: twitter:image {head.meta.get('twitter:image')!r} ≠ og:image {og_image!r}")
    size = (head.meta.get("og:image:width"), head.meta.get("og:image:height"))
    if size != GENERATED_SIZE:
        problems.append(f"{where}: og:image:width/height {size} (esperado {GENERATED_SIZE})")
    if not image_ok(og_image):
        problems.append(f"{where}: og:image {og_image} não responde 200 image/*")
    alt = head.meta.get("og:image:alt", "")
    if not alt.strip():
        problems.append(f"{where}: imagem gerada ({path}) sem og:image:alt")
        return
    if len(alt) > SHARE_ALT_MAX:
        problems.append(f"{where}: og:image:alt com {len(alt)} caracteres (máximo {SHARE_ALT_MAX})")
    twitter = head.meta.get("twitter:image:alt")
    if twitter != alt:
        problems.append(f"{where}: twitter:image:alt {twitter!r} ≠ og:image:alt {alt!r}")
    title = " ".join(head.h1[0].split()) if head.h1 else ""
    said = " ".join(alt.split())
    if not title:
        problems.append(f"{where}: sem <h1> para conferir o alt da imagem gerada")
    elif title not in said:
        problems.append(f"{where}: og:image:alt {alt!r} não traz o título da página ({title!r})")
    else:
        drawn = generated_alt(title, head.meta.get("description", ""), where)
        start = said[:-1] if said.endswith("…") else said
        if said != drawn and not (len(drawn) > SHARE_ALT_MAX and drawn.startswith(start)):
            problems.append(f"{where}: og:image:alt {alt!r} não é o que a imagem gerada desenha ({drawn!r})")


def generated_alt(title: str, description: str, where: str) -> str:
    """docsOgImageAlt in lib/og.tsx before the cut: card label of the language, title, description."""
    head = f"{GENERATED_ALT_LABEL[expected_lang(where)]}: {title}"
    body = " ".join(description.split())
    if not body:
        return head
    return f"{head}{' ' if head[-1] in '.!?…' else '. '}{body}"


def check_article(head: Head, found: list[dict], where: str, problems: list[str]) -> None:
    articles = of_type(found, "TechArticle")
    if len(articles) != 1:
        problems.append(f"{where}: {len(articles)} TechArticle (esperado 1)")
        return
    art = articles[0]
    canonical = head.canonicals[0] if head.canonicals else ""
    if not art.get("headline"):
        problems.append(f"{where}: TechArticle sem headline")
    if art.get("inLanguage") != expected_lang(where):
        problems.append(f"{where}: TechArticle inLanguage {art.get('inLanguage')!r} (esperado {expected_lang(where)!r})")
    if art.get("url") != canonical or (art.get("mainEntityOfPage") or {}).get("@id") != canonical:
        problems.append(f"{where}: TechArticle url/mainEntityOfPage ≠ canonical {canonical or 'ausente'}")
    og_image = head.meta.get("og:image", "")
    if not og_image or art.get("image") != og_image:
        problems.append(f"{where}: TechArticle image {art.get('image')!r} ≠ og:image {og_image or 'ausente'}")
    elif not image_ok(og_image):
        problems.append(f"{where}: og:image {og_image} não responde 200 image/*")
    if og_image and urlparse(og_image).path.startswith(CARD_DIR):
        _card_guides.add(where)
        check_share_alt(head, urlparse(og_image).path, where, problems)
    for role in ("author", "publisher"):
        if not is_organization(art.get(role)):
            problems.append(f"{where}: TechArticle {role} não é a Organization ({ORGANIZATION_ID}) com name, url e logo")
    published, modified = iso(art.get("datePublished")), iso(art.get("dateModified"))
    if not published or not modified:
        problems.append(
            f"{where}: TechArticle sem datePublished/dateModified ISO 8601 com fuso "
            f"({art.get('datePublished')!r}, {art.get('dateModified')!r})"
        )
        return
    if published > modified:
        problems.append(f"{where}: datePublished {art['datePublished']} depois de dateModified {art['dateModified']}")
    if head.meta.get("og:type") != "article":
        problems.append(f"{where}: og:type {head.meta.get('og:type')!r} (esperado 'article')")
    if head.meta.get("article:published_time") != art["datePublished"]:
        problems.append(
            f"{where}: article:published_time {head.meta.get('article:published_time')!r} "
            f"≠ TechArticle datePublished {art['datePublished']!r}"
        )
    if head.meta.get("article:modified_time") != art["dateModified"]:
        problems.append(
            f"{where}: article:modified_time {head.meta.get('article:modified_time')!r} "
            f"≠ TechArticle dateModified {art['dateModified']!r}"
        )
    if art["datePublished"] not in head.times:
        problems.append(f"{where}: sem <time datetime={art['datePublished']!r}> visível")
    later_day = modified.astimezone(BRASILIA).date() != published.astimezone(BRASILIA).date()
    if later_day and art["dateModified"] not in head.times:
        problems.append(f"{where}: sem <time datetime={art['dateModified']!r}> visível")


def check_page(url: str, known: set[str]) -> list[str]:
    problems: list[str] = []
    where = url[len(CANONICAL):] or "/"
    head, err = parse(url)
    if head is None:
        return [f"{where}: {err}"]
    check_html_lang(head, where, problems)
    check_footer_links(head, where, problems)
    check_img_alt(head, where, problems)
    og_image = head.meta.get("og:image", "")
    if not og_image:
        problems.append(f"{where}: sem og:image")
    elif GENERATED_IMAGE.match(urlparse(og_image).path):
        check_generated_alt(head, where, problems)
    found = nodes(head, where, problems)
    check_identity(head, found, where, problems)
    if GUIDE.match(where):
        check_article(head, found, where, problems)
        check_faq(head, found, where, problems)
    else:
        check_web_page(head, found, where, problems)
    check_howto(head, found, where, problems)
    check_last_modified(head, found, where, problems)
    lists = of_type(found, "BreadcrumbList")
    if not lists:
        return problems + [f"{where}: sem BreadcrumbList"]
    items = lists[0].get("itemListElement") or []
    if len(items) < 2:
        problems.append(f"{where}: BreadcrumbList com {len(items)} item")
    if [i.get("position") for i in items] != list(range(1, len(items) + 1)):
        problems.append(f"{where}: posições {[i.get('position') for i in items]}")
    for item in items:
        target = item.get("item")
        if not item.get("name") or not isinstance(target, str):
            problems.append(f"{where}: item sem name ou item ({item})")
        elif target.rstrip("/") != CANONICAL and target not in known:
            problems.append(f"{where}: item {target} fora do sitemap")
    targets = [i.get("item") for i in items]
    parts = url[len(CANONICAL):].strip("/").split("/")
    for depth in range(1, len(parts)):
        above = CANONICAL + "/" + "/".join(parts[:depth])
        if above in known and above not in targets:
            problems.append(f"{where}: {above[len(CANONICAL):]} está no sitemap e falta na trilha")
    canonical = head.canonicals[0] if head.canonicals else ""
    if items and items[-1].get("item") != canonical:
        problems.append(f"{where}: último item {items[-1].get('item')} ≠ canonical {canonical or 'ausente'}")
    return problems


def main() -> int:
    problems: list[str] = []
    check_home(problems)
    check_not_found(problems)
    check_discovery_targets(problems)
    status, _, body = fetch(BASE + "/sitemap.xml")
    if status != 200:
        problems.append(f"/sitemap.xml: {status}")
        locs: list[str] = []
    else:
        locs = LOC.findall(body.decode("utf-8", "replace"))
    known = set(locs)
    pages = [u for u in locs if u.startswith((CANONICAL + "/docs", CANONICAL + "/en/docs"))]
    if not pages:
        problems.append("nenhuma página de docs no sitemap")
    with ThreadPoolExecutor(max_workers=8) as pool:
        for found in pool.map(lambda u: check_page(u, known), pages):
            problems.extend(found)
    if problems:
        print(f"[seo] {len(problems)} problema(s) em {BASE}:")
        for p in problems:
            print("  -", p)
        return 1
    guides = sum(1 for u in pages if GUIDE.match(u[len(CANONICAL):]))
    print(
        f"[seo] ok: home com canonical, Open Graph, Organization, WebSite, WebPage datado e rodapé de confiança; "
        f"{len(pages)} páginas com BreadcrumbList, rodapé com © {max(current_years())}, alt em toda <img> "
        f"e <html lang> do idioma ({len(_dated_pages - {'/'})} com WebPage datado; "
        f"{len(_last_modified_pages - {'/'})} com Last-Modified igual ao dateModified, a home também) "
        f"({len(_generated_pages)} com a imagem gerada e o alt do que ela desenha); "
        f"{guides} guias com TechArticle datado, Open Graph de artigo e data visível "
        f"({len(_card_guides)} com o card e o começo do alt dele na prévia; "
        f"{len(_faq_pages)} com FAQPage e texto visível); "
        f"{len(_howto_pages)} páginas com HowTo e cada passo visível; "
        f"404 de /docs e /en/docs no layout e no idioma; em todas, meta author, links mcp/agent-card/service-desc "
        f"e Organization (telephone, sameAs, founder, RegisterAction) com a Person do fundador"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
