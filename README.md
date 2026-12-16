# ValorBrain Docs

Public documentation for [ValorBrain](https://valorbrain.valor.digital) —
the company brain for people and agents.

- Site: https://docs.valorbrain.com.br
- Stack: [Fumadocs](https://fumadocs.dev) 16 + Next.js 16
- Agent index: [`/llms.txt`](https://docs.valorbrain.com.br/llms.txt)
- Full dump: [`/llms-full.txt`](https://docs.valorbrain.com.br/llms-full.txt)

Content is written against the npm `latest` of `@valorbrain/cli` (resolved on
the registry at build time; `public/cli-help.json` and the CLI reference carry
its version), the engine tool catalog, and live hosts. If a page disagrees with
`help --json` or `tools/list`, the running surface wins.

```bash
bun install
bun run dev     # http://127.0.0.1:3012
bun run build && bun run start
```

The build ends with `scripts/check-contact.py`: it reads what the build
publishes (`.next` pages, RSC payloads, route bodies, chunks, and `public/`)
and fails on a personal phone number in any spelling, and on the company's
WhatsApp written without the ninth digit. The only number the docs publish is
the company's WhatsApp (`+55 47 99178-7270`), in the footer and as the
Organization `telephone` of the JSON-LD; the `wa.me/554791787270` link keeps
the account's WhatsApp id, which has no ninth digit.

## Pages generated from the engine

The error catalog and the other credential pages (`api/errors`,
`api/token-lifecycle`, `api/rate-limits`, `concepts/tokens`, pt and en, plus
`public/valorbrain-credentials.json`), the MCP catalog page and
`public/mcp-schemas.md` are generated from an engine checkout
(`VALORBRAIN_ENGINE`, default `/opt/valorbrain`) and committed. Never edit them
by hand:

```bash
bun run generate                               # rewrite them from the engine
python3 scripts/generate-reference.py --check  # exit 1 if a committed copy differs
```

CI runs the `--check` against the engine's `main` (job `engine-reference`), so a
PR goes red while a committed copy is behind the engine. Regenerate and commit.

## Pages generated from the public spec and the npm CLI

Six more files come from the network, not from the engine:
`public/openapi.json`, `public/openapi.yaml` and
`content/docs/$/api/generated-rest.mdx` from the public spec
(`https://valorbrain-api.valor.digital/openapi.json`), and
`public/cli-help.json` plus `cli-reference` (pt and en) from `help --json` of the
npm `latest` `@valorbrain/cli`. The prebuild rewrites them on every build, and
the deploy refuses a build that leaves the tree dirty, so they must be committed
as the sources produce them now:

```bash
bun run generate                                      # needs the network, not the engine
python3 scripts/generate-reference.py --check-public  # exit 1 if a committed copy differs, or a source is unreachable
```

The `--check-public` runs daily in `verify-public-path` (and on a manual run),
not on PRs: the spec and the CLI move without a commit here. When that job goes
red, its log names each file and the first lines of the diff. Run
`bun run generate`, commit the files it rewrites in a PR and merge it before the
next deploy. The check never writes; unit tests for it run in `docs-ci`
(`python3 -m unittest discover -s scripts -p 'test_*.py'`).
