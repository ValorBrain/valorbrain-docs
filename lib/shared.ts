export const appName = 'ValorBrain';
export const docsRoute = '/docs';
export const docsImageRoute = '/og/docs';
export const docsContentRoute = '/llms.mdx/docs';

/** Set by proxy.ts on a docs URL with no page; next.config.mjs rewrites it to the 404 page. */
export const DOCS_MISSING_HEADER = 'x-docs-missing-page';

// Canonical docs host (2026-09-25): docs.valorbrain.com.br — the brand's own
// CF zone covers *.valorbrain.com.br on Universal SSL. docs.valor.digital 301s here.
export const SITE_URL = 'https://docs.valorbrain.com.br';
export const SITE_URL_LEGACY = 'https://docs.valor.digital';
export const SAAS_URL = 'https://valorbrain.valor.digital';
export const REST_URL = 'https://valorbrain-api.valor.digital';
// The address a new install gets: the 15-tool team profile. The bare /mcp (every tool) stays for existing installs
// and Hermes; OAuth metadata keeps MCP_ORIGIN.
export const MCP_URL = 'https://mcpbrain.valor.digital/mcp?profile=team';
export const MCP_ORIGIN = 'https://mcpbrain.valor.digital';

export const gitConfig = {
  user: 'ValorBrain',
  repo: 'valorbrain-docs',
  branch: 'main',
};
