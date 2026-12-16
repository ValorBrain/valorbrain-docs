import { searchLocale, source } from '@/lib/source';
import { createFromSource } from 'fumadocs-core/search/server';

const server = createFromSource(source);

/**
 * Docs search. `locale` is mapped to a source locale before the index sees it:
 * `?locale=pt-BR` or `en-US` used to answer `[]` (#564). No `locale` keeps the
 * index default (pt).
 */
export async function GET(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const tag = url.searchParams.get('locale');
  if (tag !== null) url.searchParams.set('locale', searchLocale(tag));
  return server.GET(new Request(url, request));
}
