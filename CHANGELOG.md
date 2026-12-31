# Changelog

All notable changes to the ValorBrain documentation site are documented in this
file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Guide `ask-a-colleague-through-their-claude` (pt + en): a question to a colleague goes from one person's Claude to the
  other's, and the answer comes back to the conversation that asked. The setup, the approval before a message goes out, the
  scheduled task of the morning, who sees a message and what it doesn't do. The Claude pages link to it.
- `HowTo` JSON-LD on the 48 pages (24 pt + 24 en) that walk through a real
  procedure: 16 guides whose solution is an ordered list or numbered steps,
  the seven integration pages and the quickstart.
  A page opts in with `howto: { name, section? }` in its frontmatter;
  `lib/howto.ts` reads the steps from the page itself (numbered headings
  first, then the first ordered list with 3 or more items), so the structured
  data can't drift from what the reader sees, and the build fails when a page
  declares a procedure with fewer than 3 steps. Pages without steps have no
  HowTo. `check-seo.py` checks every docs page: one HowTo at most, `@id`
  `<canonical>#howto`, `url`, `inLanguage`, at least 3 `HowToStep` in order,
  each step's text (and name) visible on the page, a required step count on a
  few pages and no HowTo on pages that hold no procedure. Three procedures
  split by a code block or a paragraph now render as one `<ol>`
  (`correct-a-fact`, the ten-minute check of
  `claude-md-agents-md-cursor-rules-one-source`, the 15-minute drill of
  `headless-and-scheduled-agent-runs-what-they-start-with`).
- `Last-Modified` response header on the home and every docs page (pt + en):
  the last commit of the page's source as an HTTP-date in GMT, the same
  instant as its JSON-LD `dateModified` and its sitemap `<lastmod>`. Set by
  `proxy.ts`, so prerendered pages carry it too; missing pages (404) and the
  markdown twins don't. `check-seo.py` fails when a page has no
  `Last-Modified`, when it is not an HTTP-date in GMT, or when it differs from
  the newest `dateModified` of the page's JSON-LD.
- Freshness and image signals on every docs page: a page that is not a guide
  carries a `WebPage` JSON-LD with `dateModified` (the last commit of its
  source, the same date as its sitemap `<lastmod>`); the footer opens with
  `© <year> ValorBrain`; the ValorBrain symbol in the header, the home and the
  guide call-to-action has `alt="ValorBrain"` (still `aria-hidden`).
  `check-seo.py` fails when a docs page has no JSON-LD `dateModified` with an
  offset, when an `<img>` has an empty alt, or when the footer lacks the
  current year after `©`.
- English llms files: `/en/llms.txt` lists the English pages and
  `/en/llms-full.txt` dumps them, both `text/plain; charset=utf-8`. `/llms.txt`
  keeps the Portuguese list under `## Pages` and adds the English one under
  `## Pages (English)`, without the extra `# Documentação` H1 the fumadocs index
  opened with. `check-edge.sh` checks the four llms files and that `/llms.txt`
  lists English guides; `check-links.py` starts from the English files too.
- Structured data and share tags for AI search and link previews: the home
  declares its canonical, Open Graph and Twitter tags with a 1200x630 image
  (`/og/home.png`) and `Organization` + `WebSite` JSON-LD (the same
  `Organization` `@id` as valorbrain.com.br); every docs page (pt + en)
  carries a `BreadcrumbList` that walks each section index above it.
- `scripts/check-seo.py`: fails when the home loses its canonical, Open Graph
  tags, image or JSON-LD, or when a sitemap page has no breadcrumb, skips a
  section above it or ends on a URL that is not its canonical. Run it against
  a started server: `python3 scripts/check-seo.py http://127.0.0.1:3012`.
- Devin integration page (pt + en, FB-0196): a custom MCP over HTTP with
  OAuth at Devin's Personal, Organization or Enterprise scope (Access Personal
  on shared scopes), the Connect step for each person, Devin's warning that
  Personal access is not a security boundary, and when an Auth Header token
  fits (Personal scope, your own token).
