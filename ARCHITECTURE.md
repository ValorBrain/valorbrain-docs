# Arquitetura — valorbrain-docs (site de documentação)

Site público de docs em **docs.valorbrain.com.br** (Fumadocs sobre
Next.js). Conteúdo é **regenerado a partir do engine vivo** — este repo não
é a fonte da verdade técnica, é a superfície de publicação.

## Contêineres

| Caminho | Papel |
|---|---|
| `content/` | Fonte MDX da documentação (produto, API, cookbook) |
| `scripts/` | Regeneração: puxa referência do engine ao vivo (OpenAPI, tools, tabelas) |
| `.source/` | Índice gerado pelo Fumadocs a partir de `content/` (não editar à mão) |
| `app/` + `components/` | Shell Next.js/Fumadocs (navegação, busca) |
| `next.config.mjs` | Borda na origem: `X.md` e `Accept: text/markdown` → rota de Markdown (rewrites de config, não middleware), http→https 308, HSTS/nosniff/Referrer-Policy |
| `proxy.ts` | Página inexistente em `/docs` e `/en/docs`: mesma busca da página (`source.getPage`); sem página, status 404 + header que um rewrite de config leva a `/docs/404` ou `/en/docs/404` (o proxy não reescreve para URL absoluta: atrás do túnel isso vira EPROTO) |

## Regras

- Atualização de referência de API **não é editada à mão**: rodar o regen
  (ver `scripts/`) contra o engine; commits `regen:` no histórico mostram o fluxo.
- Conteúdo canônico publicado para clientes sem auth vive também em
  `docsexternos` (`clientes.valor.digital`) — fronteira no PLATFORM-MAP.
