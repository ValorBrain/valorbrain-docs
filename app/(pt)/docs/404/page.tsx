import { DocsNotFound, docsNotFoundMetadata } from '@/components/docs-not-found';
import { DEFAULT_LOCALE } from '@/lib/source';

export const metadata = docsNotFoundMetadata(DEFAULT_LOCALE);

/** A /docs URL with no page, with status 404 (proxy.ts + rewrite in next.config.mjs). */
export default function Page() {
  return <DocsNotFound locale={DEFAULT_LOCALE} />;
}
