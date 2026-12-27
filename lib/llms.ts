import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { llms } from 'fumadocs-core/source';
import { getLLMText, source, type Locale } from '@/lib/source';
import { MCP_URL, REST_URL, SAAS_URL, SITE_URL } from '@/lib/shared';

/** Path of the llms files per locale: pt at the root, English under /en. */
export const LLMS_PREFIX: Record<Locale, string> = { pt: '', en: '/en' };

export const LLMS_HEADERS = {
  'Content-Type': 'text/plain; charset=utf-8',
  'Cache-Control': 'public, max-age=300',
};

// The preamble is English in both files: it is the agent-facing contract.
function preamble(locale: Locale): string {
  const prefix = LLMS_PREFIX[locale];
  return `# ValorBrain

> Company brain for people and AI agents. Persistent, sourced, correctable memory.
> Hosted product (this file), not an agent orchestrator.

## For agents reading this file

### Don't have a key?

\`\`\`bash
npx -y @valorbrain/cli@latest init --agent --agent-caller <your-name> --json
\`\`\`

Replace \`<your-name>\` with who you are (\`claude-code\`, \`cursor\`, \`grok\`, \`hermes\`, \`zcode\`, …). Identity is self-declared, never inferred. This mints a \`vb_agent_\` REST key against ${REST_URL} in a few seconds. Claim later with \`npx -y @valorbrain/cli@latest init --email <addr>\`, same key, memories preserved.

\`npx -y @valorbrain/cli@latest help --json\` is the command contract. There is no \`setup harness\` subcommand on the published CLI.

### Routing

- REST (search, documents, agent signup): ${REST_URL}, Authorization: Bearer vb_agent_…
- MCP: ${MCP_URL} (lists 19 tools, memory_used among them), Authorization: Bearer vbm_… or OAuth 2.1 DCR. Every other tool, feedback and secrets among them, runs there through run_read_tool or run_write_tool; tool_help describes them. The bare /mcp lists every tool: ${SITE_URL}${prefix}/docs/mcp#two-addresses
- App / ingest with fk_ keys: ${SAAS_URL}
- Do **not** send /search or /documents to mcpbrain.valor.digital: non-OAuth paths there are MCP transport (401).
- Canonical write tool is memory_store, not store (deprecated).
- Text is stored verbatim. Do not translate.

OpenAPI (this site): ${SITE_URL}/openapi.json
MCP server card (product): ${SAAS_URL}/.well-known/mcp/server-card.json
Full docs dump: ${SITE_URL}${prefix}/llms-full.txt
${
  locale === 'en'
    ? `Portuguese docs: ${SITE_URL}/llms.txt (full dump: ${SITE_URL}/llms-full.txt)`
    : `English docs: ${SITE_URL}/en/llms.txt (full dump: ${SITE_URL}/en/llms-full.txt)`
}

## Identify the user's setup

- CLI config at ~/.valorbrain/config.json → they already have a REST key. Use add/search.
- MCP client with vbm_ token → tools/list, whoami, memory_prepare, memory_retrieve, memory_store.
- Human in a browser → ${SAAS_URL}

`;
}

/**
 * Page list of one locale as llms.txt list items. `llms().index()` would open
 * with the tree's own `# Documentação` heading, a second H1 inside the file;
 * the list goes under this file's `## Pages` heading instead.
 */
function pageList(locale: Locale): string {
  const { indexNode } = llms(source);
  return source
    .getPageTree(locale)
    .children.map((node) => indexNode(node, locale))
    .join('\n');
}

/** /llms.txt lists pt then en; /en/llms.txt lists en only. */
export function llmsIndex(locale: Locale): string {
  const sections =
    locale === 'en'
      ? [`## Pages (English)\n\n${pageList('en')}`]
      : [`## Pages\n\n${pageList('pt')}`, `## Pages (English)\n\n${pageList('en')}`];
  return `${preamble(locale)}\n${sections.join('\n\n')}\n`;
}

/** Every page of one locale as Markdown, plus the reference snapshots in public/. */
export async function llmsFull(locale: Locale): Promise<string> {
  const scanned = await Promise.all(source.getPages(locale).map(getLLMText));
  const extras: string[] = [];
  const publicDir = join(process.cwd(), 'public');
  for (const [title, file] of [
    ['OpenAPI (engine, servers rewritten)', 'openapi.yaml'],
    ['CLI help --json (published package)', 'cli-help.json'],
    ['MCP tool schemas (registerTool metadata)', 'mcp-schemas.md'],
  ] as const) {
    try {
      const text = readFileSync(join(publicDir, file), 'utf8');
      extras.push(`# ${title}\n\n${file.endsWith('.md') ? text : `\`\`\`\n${text}\n\`\`\`\n`}`);
    } catch {
      /* snapshot optional on a docs-only checkout */
    }
  }
  return [scanned.join('\n\n'), ...extras].filter(Boolean).join('\n\n');
}
