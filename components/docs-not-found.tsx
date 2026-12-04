import type { Metadata } from 'next';
import Link from 'next/link';
import type { Locale } from '@/lib/source';

const copy = {
  pt: {
    title: 'Página não encontrada',
    lead: 'Este endereço não existe na documentação. A página pode ter mudado de nome ou saído do ar.',
    home: 'Início da documentação',
    homeHref: '/docs',
    guides: 'Guias',
    guidesHref: '/docs/guides',
  },
  en: {
    title: 'Page not found',
    lead: 'This address does not exist in the docs. The page may have been renamed or removed.',
    home: 'Docs home',
    homeHref: '/en/docs',
    guides: 'Guides',
    guidesHref: '/en/docs/guides',
  },
} as const;

/** <title> of the 404 inside /docs and /en/docs (the root template adds "· ValorBrain Docs"). */
export function docsNotFoundMetadata(locale: Locale): Metadata {
  return { title: copy[locale].title, robots: { index: false } };
}

/**
 * 404 body for a missing page inside /docs or /en/docs, in that language's
 * root layout (<html lang>) and docs layout (nav, search, footer). Rendered by
 * the /404 page of each language, where proxy.ts sends a path with no page
 * (status 404). A client-side navigation to such a path gets the 404 response
 * and Next reloads it as a full page, so it lands here too.
 */
export function DocsNotFound({ locale }: { locale: Locale }) {
  const t = copy[locale];
  // The docs layout is a named grid: a child without [grid-area:main] is
  // auto-placed in the first free cell and pushes the header aside (at 390px
  // the header lost half the width and its buttons went off screen).
  return (
    <main className="mx-auto flex w-full max-w-xl flex-col items-center justify-center gap-4 px-6 py-24 text-center [grid-area:main]">
      <p className="text-sm font-semibold text-fd-muted-foreground">404</p>
      <h1 className="text-2xl font-semibold">{t.title}</h1>
      <p className="text-fd-muted-foreground">{t.lead}</p>
      <p className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
        <Link href={t.homeHref} className="font-medium text-fd-primary hover:underline">
          {t.home}
        </Link>
        <Link href={t.guidesHref} className="font-medium text-fd-primary hover:underline">
          {t.guides}
        </Link>
      </p>
    </main>
  );
}
