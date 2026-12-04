import { NextResponse, type NextRequest } from 'next/server';
import { DOCS_MISSING_HEADER } from '@/lib/shared';
import { DEFAULT_LOCALE, source, type Locale } from '@/lib/source';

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
  if (isMissingPage(request)) {
    headers.set(DOCS_MISSING_HEADER, '1');
    return NextResponse.next({ request: { headers }, status: 404 });
  }
  return NextResponse.next({ request: { headers } });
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
  matcher: ['/docs', '/docs/:path*', '/en/docs', '/en/docs/:path*'],
};
