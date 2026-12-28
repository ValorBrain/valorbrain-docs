import type { Metadata } from 'next';
import Link from 'next/link';
import { BrandSymbol } from '@/lib/layout.shared';
import { REST_URL, MCP_URL, SAAS_URL } from '@/lib/shared';
import { rootMetadata } from '@/components/root-document';
import { DOCS_SITE_NAME, JsonLd, webPageJsonLd, websiteJsonLd } from '@/lib/jsonld';
import { getFileDates, HOME_SOURCE } from '@/lib/page-dates';

/** Rendered by app/og/home.png/route.tsx. */
const HOME_OG_IMAGE = '/og/home.png';

// The root layout gives the title and description; Next fills og:title,
// og:description and the twitter card from them once openGraph is set.
export const metadata: Metadata = {
  alternates: { canonical: '/' },
  openGraph: {
    type: 'website',
    url: '/',
    siteName: DOCS_SITE_NAME,
    locale: 'pt_BR',
    images: [{ url: HOME_OG_IMAGE, width: 1200, height: 630, alt: DOCS_SITE_NAME }],
  },
};

const cards = [
  {
    href: '/docs/quickstart',
    title: 'Guarde sua primeira memória',
    body: 'Uma frase para o seu agente: leia valorbrain.com.br/connect.md e siga. Sem e-mail, sem dashboard, sem cartão.',
  },
  {
    href: '/docs/mcp',
    title: 'Adicione memória a um agente de código',
    body: 'MCP sobre HTTP ou stdio. Claude Code, Codex, Gemini, Cursor, VS Code, Grok, Hermes, OpenClaw, ZCode — um cérebro, todo harness.',
  },
  {
    href: '/docs/quickstart#1-pegue-um-token-mcp-vbm_',
    title: 'Deixe um agente se cadastrar sozinho',
    body: '`npx -y @valorbrain/cli@latest init --agent --agent-caller <nome> --json` devolve `mcp_token` (vbm_, MCP) e `api_key` (vb_agent_, REST). O humano faz o claim depois; as duas continuam valendo.',
  },
  {
    href: '/docs/rest',
    title: 'Chame a API REST',
    body: 'Buscar, ingerir, fixar, esquecer. O host canônico é valorbrain-api — não o host MCP, não localhost.',
  },
  {
    href: '/docs/integrations',
    title: 'Conecte um framework ou editor',
    body: 'Setup por harness fiel ao que existe hoje. Sem subcomando fantasma de CLI.',
  },
  {
    href: '/docs/concepts/correctability',
    title: 'Corrija um fato errado',
    body: 'Fatos com chave vencem prosa velha. Asserte a correção e a próxima sessão recupera só o valor verdadeiro.',
  },
] as const;

export default function HomePage() {
  return (
    <main className="mx-auto w-full max-w-6xl px-4 pb-24 pt-16 sm:px-6">
      {/* The Organization comes from the root layout, on every page. */}
      <JsonLd data={websiteJsonLd()} />
      {/* The home's own page, dated like the docs pages: the same day as its sitemap <lastmod>. */}
      <JsonLd
        data={webPageJsonLd({
          url: '/',
          name: DOCS_SITE_NAME,
          description: rootMetadata.description ?? undefined,
          inLanguage: 'pt-BR',
          dateModified: getFileDates(HOME_SOURCE)?.modified,
        })}
      />
      <div className="mx-auto max-w-3xl text-center">
      <div className="mb-5 flex justify-center">
        <BrandSymbol size={48} />
      </div>
      <p className="mb-4 text-xs font-medium uppercase tracking-[0.18em] text-fd-primary">
        Documentação
      </p>
        <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
          Construa com o <span className="text-fd-primary">ValorBrain</span>
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-base text-fd-muted-foreground sm:text-lg">
          O cérebro da empresa para pessoas e agentes. Memória persistente que
          cita as fontes, guarda português como português e deixa você corrigir
          um fato para a próxima sessão não repetir o erro.
        </p>
        <p className="mt-4 text-sm font-semibold text-fd-foreground/70">
          Para pessoas e agentes.
        </p>
      </div>

      <pre className="mx-auto mt-10 max-w-3xl overflow-x-auto rounded-2xl border border-fd-border bg-fd-card p-5 text-left text-[13px] leading-relaxed text-fd-card-foreground">
        <code>{`npx -y @valorbrain/cli init --agent --agent-caller claude-code
npx -y @valorbrain/cli add "the deploy key lives in the ops vault"
npx -y @valorbrain/cli search "deploy key"`}</code>
      </pre>
      <p className="mx-auto mt-3 max-w-3xl text-center text-xs text-fd-muted-foreground">
        Medido em 28/12/2026 no pacote publicado: init 3,25s a frio · add →
        search 4,24s · do shell à memória buscável ~7,5s. Meta &lt; 15s.
      </p>

      <p className="mx-auto mt-2 max-w-3xl text-center text-xs text-fd-muted-foreground">
        <Link href="/en/docs" className="underline decoration-fd-border hover:text-fd-primary">
          English documentation
        </Link>
      </p>

      <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((card) => (
          <Link
            key={card.href}
            href={card.href}
            className="group flex h-full flex-col rounded-2xl border border-fd-border bg-fd-card p-5 text-left transition hover:border-fd-primary/50 hover:bg-fd-accent/40"
          >
            <h2 className="text-base font-semibold group-hover:text-fd-primary">
              {card.title}
            </h2>
            <p className="mt-2 text-sm text-fd-muted-foreground">{card.body}</p>
          </Link>
        ))}
      </div>

      <dl className="mx-auto mt-16 grid max-w-4xl gap-6 text-sm sm:grid-cols-3">
        <div>
          <dt className="font-medium">REST</dt>
          <dd className="mt-1 break-all text-fd-muted-foreground">{REST_URL}</dd>
        </div>
        <div>
          <dt className="font-medium">MCP</dt>
          <dd className="mt-1 break-all text-fd-muted-foreground">{MCP_URL}</dd>
        </div>
        <div>
          <dt className="font-medium">App</dt>
          <dd className="mt-1 break-all text-fd-muted-foreground">{SAAS_URL}</dd>
        </div>
      </dl>
    </main>
  );
}
