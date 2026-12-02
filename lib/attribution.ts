/**
 * First-party attribution for the docs: where the visit came from, carried to
 * the app's sign-up. Same contract as valorbrain.com.br (`src/lib/attribution.ts`
 * in valorbrain-site): no cookie, no localStorage, no identifier, only this
 * tab's sessionStorage, already in the shape of the parameters the app reads on
 * /auth/register and /auth/login: utm_source, utm_medium, utm_campaign, ref, the
 * entry page (vb_lp) and the host of an outside site that sent the visit (vb_rh).
 *
 * Why the docs need it: X, LinkedIn and the blog send people to the guides
 * with their own campaign tags, and the end-of-guide box used to send every
 * one of them to the sign-up as utm_source=docs, so the post that brought the
 * visit was lost one click before the sign-up.
 *
 * Pure functions plus two thin browser wrappers. The only import is the
 * constants module, so this stays a small client chunk.
 */

import { SAAS_URL } from './shared';

/** The app (sign-up, login, dashboard). */
export const APP_ORIGIN = new URL(SAAS_URL).origin;

/** App entry points that receive the attribution on click. */
const APP_ENTRY_PATHS = new Set(['/auth/register', '/auth/login']);

/** Campaign tags, as the app and the site read them (each field ≤ 64). */
const TAG_PARAMS = ['utm_source', 'utm_medium', 'utm_campaign', 'ref'] as const;

/** Everything the app reads, in the order it goes into the link. */
const APP_PARAMS = [...TAG_PARAMS, 'vb_lp', 'vb_rh'] as const;

/** Same key as the site; sessionStorage is per origin, so they never mix. */
export const ATTRIBUTION_KEY = 'vb_attribution';

/** Our own hosts: moving between them is not an outside referral. */
const OWN_HOST = /(^|\.)(valorbrain\.com\.br|valorbra\.in|valorbrain\.valor\.digital)$/;

/**
 * The attribution of the first page of the tab's session: its utm_* and ref,
 * its path, and the host of the referrer when it is an outside site.
 */
export function landingAttribution(
  search: string,
  pathname: string,
  referrer: string,
  ownHostname: string,
): URLSearchParams {
  const query = new URLSearchParams(search);
  const attribution = new URLSearchParams();
  for (const key of TAG_PARAMS) {
    const value = query.get(key)?.trim().slice(0, 64);
    if (value) attribution.set(key, value);
  }
  attribution.set('vb_lp', pathname.slice(0, 200));
  try {
    const host = referrer ? new URL(referrer).hostname : '';
    if (host && host !== ownHostname && !OWN_HOST.test(host)) {
      attribution.set('vb_rh', host.slice(0, 253));
    }
  } catch {
    // Malformed referrer: the visit counts as direct.
  }
  return attribution;
}

/** `en` on the English tree (`/en/...`); Portuguese pages send nothing. */
export function pageAppLang(pathname: string): 'en' | null {
  return pathname.split('/')[1] === 'en' ? 'en' : null;
}

/**
 * The link with the session's attribution, or `null` when nothing changes.
 *
 * - A link to the app's sign-up or login gets every attribution parameter it
 *   does not carry yet, plus `lang` on English pages (the site's rule: what
 *   the link already has stays).
 * - The end-of-guide box (`cta`) carries docs/guia/<guide slug> as the default
 *   for visits that came in with no campaign. When the session came in with
 *   one (it has utm_source), the session's tags replace the box's, on the
 *   sign-up link and on the pricing link alike; on the sign-up link the guide
 *   still shows in vb_lp when the visit landed on it.
 */
export function decoratedHref(
  href: string,
  attribution: URLSearchParams,
  { cta, lang }: { cta: boolean; lang: 'en' | null },
): string | null {
  let url: URL;
  try {
    url = new URL(href);
  } catch {
    return null;
  }
  const toApp = url.origin === APP_ORIGIN && APP_ENTRY_PATHS.has(url.pathname.replace(/\/$/, ''));
  if (!toApp && !cta) return null;
  const before = url.toString();
  const sameTags = TAG_PARAMS.every((key) => url.searchParams.get(key) === attribution.get(key));
  if (cta && attribution.get('utm_source') && !sameTags) {
    for (const key of TAG_PARAMS) url.searchParams.delete(key);
    for (const key of TAG_PARAMS) {
      const value = attribution.get(key);
      if (value) url.searchParams.set(key, value);
    }
  }
  if (toApp) {
    for (const key of APP_PARAMS) {
      const value = attribution.get(key);
      if (value && !url.searchParams.has(key)) url.searchParams.set(key, value);
    }
    if (lang && !url.searchParams.has('lang')) url.searchParams.set('lang', lang);
  }
  const after = url.toString();
  return after === before ? null : after;
}

function sessionGet(key: string): string | null {
  try {
    return window.sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function sessionSet(key: string, value: string): void {
  try {
    window.sessionStorage.setItem(key, value);
  } catch {
    // No storage: links keep their static attribution.
  }
}

/** First page of the tab's session only; later pages keep the entry's. */
export function captureLandingAttribution(): void {
  if (sessionGet(ATTRIBUTION_KEY) !== null) return;
  const { search, pathname, hostname } = window.location;
  sessionSet(ATTRIBUTION_KEY, landingAttribution(search, pathname, document.referrer, hostname).toString());
}

/**
 * Delegated listener (click/auxclick/contextmenu): the link gets the session's
 * attribution right before the browser follows or copies it. The static HTML
 * keeps the plain href, so without JavaScript nothing changes.
 */
export function decorateLink(event: Event): void {
  const target = event.target;
  if (!(target instanceof Element)) return;
  const anchor = target.closest('a[href]');
  if (!(anchor instanceof HTMLAnchorElement)) return;
  const href = decoratedHref(anchor.href, new URLSearchParams(sessionGet(ATTRIBUTION_KEY) ?? ''), {
    cta: anchor.hasAttribute('data-vb-cta'),
    lang: pageAppLang(window.location.pathname),
  });
  if (href) anchor.href = href;
}
