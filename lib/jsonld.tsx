import { SITE_URL } from './shared';

/**
 * schema.org JSON-LD for the docs host.
 *
 * The Organization is the same entity valorbrain.com.br publishes (same @id,
 * name, url, logo and email as valorbrain-site `src/lib/jsonld.ts`), so the
 * product site and its docs describe one company instead of two.
 */
export const ORGANIZATION_ID = 'https://valorbrain.com.br/#organization';
export const WEBSITE_ID = `${SITE_URL}/#website`;
export const DOCS_SITE_NAME = 'ValorBrain Docs';

export type JsonLdNode = Record<string, unknown>;

export interface Crumb {
  name: string;
  /** Absolute, or a path on the docs host. */
  url: string;
}

function absolute(url: string): string {
  return url.startsWith('https://') ? url : `${SITE_URL}${url.startsWith('/') ? '' : '/'}${url}`;
}

export function organizationJsonLd(): JsonLdNode {
  return {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    '@id': ORGANIZATION_ID,
    name: 'ValorBrain',
    url: 'https://valorbrain.com.br',
    logo: 'https://valorbrain.com.br/icon.svg',
    email: 'valorbrain@valor.digital',
  };
}

export function websiteJsonLd(): JsonLdNode {
  return {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    '@id': WEBSITE_ID,
    name: DOCS_SITE_NAME,
    url: `${SITE_URL}/`,
    inLanguage: ['pt-BR', 'en'],
    publisher: { '@id': ORGANIZATION_ID },
  };
}

export function breadcrumbJsonLd(crumbs: Crumb[]): JsonLdNode {
  return {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: crumbs.map((crumb, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: crumb.name,
      item: absolute(crumb.url),
    })),
  };
}

/** One `<script type="application/ld+json">` per node; `<` escaped so text can't close the tag. */
export function JsonLd({ data }: { data: JsonLdNode }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, '\\u003c') }}
    />
  );
}
