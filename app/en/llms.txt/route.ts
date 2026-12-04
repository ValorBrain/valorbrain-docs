import { LLMS_HEADERS, llmsIndex } from '@/lib/llms';

export const revalidate = false;

export function GET() {
  return new Response(llmsIndex('en'), { headers: LLMS_HEADERS });
}
