import { DocsNotFound, docsNotFoundMetadata } from '@/components/docs-not-found';

export const metadata = docsNotFoundMetadata('en');

/** An /en/docs URL with no page, with status 404 (proxy.ts + rewrite in next.config.mjs). */
export default function Page() {
  return <DocsNotFound locale="en" />;
}
