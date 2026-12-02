import { BrandSymbol } from '@/lib/layout.shared';
import { SAAS_URL } from '@/lib/shared';
import type { Locale } from '@/lib/source';

/**
 * End-of-guide box on the problem guides, the pages X, LinkedIn and the blog
 * send new readers to: start on the free plan, or see the plans. Same order
 * as the header of valorbrain.com.br (start is the primary action, plans the
 * secondary one).
 *
 * No prices here on purpose: the numbers live on valorbrain.com.br/pricing
 * (from plan_definitions), so this box never goes stale. Every sentence is
 * the pricing page's own claim (free plan without a card, priced per person,
 * fixed monthly fee, agents are not seats).
 *
 * Links carry the funnel attribution the site and the app already read:
 * utm_source=docs, utm_medium=guia (the same medium as the guides on
 * valor.digital) and utm_campaign=<guide slug>; the app also reads `lang`.
 * That is the default, for visits that came in with no campaign. Both links
 * are marked `data-vb-cta`: when the visit came in from a post with its own
 * tags (utm_source=x, linkedin...), lib/attribution.ts swaps the session's
 * tags in on click, so the sign-up still says which post brought it.
 */

/** Product how-to guides, read by people already using the product: no box. */
const HOW_TO_GUIDES = new Set([
  'first-memory',
  'claim',
  'correct-a-fact',
  'rest-cookbook',
  'mcp-cookbook',
  'on-prem',
  'team-os',
  'knowledge-graph',
  'usage-value',
]);

/** The guide's slug when the page gets the box, else null. */
export function guideCtaSlug(slugs: string[]): string | null {
  if (slugs.length !== 2 || slugs[0] !== 'guides') return null;
  return HOW_TO_GUIDES.has(slugs[1]) ? null : slugs[1];
}

const SITE = 'https://valorbrain.com.br';

const copy = {
  pt: {
    label: 'Testar o ValorBrain',
    title: 'Teste no seu projeto, com os agentes que você já usa.',
    body: 'O plano grátis não pede cartão. Nos pagos, o preço é por pessoa e a mensalidade é fixa; agentes não contam como assento.',
    start: 'Começar grátis',
    plans: 'Ver os planos',
    pricing: `${SITE}/pricing/`,
  },
  en: {
    label: 'Try ValorBrain',
    title: 'Try it on your own project, with the agents you already use.',
    body: "The free plan needs no card. Paid plans are priced per person at a fixed monthly fee; agents don't count as seats.",
    start: 'Start free',
    plans: 'See plans',
    pricing: `${SITE}/en/pricing/`,
  },
} as const;

/** Campaign tags as the app's /auth/register reads them (each field ≤ 64). */
function attribution(slug: string, lang?: 'en'): string {
  const params = new URLSearchParams({
    utm_source: 'docs',
    utm_medium: 'guia',
    utm_campaign: slug.slice(0, 64),
  });
  if (lang) params.set('lang', lang);
  return params.toString();
}

const button =
  'inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-fd-ring';

export function GuideCta({ slug, locale }: { slug: string; locale: Locale }) {
  const en = locale === 'en';
  const t = copy[en ? 'en' : 'pt'];
  return (
    <aside
      aria-label={t.label}
      className="not-prose mt-6 rounded-xl border border-fd-border bg-fd-card p-5 text-fd-card-foreground sm:p-6"
    >
      <p className="flex items-center gap-2 text-sm font-semibold text-fd-muted-foreground">
        <BrandSymbol size={18} className="shrink-0" />
        ValorBrain
      </p>
      <p className="mt-3 text-base font-semibold text-balance sm:text-lg">{t.title}</p>
      <p className="mt-1.5 text-sm text-pretty text-fd-muted-foreground">{t.body}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <a
          data-vb-cta=""
          href={`${SAAS_URL}/auth/register?${attribution(slug, en ? 'en' : undefined)}`}
          className={`${button} bg-fd-primary text-fd-primary-foreground hover:bg-fd-primary/90`}
        >
          {t.start}
        </a>
        <a
          data-vb-cta=""
          href={`${t.pricing}?${attribution(slug)}`}
          className={`${button} border border-fd-border bg-fd-background text-fd-foreground hover:bg-fd-accent hover:text-fd-accent-foreground`}
        >
          {t.plans}
        </a>
      </div>
    </aside>
  );
}