- Credential pages generated from the engine's credential matrix (pt + en):
  "Tokens" (rewritten), "Ciclo de vida dos tokens" / "Token lifecycle",
  "Limites de requisição" / "Rate limits" and "Catálogo de erros" / "Error
  catalog", written by `bun <engine>/scripts/credential-docs.ts write --docs`,
  plus the matrix snapshot at `/valorbrain-credentials.json`.
- `scripts/check-credential-matrix.py`: fails when a generated page was edited
  by hand or comes from another matrix; `docs-ci` runs it after the build and
  the daily workflow runs it with `--live` against the engine's
  `/.well-known/valorbrain-credentials.json`.
- "Conectar" / "Connect" (integrations): the canonical path to a working
  `vbm_`, mirroring `https://valorbrain.com.br/connect.md`.
- "O que sai da sua máquina" / "What leaves your machine" (concepts): per
  harness, what each hook sends, endpoint, credential, cadence and opt-out,
  extracted from the hook and adapter code.
- `scripts/check-links.py` (crawl, 0 broken links, every docs page has a
  `.md` twin), `scripts/check-edge.sh` (http→https 308, HSTS, nosniff,
  Referrer-Policy, Markdown twins) and `scripts/check-tool-count.py`, run by
  the new `docs-ci` workflow; the daily workflow runs the first two live.
- Codex, Gemini CLI and VS Code integration pages.
- `/sitemap.xml` (every pt and en page plus the home, hreflang `pt-BR`/`en`/
  `x-default` alternates, `lastmod` from the last commit of each source file)
  and `/robots.txt` pointing to it. Docs pages declare the same hreflang
  alternates in their HTML head.
- `scripts/check-cli-version.py`: the CLI version the docs publish must be the
  npm `latest`; `docs-ci` checks the build, the daily workflow checks the live
  host.
- `check-links.py` also fails when `/robots.txt` lacks the sitemap, when a
  sitemap entry is not a 200 HTML page (redirects included), when a crawled
  page is missing from the sitemap, and, on the live host, when Cloudflare
  email obfuscation rewrote a page's text (`data-cfemail`).

### Changed

- 2026-12-31: "What leaves your machine" (PT + EN) describes connect 0.17.3 and says how to set a folder's project with
  `--project`, now that the prompt hook reads what it saves. It also says that a name saved by 0.16.2 to 0.17.2, which no
  hook read, goes with the prompts of that folder from 0.17.3 on.
- 2026-12-31: "Connect" (PT + EN) has a ChatGPT section with its own address, `/mcp?profile=chatgpt`, the seven steps
  and the nine tools to expect; the page used to send ChatGPT to `?profile=team`, which was never tested there. It says
  what we tested (ChatGPT on the web, a personal Free account) and what only OpenAI documents. `check-team-tools.py`
  judges a section that gives that address by its nine tools, not by the team address's.
- 2026-12-31: "What leaves your machine" (PT + EN) describes connect 0.17.2 and rules contract v9; it stopped at 0.14.1 and
  v8. New: the Antigravity and Devin CLI sections, the optional `project` field of the prompt call, the retries, the
  self-heal interval per harness and its second manifest request on the team address. Corrected: the page said no hook reads
  the transcript with the upload off. On Codex, every hook that calls the network reads the first line of the rollout to tell
  a scripted run, and the stop reads its end to see whether the turn already saved to memory. Both reads stay on the machine;
  only the run-kind verdict leaves.
- 2026-12-26: the team address (`/mcp?profile=team`) lists 19 tools and runs every tool of `/mcp`. The MCP page, the
  quickstart, the connect, Claude Code, agentes.chat and OpenClaw pages, the integrations and docs home loops, three guides
  and `llms.txt` (PT + EN) no longer send the reader to `/mcp` for `memory_used`, `feedback` or a correction: `memory_used`
  is listed, and the rest runs through `run_read_tool` and `run_write_tool` (`tool_help` describes them). The OAuth sign-in
  on that address offers the vault, with "no access" preselected. The Claude Code page says what the installed rules ask
  now and that an existing install gets them by running `npx -y @valorbrain/connect@latest` again.
  `check-team-tools.py` counts the 19 as listed and asks a page that names another tool to say it runs through
  `run_read_tool` or `run_write_tool`, or to link the two addresses.
