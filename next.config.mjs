import { createMDX } from 'fumadocs-mdx/next';
import { PREVIEW_IMAGE_CACHE } from './lib/preview-image-cache.mjs';

const withMDX = createMDX();

const CANONICAL_ORIGIN = 'https://docs.valorbrain.com.br';

// Markdown twins of every docs page. These are config rewrites, not
// middleware rewrites: a middleware rewrite whose URL origin differs from the
// router's own origin (it does behind the tunnel: X-Forwarded-Proto=https vs
// the plain-http listener on 127.0.0.1) is proxied to `https://localhost:3012`
// and fails with EPROTO → 500. Config rewrites stay in-process.
const MARKDOWN_PREFERRED = {
  type: 'header',
  key: 'accept',
  value: '(.*)text/markdown(.*)',
};

function markdownRewrites(prefix) {
  return [
    // /docs.md → root page
    { source: `${prefix}/docs.md`, destination: `${prefix}/llms.mdx/docs/content.md` },
    // /docs/a/b.md → /llms.mdx/docs/a/b/content.md
    {
      source: `${prefix}/docs/:path*/:last.md`,
      destination: `${prefix}/llms.mdx/docs/:path*/:last/content.md`,
    },
    // Accept: text/markdown on the HTML URL
    {
      source: `${prefix}/docs/:path*`,
      has: [MARKDOWN_PREFERRED],
      destination: `${prefix}/llms.mdx/docs/:path*/content.md`,
    },
  ];
}

// proxy.ts marks a docs URL with no page (and sets status 404); the language's
// 404 page renders in-process, inside the docs layout. Same name as
// DOCS_MISSING_HEADER in lib/shared.ts.
const DOCS_MISSING = { type: 'header', key: 'x-docs-missing-page' };

const missingPageRewrites = [
  { source: '/docs/:path*', has: [DOCS_MISSING], destination: '/docs/404' },
  { source: '/en/docs/:path*', has: [DOCS_MISSING], destination: '/en/docs/404' },
];

/** @type {import('next').NextConfig} */
const config = {
  reactStrictMode: true,
  poweredByHeader: false,
  // `bun run build` type-checks first with TypeScript 7 (`bun run types:check`);
  // Next's own check would run the project again on the TS 6 API.
  typescript: {
    ignoreBuildErrors: true,
  },
  // One root layout per language (app/(pt)/layout.tsx, app/en/layout.tsx), so
  // <html lang> matches the page; a URL no route matches gets its own document
  // from app/global-not-found.tsx.
  experimental: {
    globalNotFound: true,
    // The release is built on the host that serves production: one worker per core (15) took 9 GB and
    // the memory guard killed the build on 2026-12-21.
    cpus: 5,
  },
  async redirects() {
    // Origin-side edge: a plain-http request through the tunnel goes to https.
    return [
      {
        source: '/:path*',
        has: [{ type: 'header', key: 'x-forwarded-proto', value: 'http' }],
        destination: `${CANONICAL_ORIGIN}/:path*`,
        permanent: true, // 308
      },
      // `docs.valorbrain.com.br/en` is the address printed on the English
      // guide cards; there is no English landing page, so send it to the docs
      // root. Temporary, so an English home can take the path later.
      { source: '/en', destination: '/en/docs', permanent: false }, // 307
    ];
  },
  async rewrites() {
    return {
      beforeFiles: [
        ...missingPageRewrites,
        ...markdownRewrites(''),
        ...markdownRewrites('/en'),
      ],
    };
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          // Per host, no includeSubDomains, no preload (owner decision 2026-10-10).
          { key: 'Strict-Transport-Security', value: 'max-age=31536000' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
        ],
      },
      {
        source: '/docs/:path*',
        headers: [{ key: 'Vary', value: 'Accept' }],
      },
      {
        source: '/en/docs/:path*',
        headers: [{ key: 'Vary', value: 'Accept' }],
      },
      ...['/llms.txt', '/llms-full.txt', '/en/llms.txt', '/en/llms-full.txt'].map((source) => ({
        source,
        headers: [{ key: 'Content-Type', value: 'text/plain; charset=utf-8' }],
      })),
      // Scripts the guides link to (public/guides/*.py). Served as
      // application/octet-stream, which nosniff turns into a download; the
      // reader is meant to read the script before running it.
      {
        source: '/guides/:file*.py',
        headers: [{ key: 'Content-Type', value: 'text/plain; charset=utf-8' }],
      },
      // Guide cards (link previews), cached at the edge: see
      // lib/preview-image-cache.mjs. A missing file still gets Next's no-store
      // 404, so a card requested before its deploy is not cached as missing.
      {
        source: '/guides/:file*.png',
        headers: [{ key: 'Cache-Control', value: PREVIEW_IMAGE_CACHE }],
      },
    ];
  },
};

export default withMDX(config);
