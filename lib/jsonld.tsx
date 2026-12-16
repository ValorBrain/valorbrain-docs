import { SAAS_URL, SITE_URL } from './shared';

/**
 * schema.org JSON-LD for the docs host.
 *
 * The Organization is the same entity valorbrain.com.br publishes (same @id,
 * name, url, logo, email and telephone as valorbrain-site `src/lib/jsonld.ts`), so the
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

/** The founder, same @id as the Person valorbrain-site publishes on every page. */
export const FOUNDER_ID = 'https://valorbrain.com.br/autor/gustavo-iucksh-santos/#person';
export const ORGANIZATION_EMAIL = 'valorbrain@valor.digital';
/**
 * The company's WhatsApp, the business number the team answers, written as the
 * docs footer shows it (WHATSAPP_DISPLAY in components/site-footer.tsx): an
 * Agent Readiness audit counts a schema telephone only when the same text is
 * visible on the page. Same value as valorbrain-site `src/lib/jsonld.ts`.
 */
export const ORGANIZATION_TELEPHONE = '+55 47 99178-7270';
const ORGANIZATION_SAME_AS = ['https://github.com/ValorBrain', 'https://www.instagram.com/valorbra.in/'];
const FOUNDER_SAME_AS = ['https://www.linkedin.com/in/gustavoiucksh/', 'https://x.com/iucksh'];

/**
 * What changes with the page's language: the company's description, the
 * founder's page and title, the sign-up action. The description is the one
 * valorbrain.com.br and valorbrain.si give this Organization (their footer
 * text, ui.footer.desc in valorbrain-site), word for word, so the shared @id
 * carries one description per language across the product and its docs.
 */
const IDENTITY_BY_LANG = {
  'pt-BR': {
    description:
      'Company Brain para pessoas e agentes de IA: a memória compartilhada que faz o trabalho continuar quando a pessoa, o agente ou o modelo muda.',
    founderUrl: 'https://valorbrain.com.br/autor/gustavo-iucksh-santos/',
    jobTitle: 'Fundador do ValorBrain',
    signUp: 'Criar conta',
    register: `${SAAS_URL}/auth/register`,
  },
  en: {
    description:
      'Company Brain for people and AI agents: the shared memory that keeps work moving when the person, the agent or the model changes.',
    founderUrl: 'https://valorbrain.si/author/gustavo-iucksh-santos/',
    jobTitle: 'Founder of ValorBrain',
    signUp: 'Sign up',
    register: `${SAAS_URL}/auth/register?lang=en`,
  },
} as const;

export type IdentityLang = keyof typeof IDENTITY_BY_LANG;

/**
 * Who stands behind every docs page: the Organization (with contact, profiles,
 * founder and the sign-up as a RegisterAction) and its founder as a Person.
 * The same two nodes, with the same @ids and values, that valorbrain.com.br
 * and valorbrain.si publish (valorbrain-site `src/lib/jsonld.ts`), so answer
 * engines see one company and one founder across the product and its docs.
 * Rendered once per document by the root layout, home and 404 included.
 */
export function identityJsonLd(lang: IdentityLang): JsonLdNode {
  const t = IDENTITY_BY_LANG[lang];
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        ...ORGANIZATION,
        description: t.description,
        email: ORGANIZATION_EMAIL,
        telephone: ORGANIZATION_TELEPHONE,
        // The footer's two channels as a sales ContactPoint, as valorbrain-site writes it.
        contactPoint: [
          { '@type': 'ContactPoint', contactType: 'sales', email: ORGANIZATION_EMAIL, telephone: ORGANIZATION_TELEPHONE },
        ],
        sameAs: ORGANIZATION_SAME_AS,
        founder: { '@id': FOUNDER_ID },
        potentialAction: [
          {
            '@type': 'RegisterAction',
            name: t.signUp,
            target: {
              '@type': 'EntryPoint',
              urlTemplate: t.register,
              actionPlatform: ['https://schema.org/DesktopWebPlatform', 'https://schema.org/MobileWebPlatform'],
              inLanguage: lang,
            },
            object: { '@type': 'Service', name: 'ValorBrain' },
          },
        ],
      },
      {
        '@type': 'Person',
        '@id': FOUNDER_ID,
        name: 'Gustavo Iucksh Santos',
        url: t.founderUrl,
        jobTitle: t.jobTitle,
        sameAs: FOUNDER_SAME_AS,
        worksFor: { '@id': ORGANIZATION_ID },
      },
    ],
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

export interface WebPageInput {
  /** The page's canonical, absolute or a path on the docs host. */
  url: string;
  name: string;
  description?: string;
  /** BCP 47, as in hreflang (pt-BR, en). */
  inLanguage: string;
  /** ISO 8601, the last commit of the page's source. Left out when unknown, never guessed. */
  dateModified?: string;
}

/**
 * A docs page that is not a guide (reference, concepts, integrations) as a
 * WebPage of the docs site, with the day its source last changed: the same
 * date as its sitemap <lastmod>, so crawlers and answer engines can tell a
 * current reference from a stale one. Guides carry their dates on the
 * TechArticle instead (techArticleJsonLd).
 */
export function webPageJsonLd(page: WebPageInput): JsonLdNode {
  const url = absolute(page.url);
  return {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    '@id': url,
    url,
    name: page.name,
    ...(page.description && { description: page.description }),
    inLanguage: page.inLanguage,
    ...(page.dateModified && { dateModified: page.dateModified }),
    isPartOf: { '@id': WEBSITE_ID },
    publisher: { '@id': ORGANIZATION_ID },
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

export interface HowToStepInput {
  /** Short title of the step, when the page gives one (a numbered heading). */
  name?: string;
  text: string;
  /** Anchor of the step on the page, when it has its own heading. */
  anchor?: string;
}

export interface HowToInput {
  /** The page's canonical, absolute or a path on the docs host. */
  url: string;
  name: string;
  /** BCP 47, as in hreflang (pt-BR, en). */
  inLanguage: string;
  steps: HowToStepInput[];
}

/**
 * The procedure a page walks through, as a HowTo whose steps are the page's
 * own numbered list or numbered headings (lib/howto.ts reads them from the
 * page), in order. Only pages that declare `howto` in their frontmatter get
 * one; a page without real steps has no HowTo at all.
 */
export function howToJsonLd(howto: HowToInput): JsonLdNode {
  const url = absolute(howto.url);
  return {
    '@context': 'https://schema.org',
    '@type': 'HowTo',
    '@id': `${url}#howto`,
    name: howto.name,
    url,
    inLanguage: howto.inLanguage,
    step: howto.steps.map((step, i) => ({
      '@type': 'HowToStep',
      position: i + 1,
      ...(step.name && { name: step.name }),
      text: step.text,
      ...(step.anchor && { url: `${url}#${step.anchor}` }),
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
