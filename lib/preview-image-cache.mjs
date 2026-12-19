// Cache-Control of the link-preview images: the guide cards in public/guides/
// (set in next.config.mjs) and the generated /og images (set on the
// ImageResponse, see lib/og.tsx). Neither reaches a 404: a missing card keeps
// Next's no-store 404 and an unknown /og slug answers docsOgNotFound.
//
// Next sends `max-age=0` for both, so Cloudflare revalidates every request
// through the tunnel to the origin, and a slow tunnel leg turns a 300-400 KB
// card into a 20-30 s response (check-seo timeouts on 2026-12-19). One day at
// the edge: a card replaced under the same file name takes up to that long to
// change there, unless the zone is purged.
export const PREVIEW_IMAGE_CACHE =
  'public, max-age=3600, s-maxage=86400, stale-while-revalidate=86400';
