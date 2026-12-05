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

const ORGANIZATION = {
  '@type': 'Organization',
  '@id': ORGANIZATION_ID,
  name: 'ValorBrain',
  url: 'https://valorbrain.com.br',
  logo: 'https://valorbrain.com.br/icon.svg',
} as const;

export function organizationJsonLd(): JsonLdNode {
  return {
    '@context': 'https://schema.org',
    ...ORGANIZATION,
    email: 'valorbrain@valor.digital',
  };
}

export interface TechArticleInput {
  /** The page's canonical, absolute or a path on the docs host. */
  url: string;
  headline: string;
  description?: string;
  /** BCP 47, as in hreflang (pt-BR, en). */
  inLanguage: string;
  /** ISO 8601. Left out when unknown, never guessed. */
  datePublished?: string;
  dateModified?: string;
  /** Share image, absolute or a path on the docs host. */
  image?: string;
}

/**
 * A guide as a TechArticle: who wrote it, when it came out and when it last
 * changed, so search engines and answer engines can date and attribute it.
 * Author and publisher are the Organization (same @id as the home), inlined
 * with name, url and logo because readers of one page don't follow @id refs.
 */
export function techArticleJsonLd(article: TechArticleInput): JsonLdNode {
  const url = absolute(article.url);
  return {
    '@context': 'https://schema.org',
    '@type': 'TechArticle',
    '@id': `${url}#article`,
    headline: article.headline,
    ...(article.description && { description: article.description }),
    inLanguage: article.inLanguage,
    url,
    mainEntityOfPage: { '@type': 'WebPage', '@id': url },
    ...(article.image && { image: absolute(article.image) }),
    ...(article.datePublished && { datePublished: article.datePublished }),
    ...(article.dateModified && { dateModified: article.dateModified }),
    author: ORGANIZATION,
    publisher: ORGANIZATION,
    isPartOf: { '@id': WEBSITE_ID },
  };
}

export interface FaqItem {
  question: string;
  answer: string;
}

export interface FaqPageInput {
  url: string;
  inLanguage: string;
  items: FaqItem[];
}

export function faqPageJsonLd(faq: FaqPageInput): JsonLdNode {
  const url = absolute(faq.url);
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    '@id': `${url}#faq`,
    url,
    inLanguage: faq.inLanguage,
    mainEntity: faq.items.map((item) => ({
      '@type': 'Question',
      name: item.question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: item.answer,
      },
    })),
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
