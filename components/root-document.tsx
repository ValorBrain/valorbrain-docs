import { RootProvider } from 'fumadocs-ui/provider/next';
import '@/app/global.css';
import { Hanken_Grotesk, JetBrains_Mono } from 'next/font/google';
import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { Attribution } from '@/components/attribution';
import { SITE_URL } from '@/lib/shared';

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
 * The <html> and <body> every root layout renders. There is one root layout
 * per language (app/(pt)/layout.tsx and app/en/layout.tsx) because the root
 * layout is the only place that writes <html lang>, and it does not get the
 * path: a single root layout would announce the English pages as Portuguese.
 */
export function RootDocument({ lang, children }: { lang: DocumentLang; children: ReactNode }) {
  return (
    <html
      lang={lang}
      className={`${hanken.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <body className="flex min-h-screen flex-col">
        <RootProvider>{children}</RootProvider>
        <Attribution />
      </body>
    </html>
  );
}
