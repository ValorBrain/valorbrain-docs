import { RootProvider } from 'fumadocs-ui/provider/next';
import '@/app/global.css';
import { Hanken_Grotesk, JetBrains_Mono } from 'next/font/google';
import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { Attribution } from '@/components/attribution';
import { identityJsonLd, JsonLd } from '@/lib/jsonld';
import { SAAS_URL, SITE_URL } from '@/lib/shared';
import type { Locale } from '@/lib/source';
import { ptUiTranslations } from '@/lib/ui-i18n';

/* Brand V. v2.0.0: Hanken Grotesk é a única sans (wordmark/display 800,
   rótulos 600, corpo 400/500); JetBrains Mono para código. Geist saiu. */
const hanken = Hanken_Grotesk({
  subsets: ['latin'],
  variable: '--font-hanken',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-jetbrains',
});

export const rootMetadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: 'ValorBrain Docs',
    template: '%s · ValorBrain Docs',
  },
  description:
    'Documentação do ValorBrain, o cérebro da empresa para pessoas e agentes. Memória persistente via MCP, REST e CLI, com fontes citáveis e fatos corrigíveis.',
  applicationName: 'ValorBrain Docs',
  // <meta name="author">: the same author valorbrain.com.br declares.
  authors: [{ name: 'ValorBrain', url: 'https://valorbrain.com.br/' }],
  icons: {
    // Brand V. v2.0.0: gerados dos SVGs oficiais do kit
    // (valorbrain-platform/deliverables/brand-kit — ADR 0004).
    icon: [
      { url: '/favicon.svg', type: 'image/svg+xml' },
      { url: '/favicon.ico', sizes: '48x48', type: 'image/x-icon' },
      { url: '/icon-192.png', sizes: '192x192', type: 'image/png' },
      { url: '/icon-512.png', sizes: '512x512', type: 'image/png' },
    ],
    apple: [{ url: '/apple-touch-icon.png', sizes: '180x180', type: 'image/png' }],
  },
};

/** `lang` of the <html> of each root layout: pt under /, /docs; en under /en. */
export type DocumentLang = 'pt-BR' | 'en';

/**
 * fumadocs-ui context of each language. `locale` is the source locale, not the
 * <html lang>: the search dialog sends it as `?locale=` and the index only knows
 * pt and en (#564). pt also gets the pt-BR chrome strings; en keeps the defaults.
 */
const UI_I18N: Record<DocumentLang, { locale: Locale; translations?: Record<string, string> }> = {
  'pt-BR': { locale: 'pt', translations: ptUiTranslations },
  en: { locale: 'en' },
};

/**
 * Where an agent finds what it can call, on every page (the docs are where
 * agents land to learn the API): the MCP server card, this host's A2A agent
 * card and its OpenAPI document. Same rels valorbrain.com.br links.
 */
export const DISCOVERY_LINKS = [
  { rel: 'mcp', href: `${SAAS_URL}/.well-known/mcp/server-card.json`, type: 'application/json' },
  { rel: 'agent-card', href: '/.well-known/agent-card.json', type: 'application/json' },
  { rel: 'service-desc', href: '/openapi.json', type: 'application/vnd.oai.openapi+json;version=3.1' },
] as const;

/**
 * The <html> and <body> every root layout renders. There is one root layout
 * per language (app/(pt)/layout.tsx and app/en/layout.tsx) because the root
 * layout is the only place that writes <html lang>, and it does not get the
 * path: a single root layout would announce the English pages as Portuguese.
 * It is also the only RootProvider of the page: a second one nested in a layout
 * mounts a second search dialog, and Ctrl+K opened both (#564).
 */
export function RootDocument({ lang, children }: { lang: DocumentLang; children: ReactNode }) {
  return (
    <html
      lang={lang}
      className={`${hanken.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        {DISCOVERY_LINKS.map((link) => (
          <link key={link.rel} rel={link.rel} href={link.href} type={link.type} />
        ))}
      </head>
      <body className="flex min-h-screen flex-col">
        <JsonLd data={identityJsonLd(lang)} />
        <RootProvider i18n={UI_I18N[lang]}>{children}</RootProvider>
        <Attribution />
      </body>
    </html>
  );
}
