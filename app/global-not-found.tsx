import type { Metadata } from 'next';
import Link from 'next/link';
import { RootDocument, rootMetadata } from '@/components/root-document';

export const metadata: Metadata = {
  ...rootMetadata,
  title: 'Página não encontrada · ValorBrain Docs',
};

/**
 * 404 for a URL no route matches (/x, /en/x). With one root layout per
 * language there is no app/layout.tsx to wrap it, so it renders its own
 * document (experimental.globalNotFound in next.config.mjs). A missing page
 * inside /docs or /en/docs still renders in that language's root layout.
 */
export default function GlobalNotFound() {
  return (
    <RootDocument lang="pt-BR">
      <main className="mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center gap-4 px-6 py-24 text-center">
        <p className="text-sm font-semibold text-fd-muted-foreground">404</p>
        <h1 className="text-2xl font-semibold">Página não encontrada</h1>
        <p className="text-fd-muted-foreground">
          <Link href="/docs" className="font-medium text-fd-primary hover:underline">
            Ir para a documentação
          </Link>
          {' · '}
          <Link href="/en/docs" lang="en" className="font-medium text-fd-primary hover:underline">
            English docs
          </Link>
        </p>
      </main>
    </RootDocument>
  );
}