- Three guides (PT + EN) point to the study of 308 teams that share context
  with AI agents: the checks that keep an instruction file true
  (`claude-md-agents-md-cursor-rules-one-source`), how common it is for
  knowledge to stay in one repository
  (`decisions-across-repositories-what-agents-read`) and when files are enough
  (`shared-memory-for-multi-agent-mcp-teams`).
- Type-checking runs on TypeScript 7: `@typescript/native` (`typescript@7`)
  provides `tsc`, and `bun run build` runs `bun run types:check` before
  `next build`, which no longer type-checks on the TS 6 API
  (`typescript.ignoreBuildErrors`). `typescript` is the
  `@typescript/typescript6` compatibility package, so ESLint and Next keep the
  TS 6 API.
- Credential pages (pt + en: tokens, token lifecycle, rate limits, error
  catalog) and `/valorbrain-credentials.json` regenerated from engine matrix
  `1e1ecfce3a57` (agentxagi/valorbrain#556, was `9d2b630103a5`): the connect
  device flow issues one token per computer, shared by the agents on it.
- "O que sai da sua máquina" / "What leaves your machine" (pt + en): OpenCode
  joins the opt-in transcript. With `--transcript on` (plugin v2, connect ≥
  0.12.0), the plugin reads the main session on `session.idle`, writes it to
  `~/.valorbrain/state/opencode/<session>.jsonl` (0600; no reasoning, attachments
  or synthetic parts; tool input and output each capped at 2,000 characters with
  a truncation marker; files idle for 7 days removed) and connect's
  stop uploads it under the same rules as Claude Code and Grok. Subagent
  sessions and aborted or failed turns never go; off, the session is not read.
- "O que sai da sua máquina" / "What leaves your machine" (pt + en): Codex,
  Gemini CLI, Kiro and Cursor join the opt-in transcript (connect ≥ 0.12.0;
  Claude Code and Grok stay at ≥ 0.10.1). The page no longer says their hooks
  never upload. It now lists where the Stop hook finds each file (Codex
  rollout, Gemini session file, Kiro `messages.jsonl` / legacy
  `cli/<id>.jsonl` by `session_id` with the cwd hash or a scan, Cursor
  `transcript_path` or `agent-transcripts/<conversation_id>.jsonl`), the size
  rule (JSONL tail cap at 8 MiB; a single-file JSON over 8 MiB is not sent),
  the runs that never upload (`codex exec`/`mcp-server`/SDK/sub-agents from
  `session_meta`, `gemini -p`/query argument/CI/sub-agents, `kiro-cli
  --no-interactive` and legacy ACP sessions, `cursor-agent -p` and
  non-completed turns, a Stop arriving through another harness's hook file),
  the local `ps` check and that it is skipped where there is no `ps`, and
  Claude Code's `sessionAttended` (`CLAUDE_CODE_SESSION_ATTENDED=0` skips the
  upload, `=1` sends `sessionAttended: "1"`). Mirrors
  `packages/connect/README.md` at `@valorbrain/connect` v0.12.0.
- "O que sai da sua máquina" / "What leaves your machine", Quickstart and
  Connect (pt + en): corrected the claim that Gemini CLI strips the hook
  environment. Gemini CLI 0.43 passes its process environment to hooks and
  filters it only with `security.environmentVariableRedaction.enabled` (drops
  secret-like names such as `VALORBRAIN_TOKEN`) or on a GitHub runner
  (allowlist only). So `VALORBRAIN_SEND_PROMPT` / `VALORBRAIN_CHECKPOINT` /
  `VALORBRAIN_SEND_TRANSCRIPT` work on Gemini except on a GitHub runner, where
  `CI` / `GITHUB_ACTIONS` do not reach the hook either; the switches saved in
  `connect.json` always work.
- Quickstart and Connect (pt + en), step 2: Claude Code, Codex, Kiro, Gemini CLI
  and Cursor get one `@valorbrain/connect` command (`--harness <id>`) for MCP +
  rules + hooks, with the consent (the prompt of each turn goes to the
  workspace), the opt-outs connect 0.9.0 has (`--prompt off`, `--checkpoint
  off`, the `VALORBRAIN_SEND_PROMPT` / `VALORBRAIN_CHECKPOINT` env except on
  Gemini CLI) and a link to "What leaves your machine". No hooks: the same
  command with `--mcp-only` (also how to drop only the hooks later); `--remove`
  is described as undoing everything (MCP entry, rules, hooks, saved
  credentials). The MCP snippets stay for other clients and wiring by hand
  (engine #420, #428).
- "What leaves your machine" (pt + en) describes connect 0.9.0: the hook pin
  and `plugin_version` 0.9.0, `--checkpoint off` as a saved per-harness switch
  (the only one on Gemini CLI; the env var wins elsewhere), `--mcp-only` per
  harness (no effect on Hermes, whose plugin keeps sending the prompt),
  `--remove` undoing everything, `--status` showing the mode, and Codex
  installs from before 0.9.0 keeping 0.8.1 hooks until the installer is re-run
  (only `VALORBRAIN_CHECKPOINT=off` works there meanwhile).
- "What leaves your machine" (pt + en) describes connect 0.8.0: per-harness
  prompt opt-out (`--prompt off`, `VALORBRAIN_SEND_PROMPT=off`), Hermes
  transcript opt-in only (`--transcript on`), signed manifests checked before
  self-heal writes, and hand-edited files left alone (logged in
  `~/.valorbrain/connect.log`).
- API reference (pt + en): the OpenAPI table describes the engine's public spec
  (client routes only), the app's spec (client routes plus ingest and device
  flow) and where the credential matrix is served; Cards for the new pages.
- Quickstart, CLI, REST, REST cookbook, claim, usage and integrations pages
  (pt + en) follow the credential matrix: `vbm_` is the client credential on
  MCP and REST, `vb_agent_` is the legacy account key (REST and claim), no
  `X-Tenant-ID`, no engine master or admin secrets, and the claim does not
  create an app login.
- "What leaves your machine" quotes the hosted hook command at its pin,
  `npx -y @valorbrain/connect@0.7.0 hook …` (pt + en), as the engine renders it;
  it showed the unpinned command.
- `CLI reference` is generated from `help --json` of the npm `latest`
  `@valorbrain/cli` by `scripts/generate-reference.py` (pt + en); no
  hand-written flags. The version is read from the npm registry and the CLI
  runs pinned to it, so a stale npx cache cannot document an old CLI.
- The MCP tool count is published once, on the generated catalog page; other
  pages link to it. The catalog parser no longer drops entries whose note has
  braces (`task_state`), so the count matches `src/tool-catalog.ts` (84).
- Quickstart, MCP, CLI and integration pages follow the onboarding contract
  (`https://valorbrain.com.br/connect.md`, `vbm_` on MCP, per-client config).
- "Copy Markdown" points to the public `<page>.md` URL.
- Connectors (pt + en): the eight connectors the app ships (Notion, Google
  Drive, Slack, GitHub, Linear, HubSpot, Jira, Granatum), which credential each
  takes, and "paid plans" instead of the retired Starter plan name.
- `REST (generated)` and `/openapi.json` come from the engine's public spec
  (client routes only) and nothing else: the generator writes the REST page
  again (it had stopped in the i18n split, leaving a 232-operation snapshot
  with admin routes), and the engine repo's YAML (admin and ops routes) is no
  longer a fallback; an unreachable spec keeps the committed snapshot. REST,
  REST endpoints and Hosts pages (pt + en) drop the stale "4-path discovery
  document" and "116 paths" claims.
- `verify-public-path.sh`: the docs spec must carry the core client routes;
  the daily run (`SPEC_PARITY=1`) requires the engine's public path set,
  replacing the old "≥ 100 paths" floor.

### Fixed

- 2026-12-31: connect 0.17.2 leaves no token in the `.valorbrain-bak` copies, and the pages below still told people to delete
  them. They now say what is left to do: revoke the token, and run `--remove` again if it ran with 0.17.1 or older.
  The commands in "What leaves your machine" use `@latest`: without it, npm 8 runs the version already in its cache.
- 2026-12-31: the connect page, the quickstart and "What leaves your machine" (PT + EN) said `--remove` undoes everything.
  The token stays in the `.valorbrain-bak` copy of the MCP configuration and is still valid (connect 0.17.1). The pages now
  say so, with how to find the copies and where to revoke the token. The "Turn off" line of each of the 9 clients in "What
  leaves your machine" carries the same exception and links to it.
- A missing page inside `/docs` or `/en/docs` answered 404 with Next's bare
  error document (`<html id="__next_error__">`: no `lang`, no docs layout,
  Next's English text on the Portuguese side too). `proxy.ts` now runs the
  page's own lookup first and sends a path with no page, with status 404, to
  `/docs/404` or `/en/docs/404`: the docs layout, `<html lang>` and text of
  that language, `noindex`. `check-seo.py` checks both, with and without the
  tunnel's `X-Forwarded-Proto: https`. The language switch no longer
  prefetches (on a 404 its twin is missing too).
- That 404 body had no `[grid-area:main]`, so the docs layout's grid placed it
  in the first free cell, beside the header: at 390px the header got half the
  width and its search and menu buttons went off screen. It is now a `<main>`
  in the main area, and `check-seo.py` fails when the 404's `<h1>` is outside
  it.

- `public/guides/*.py` (the guide scripts) is served as
  `text/plain; charset=utf-8`: as `application/octet-stream` with `nosniff` the
  browser downloaded it instead of showing it. `check-edge.sh` checks it.
- Quickstart and claim pages: `@valorbrain/cli@0.1.0` and `you@company.com`
  were rewritten by Cloudflare email obfuscation into "[email protected]".
- `/docs/<page>.md` and `Accept: text/markdown` returned 500 behind the
  tunnel: the middleware rewrite was proxied to `https://localhost:3012`
  (`X-Forwarded-Proto: https`). Now config rewrites, in-process; `/en/docs/…md`
  works too.
- Origin edge: `X-Forwarded-Proto: http` → 308 to https; HSTS
  `max-age=31536000` (no includeSubDomains, no preload), `nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`.
- "Edit on GitHub" pointed at `content/docs/$/…` for regular pages.
- English pages (`/en/docs/…`) were served as `<html lang="pt-BR">`, so screen
  readers and crawlers read them as Portuguese. One root layout per language
  now (`app/(pt)/layout.tsx`, `app/en/layout.tsx`) writes `lang="en"` there;
  a URL no route matches gets `app/global-not-found.tsx` (pt-BR).
  `scripts/check-seo.py` fails when a sitemap page's `<html lang>` is not its
  language.

### Security

- Next.js 16.4.2 (from 16.3.3), React 19.3.1 and sharp 0.35.5: the
  October 14, 2026 Next.js security update (GHSA-673q-mjm6-r5xr, CVE-2026-96889
  / GHSA-2464-fhr4-w9xw, GHSA-p3m5-59mp-jv5r) and the React advisories
  GHSA-xqc2-xf4c-x3h3 and GHSA-h3gv-c5rc-p453.

## [0.0.23] - 2026-09-23

### Added

- OpenBao, CI database isolation and security remediation plan with evidence
  and explicit remaining debts.
- Token continuity, service recovery and green-suite records.

### Changed

- Regenerated `public/openapi.json` and `public/openapi.yaml` timestamps.

[Unreleased]: https://github.com/ValorBrain/valorbrain-docs/compare/v0.0.23...HEAD
[0.0.23]: https://github.com/ValorBrain/valorbrain-docs/compare/v0.0.22...v0.0.23
