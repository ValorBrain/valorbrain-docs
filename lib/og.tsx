import { shareAlt } from '@/lib/guide-card';
import type { Locale } from '@/lib/source';
import { PREVIEW_IMAGE_CACHE } from '@/lib/preview-image-cache.mjs';

/**
 * OG image Brand V. v2.0.0: obsidian + símbolo oficial + wordmark Hanken 800.
 * O SVG abaixo são os bytes exatos do kit
 * (deliverables/brand-kit/brand_assets/valorbrain-symbol.svg, ADR 0004)
 * embutidos como data URI para o satori do next/og renderizar sem rede.
 */
const SYMBOL_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="100%" height="100%">' +
  '<title>ValorBrain Symbol</title>' +
  '<rect width="1000" height="1000" rx="225" fill="#111317"/>' +
  '<path d="M448.85395478 750.0 245.0 250.00000145999996H397.129817L505.64908646000004 568.45841838L616.19675348 250.00000145999996H766.2981729200001L562.44421814 750.0Z" fill="#FFFFFF"/>' +
  '<circle cx="731" cy="676" r="74" fill="#3F9E5E"/>' +
  '</svg>';

const symbolDataUri = `data:image/svg+xml;base64,${Buffer.from(SYMBOL_SVG).toString('base64')}`;

/** Size of the generated share image; the og:image width/height metas repeat it. */
export const DOCS_OG_SIZE = { width: 1200, height: 630 } as const;

/**
 * ImageResponse options of every /og route: the size and the edge cache of
 * lib/preview-image-cache.mjs. Set on the response, not in next.config, which
 * would put the same header on the 404 of an unknown slug.
 */
export const DOCS_OG_RESPONSE = {
  ...DOCS_OG_SIZE,
  headers: { 'Cache-Control': PREVIEW_IMAGE_CACHE },
};

/**
 * 404 of an /og route whose slug has no page. notFound() answered with Next's
 * `s-maxage=31536000`, so the edge could keep a missing image for a year and
 * serve it after the guide ships; this one is never stored.
 */
export function docsOgNotFound(): Response {
  return new Response('Not found', {
    status: 404,
    headers: { 'Cache-Control': 'no-store', 'Content-Type': 'text/plain; charset=utf-8' },
  });
}

const ALT_PREFIX: Record<Locale, string> = {
  pt: 'Card das docs do ValorBrain',
  en: 'ValorBrain docs card',
};

/**
 * og:image:alt (and the twitter:image:alt Next copies from it) of the image
 * DocsOGImage draws for a page: what the card says, the page's title and then
 * its description, in the page's language. Cut like a guide card's alt
 * (shareAlt) so it fits the 420 characters X reads.
 */
export function docsOgImageAlt(title: string, description: string | undefined, locale: Locale): string {
  const head = `${ALT_PREFIX[locale]}: ${title.replace(/\s+/g, ' ').trim()}`;
  const body = description?.replace(/\s+/g, ' ').trim();
  if (!body) return shareAlt(head);
  return shareAlt(`${head}${/[.!?…]$/.test(head) ? ' ' : '. '}${body}`);
}

/** Smaller type for longer titles, so most fit in the 3 lines the image allows. */
function titleSize(title: string): number {
  if (title.length <= 40) return 80;
  if (title.length <= 70) return 64;
  return 52;
}

export function DocsOGImage({
  title,
  description,
  site,
}: {
  title: string;
  description?: string;
  site?: string;
}) {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        width: '100%',
        height: '100%',
        padding: '4rem',
        backgroundColor: '#111317', /* --vb-obsidian (kit v2.0.0) */
        color: '#FFFFFF',
      }}
    >
      <div style={{ display: 'flex', flexShrink: 0, alignItems: 'center', gap: '20px' }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={symbolDataUri} width={64} height={64} alt="" />
        <p
          style={{
            margin: 0,
            fontWeight: 800,
            fontSize: 40,
            letterSpacing: '-0.04em',
          }}
        >
          {site ?? 'ValorBrain'}
        </p>
      </div>
      {/* Title and description are clamped (3 + 2 lines) so a long guide
          title can't push them over each other or over the footer: the
          space between header and footer holds 3 title lines at 64px and
          2 description lines at 36px. */}
      <p
        style={{
          display: 'block',
          margin: 0,
          marginTop: 'auto',
          fontWeight: 800,
          fontSize: titleSize(title),
          lineHeight: 1.1,
          letterSpacing: '-0.025em',
          lineClamp: 3,
          flexShrink: 0,
        }}
      >
        {title}
      </p>
      {description ? (
        <p
          style={{
            display: 'block',
            margin: 0,
            marginTop: '20px',
            fontSize: 36,
            lineHeight: 1.3,
            color: '#D8DCD7', /* --vb-neutral-300 */
            lineClamp: 2,
            flexShrink: 0,
          }}
        >
          {description}
        </p>
      ) : null}
      <div
        style={{
          display: 'flex',
          flexShrink: 0,
          marginTop: '32px',
          paddingBottom: '10px',
          borderBottom: '6px solid #3F9E5E', /* --vb-green: acento da marca */
        }}
      >
        <p style={{ margin: 0, fontSize: 32, color: '#8FD0A5' /* green-300 p/ AA no obsidian */ }}>
          docs.valorbrain.com.br
        </p>
      </div>
    </div>
  );
}
