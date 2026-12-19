import { ImageResponse } from 'next/og';
import { DOCS_OG_RESPONSE, DocsOGImage } from '@/lib/og';
import { appName } from '@/lib/shared';

export const dynamic = 'force-static';
export const revalidate = false;

/** og:image of the docs home (HOME_OG_IMAGE in app/(pt)/(home)/page.tsx). */
export function GET() {
  return new ImageResponse(
    <DocsOGImage
      title="Construa com o ValorBrain"
      description="Memória persistente via MCP, REST e CLI, com fontes citáveis e fatos corrigíveis."
      site={appName}
    />,
    DOCS_OG_RESPONSE,
  );
}
