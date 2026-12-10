import { NextResponse, type NextRequest } from 'next/server';
import { DOCS_MISSING_HEADER } from '@/lib/shared';
import { DEFAULT_LOCALE, getPageSourcePath, source, type Locale } from '@/lib/source';
import { getFileDates, HOME_SOURCE } from '@/lib/page-dates';

/**
 * Missing docs page → 404 inside the docs layout, in the URL's language.
 *
 * A `notFound()` thrown by the page is rendered on the server as Next's bare
 * error document (`<html id="__next_error__">`, no lang, no layout): React's
 * server renderer has no error boundaries, so the segment's not-found.tsx only
 * shows after hydration. Here the lookup the page does (`source.getPage`, with
 * its fallback to pt) runs first; a path with no page gets status 404 and a
 * header that a config rewrite (next.config.mjs) turns into the locale's /404
 * page, which renders without throwing. Not a proxy rewrite: behind the tunnel
 * its URL origin differs from the router's and Next proxies it out (EPROTO).
 */
export function proxy(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.delete(DOCS_MISSING_HEADER); // only this proxy sets it
  const missing = isMissingPage(request);
  if (missing) headers.set(DOCS_MISSING_HEADER, '1');
  const response = missing
    ? NextResponse.next({ request: { headers }, status: 404 })
    : NextResponse.next({ request: { headers } });
  const modified = lastModifiedFor(request);
  if (modified) response.headers.set('Last-Modified', modified);
  return response;
}

/**
 * HTTP Last-Modified of a docs HTML page, from the same git commit dates as
 * the sitemap's <lastmod>. Next's App Router cannot set a render-dependent
 * header once streaming starts; the proxy already knows the page before the
 * render, and in Next 16 it runs on the Node.js runtime of the release
 * worktree (where `git log` is available).
 */
function lastModifiedFor(request: NextRequest): string | undefined {
  const { pathname } = request.nextUrl;
  if (pathname === '/') return httpDate(HOME_SOURCE);
  if (pathname.endsWith('.md') || request.headers.get('accept')?.includes('text/markdown')) {
    return undefined; // the Markdown twin is a route of its own, outside this matcher
  }
  const locale: Locale = pathname.startsWith('/en/') ? 'en' : DEFAULT_LOCALE;
  const rest = pathname.slice((locale === DEFAULT_LOCALE ? '/docs' : '/en/docs').length);
  let slug: string[];
  try {
    slug = rest.split('/').filter(Boolean).map(decodeURIComponent);
  } catch {
    return undefined;
  }
  const page = source.getPage(slug, locale);
  return page ? httpDate(getPageSourcePath(page)) : undefined;
}

function httpDate(repoPath: string): string | undefined {
  const modified = getFileDates(repoPath)?.modified;
  return modified ? new Date(modified).toUTCString() : undefined;
}

function isMissingPage(request: NextRequest): boolean {
  const { pathname } = request.nextUrl;
  // Markdown twins are config rewrites to /llms.mdx; that route answers its own 404.
  if (pathname.endsWith('.md') || request.headers.get('accept')?.includes('text/markdown')) {
    return false;
  }
  const locale: Locale = pathname.startsWith('/en/') ? 'en' : DEFAULT_LOCALE;
  const rest = pathname.slice((locale === DEFAULT_LOCALE ? '/docs' : '/en/docs').length);
  let slug: string[];
  try {
    slug = rest.split('/').filter(Boolean).map(decodeURIComponent);
  } catch {
    return true; // malformed escape: no page has that name
  }
  return source.getPage(slug, locale) === undefined;
}

export const config = {
  matcher: ['/', '/docs', '/docs/:path*', '/en/docs', '/en/docs/:path*'],
};
