# Sunpool / Ultron / CodeNomad stack — repo notes extraction

Date: 2026-12-22. Scope: what is actually present on this machine, extracted from
`TOOLS/openultron`, `TOOLS/openultron-voice` (OpenUltron-1), `starworld`,
`TOOLS/kiri`, `TOOLS/mcpfs` and `TOOLS/vibe-kanban`.

**Honesty rule for this document:** a topic is marked ABSENT when no artifact
exists locally. Nothing is filled in from memory or assumption. "Present" means
a path was verified by search.

---

## 1. Sunpool

- **The real repo: `~/sunpooltech`** (found at search depth 3 on the second pass).
  Standalone source for the **SUN&POOL** site served at
  `https://sunpool.tokenizin.com/`: Cloudflare → Kiri `sunpool-web` on
  `127.0.0.1:9996`, portal sidecar on `:9995`.
  - Layout (from its README): `web/` Next.js app, `portal/` client portal
    sidecar, `compose.kiri.yml` + `docs/deployment/kiri.md` (Kiri stack: web,
    portal, **Postgres, MinIO**), `DEPLOY.md` runbook, `deployment/` retired
    LaunchAgent, `assets/brand/`, `docs/` domain truth + redesign specs,
    `zenstack/` data model and migrations, `tasks/` + `evidences/`.
  - Redesign workflow: `/sunpool-start`, `/sunpool-audit`, `/sunpool-verify`
    commands, `sunpool-design-reviewer` / `sunpool-claims-checker` agents,
    `docs/redesign/` audit-decisions-spec-backlog.
  - `DEPLOY.md`: release via `bun run kiri:release:sunpool --ref <git-ref>`;
    port 9999 must stay free (legacy origin retired 2026-12-08).
- **Client briefs:** `TOOLS/mcpfs/docs/client-briefs/sunpool-backoffice-automation-brief.{en,ru}.{md,html}`.
- **Design SSOT:** `~/SSOT of SunPoolTech Design Overview-project/`
  (`SunPool Design Spec.html`, `SunPool Glass App.html`, `SunPool Frontend Review.html`, `app/liqui-sunpool.css`).
- A StarWORLD worktree `sunpooltech-redesign-decb0f` also exists under `starworld/.claude/worktrees/`.
- **Hardening / scalability / Russian-market infra:** the deployment truth is
  `sunpooltech/DEPLOY.md` + `docs/deployment/kiri.md` + the D22/D23 decisions
  in `docs/redesign/02-decisions.md`. No separate hardware-hardening document
  was found (see §15).

## 2. OpenUltron and OpenUltron-voice

- **OpenUltron:** `TOOLS/openultron` (git `tokenizin/openultron`). Holds
  `docs/`, `deploy/kiri/`, `tasks/`, `.nomadworks/`, `.opencode/`, `src/`.
- **OpenUltron-voice (the fork):** `TOOLS/openultron-voice` = `OpenUltron-1`
  (git `tokenizin/OpenUltron-1`). Holds `src/ultron/` (server, speech,
  channels, connectors, engine, tools), `frontend/` (React HUD),
  `desktop/` (Tauri app), `rust/crates/`, `deploy/docker/`, `docs/`.
- **Integration review (this repo):**
  `docs/design/2026-12-22-codenomad-nomadworks-integration-review.md` covers
  Ultron ↔ CodeNomad ↔ NomadWorks: safety defects S1–S4, correctness findings
  T1–T8 / M1–M5 / U1–U5, and the target design with an Ultron↔CodeNomad
  message contract.

## 3. CodeNomad, NomadWorks, sidecar, tasks, workflows, handoff

- **CodeNomad config:** `openultron/.codenomad/` (`nomadworks.yaml`,
  `nomadworks/agents`, `runtime`).
- **NomadWorks:** `openultron/.nomadworks/` (agents, policies,
  `nomadworks.yaml`).
- **Sidecar skills/instructions:** `openultron/.opencode/skills/`
  `sidecar-management`, `sidecar-playbook`, `sidecar-sync`; plus
  `openultron/.opencode/instructions/sidecar-creation.md`.
- **Task management:** skill `task-management`; task registries
  `tasks/{current,done}.md` with `tasks/{todo,done,blocked}/`; routing model in
  `docs/core/task_model.md` (complexity / track / slice).
- **Workflows/handoff:** workflow scope contracts
  (`docs/core/workflow-scope-contract.md`), the specialist handoff contract
  (Summary / Work Performed / AC Coverage / Documentation Impact / Open Risks /
  Next Step) defined in `.nomadworks/agents/`, and the delegated task lifecycle
  run in this session (PMA → developer → QA → tech_lead closure).

## 4. Plugins and MCPs

- **Plugins** (`openultron/.opencode/plugin/`): `capability-gate.ts` (start
  gate), `env-loader.ts`; plus `.mjs` plugins listed in `opencode.json`:
  `i-have-adhd`, `understand-anything`, `roster`.
- **MCP servers** in `openultron/opencode.json`: `Brand3dObsidianMCP`,
  `Deepgram`, `HyperAgent`, `ObsidianKnowledgeMCP`,
  `OpenZeppelinConfidentialContracts`, `OpenZeppelinSolidityContracts`,
  `Tavily`, `agent-skills`, `chrome-devtools`, `starworld-main`.
- **Notion MCP** (`tokenizin_notion`) is available in this session; a separate
  `starworld/notion-mcp` implementation exists in StarWORLD.

## 5. Agents and subagents

- **45 agent definitions** in `openultron/.nomadworks/agents/`:
  product_manager, business_analyst, tech_lead, technical_architect, developer,
  qa_engineer, workflow_runner, ui_ux_designer, mui_engineer, solidity-architect,
  contract_security_auditor, video-analyst, cinematic-3d-visualizer, opencoder,
  openagent, eval-runner, copywriter, technical-writer, data-analyst, ceo, cto,
  cmo, cso, cfo, cao, coo, venue_operations_manager, delivery_manager, infra_sme,
  dev_ops, matriza-local, vercel-mig-pm, evm_optimization_engineer,
  upgrade_specialist, local-developer, hyperagent-developer,
  hyperagent-developer-prestix-vip, hyperagent-nomad-conductor,
  hyperagent-code-nomad, hyperagent-nomad-works,
  frontend_compliance_agent, legal_compliance_agent, content_evaluator,
  digital_brand_strategist, ui_pattern_compliance_agent.
- All 45 are now pinned in the capability router (TASK-2026-12-22-016).

## 6. Kiri compose containers

`openultron/deploy/kiri/docker-compose.yml` (project `ultron`):

| Service/volume | Role |
|---|---|
| `ultron-init` | one-shot; chowns the `ultron-data` volume to uid 10001 |
| `ultron` | image `ultron-voice:local`; `OPENJARVIS_HOME=/data`; config mounted `:ro`; notes mounted `:ro`; healthcheck on `:8000/health` |
| `ultron-gate` | `oven/bun:1-alpine`; StarGuard SSO gate; publishes `127.0.0.1:9978`; injects `X-Ultron-Phone` pairing key |
| `ultron-data` | named volume shared by the three |

- Brain: hosted Ollama via `OMNIROUTE_URL=https://ollama.tokenizin.com`,
  model `qwen3:8b` (proven tool-capable).
- Embeddings: `bge-m3` at `http://host.docker.internal:11434`.
- Notes: `${ULTRON_NOTES_DIR:-$HOME/Documents/notes}` → `/notes` (currently the
  Obsidian vault; 1849 chunks indexed).
- Origins: 23-origin `ULTRON_ALLOWED_ORIGINS` allowlist (public HUD + loopback
  :9978 + dev ports 5173–5182), no wildcard.
- `config.toml` (container): engine `ollama`, intelligence `qwen4-max:latest`,
  sqlite storage, local memory backend, tools allowlist, learning on but
  auto-update/training off.

## 7. ZenStack v3 ORM, Zod, Kingsley

- **ZenStack v3:** `starworld/tokidapp-extraction/tokidapp-starworld/zenstack/schema.zmodel`
  — `datasource db { provider = "postgresql" }`, `plugin prisma { provider = "@core/prisma" }`,
  `plugin policy { provider = "@zenstackhq/plugin-policy" }`, enums `Role`
  (USER/ADMIN/SUPER_ADMIN) and `ConnectionType` (WALLET/SOCIAL).
- **ZenStack Studio MCP notes:** `starworld/tasks/todo/TASK-2026-11-28-001..004`
  (BA / architect / tech-lead / S0 pre-sync) and
  `starworld/tasks/discussions/DISCUSSION-001-zenstack-v3-schema-studio-mcp-across-sidecars-all-codenomad-nomadworks-subagents.md`;
  command `openultron/.opencode/command/zenstack.md`.
- **Also in Sunpool:** `~/sunpooltech/zenstack/` holds the SUN&POOL data model
  and migrations (PostgreSQL), same v3-style layout.
- **Zod:** `starworld/package.json` → `"zod": "^4.6.1"` (Zod v4).
- **Kingsley:** ABSENT — no artifact with that name in the home tree (searched
  to depth 3 across repos and documents).

## 8. PostgreSQL and MinIO containers

- **PostgreSQL:** `image: postgres:16` in
  `starworld/docker/openwa-stack/docker-compose.yml`.
- **MinIO:** `starworld/scripts/blob-sync-to-minio.ts`,
  `starworld/launchd/com.tokenizin.minio.plist`, blob migration/sweep scripts
  (`migrate-blob-keys.ts`, `sweep-blobs.ts`, `blob-codemod-use-store.ts`), and
  tasks `TASK-2026-09-13-009-profile-media-minio`,
  `TASK-2026-11-30-008-minio-presigned-url-host-binding`.
- **Sunpool's Kiri stack:** `~/sunpooltech/compose.kiri.yml` runs web, portal,
  PostgreSQL and MinIO together (see `docs/deployment/kiri.md`).
- **Kiri Ultron stack:** no PostgreSQL/MinIO containers — Ultron stores state in
  sqlite under `/data`.

## 9. Ollama and running the models

- **Remote host:** `https://ollama.tokenizin.com` (Mac Studio Ultra).
- **Local `ollama list` (verified now):** `qwen3:8b`, `MedAIBase/Qwen3-VL-Reranker:2b`,
  `MedAIBase/PaddleOCR-VL:0.9b`, `bge-m3:latest`, `inkling-2-mini:latest`,
  `qwen4:latest`, `qwen4-max:latest`, `nomic-embed-text:latest`, `qwen3.8:27b`,
  `llama3.3:70b`, `qwen2.5:14b`.
- **Who runs what:** Kiri brain = `qwen3:8b`; embeddings = `bge-m3`;
  HUD local model default `qwen3:8b` (`VITE_ULTRON_LOCAL_MODEL` override);
  preflight roster merges local ollama tags + CodeNomad's model-sync cache;
  delegation fallback F3 = `ollama/qwen4:latest`.

## 10. Obsidian, Hindsight, Notion

- **Obsidian:** the Kiri mount (`~/Documents/Obsidian Vault` → `/notes`);
  MCPs `Brand3dObsidianMCP` and `ObsidianKnowledgeMCP` (openultron
  `scripts/run-obsidian-mcp.sh`); voice connector
  `openultron-voice/src/ultron/connectors/obsidian.py`; skill `obsidian_mcp_skill`.
- **Hindsight:** `openultron/.nomadworks/policies/hindsight-memory.md`; skills
  `hindsight-docs`, `hindsight-coding-agent`; StarWORLD notes
  `starworld/tasks/todo/task-hindsight-memory.md`, `TASK-FIX-HINDSIGHT-001`.
- **Notion:** voice connector
  `openultron-voice/src/ultron/connectors/notion.py`; `starworld/notion-mcp`;
  `tokenizin_notion` MCP available in this session.

## 11. ComfyUI

- `~/.comfy` project (`assets.lock.json`, `runs.jsonl`) driven by the `comfy` CLI.
- StarWORLD: `scripts/comfyui-setup.sh`, `scripts/comfyui-launchd-wrapper.sh`,
  `scripts/com.tokenizin.comfyui.plist`, logs `starworld/logs/comfyui.log|err`,
  task `TASK-2026-11-23-006-video-studio-comfyui-env-timeout`.
- Skill family available: `comfy`, `comfy-director`, `comfy-build`,
  `comfy-deploy`, `comfy-debug`, `comfy-custom-nodes`, `comfy-relay`.

## 12. UI/UX compliance and SSOT (Redux)

- **Premise correction:** the voice HUD uses **Zustand** (`zustand ^5.1.0` in
  `frontend/package.json`), not Redux.
- Agents: `ui_ux_designer`, `frontend_compliance_agent`,
  `ui_pattern_compliance_agent`, `mui_engineer`.
- Skill: `enforce-frontend-state` (Zustand SSOT, render-time guards, `authFetch`,
  React best practices); pattern notes in
  `openultron/.opencode/instructions/frontend-agents.md`.

## 13. CAD and 3D model formats (GLB)

- GLB assets: `starworld/public/models/promo-studio/{ipad,iphone,iphone-low,macbook,monitor,phone-simple}.glb`.
- Agents: `cinematic-3d-visualizer` (creative_3d), `video-analyst`.
- Notes: `DISCUSSION-001-scr-3d-model-assets-in-merchant-flipbook-brand-logo-product-glb.md`.
- No other CAD formats (STL/STEP/DXF/glTF) found by name.

## 14. AppKit, Reown auth, session and signing verification

- **Patches** (`starworld/patches/`): `@reown%2Fappkit-adapter-wagmi@1.8.20`,
  `appkit-common`, `appkit-controllers`, `appkit-utils`, `appkit-wallet`.
- **Code:** `starworld/src/lib/appkit-siwx-sign-message.ts` (Sign-In-With-X
  message signing), `appkit-wallet-actions.ts`, `auth-init.ts`, `auth-shared.ts`,
  `auth-fetch.ts` (signed requests), `auth-error.ts`, `src/lib/auth/`.
- **Strategy discussions:** `DISCUSSION-001-custom-erc-4337-wallet-strategy-vs-appkit-social-auth-fix.md`,
  `DISCUSSION-001-custom-erc-4337-deployment-strategy.md`,
  `DISCUSSION-001-marketplace-bsc-full-erc-4337-integration-path-c.md`.

## 15. Hardware hardening and scalability for the Russian market

- No standalone hardening/scalability document exists. What does exist:
  `sunpooltech/DEPLOY.md` (single-origin Cloudflare → Kiri deployment),
  `docs/deployment/kiri.md`, and the redesign decision record
  `sunpooltech/docs/redesign/02-decisions.md` (D22 Yandex Cloud sidecar,
  D23 lanes, a sketched D24 for per-organisation auth scoping).
- The Yandex costing review (§16) covers the multi-tenant / per-organisation
  credential model, which is the closest thing to a scalability decision.

## 16. Yandex OAuth, API, Marketplace

Found under `~/sunpooltech` and `~/Kiri` on the second search pass:

- **Yandex Market Partner API client:** `sunpooltech/integrations/yandex-market/`
  - TypeScript client generated from `yandex-market/yandex-market-partner-api`
    (`openapi/openapi.yaml`, commit `f5de5b4`, 2026-12-11) with
    `typescript-fetch`; regenerate with `./generate.sh`, never hand-edit `client/`.
  - `src/market.ts`: per-tenant credentials (API key or OAuth token getter via
    a `CredentialProvider`, no global env vars), retry with backoff on
    420/429/5xx, `discoverIds`, `verifyToken`.
  - `src/i18n.ts`: RU/EN messages; Russian is the default and source of truth
    for product content; `LocalizedText {ru, en?}`.
  - Tests/fixtures: 165 synthetic response fixtures from the official spec
    (BSD-3-Clause, © Yandex Market LLC), `src/mock-server.ts` on `:9101`
    (401 without `Api-Key`/`Bearer`), 23 synthetic products, `bun test src`
    (16 pass after `./generate.sh`).
- **Yandex Cloud sidecar:** `sunpooltech/yandex-sidecar/` (decision **D22**) —
  compose-only proxy on `:9993`, zero npm deps, browser never calls it or
  yandex.cloud directly; credentials from `.env.kiri` only. `oath-yandex.json`
  is an OAuth credentials file (name noted; contents never read).
  Related: `~/Kiri/sunpool-yandex-cloud/` (containerized deployment).
- **Task evidence:** `sunpooltech/evidences/TASK-YANDEX-CLOUD-SIDECAR/`,
  `TASK-YA3-YANDEX-LINKS-ADMIN/`.
- **Costing / strategy review:**
  `sunpooltech/docs/redesign/11-yandex-marketplace-costing-review.md`
  (2026-12-14, review only). Key extraction: there are two different "marketplaces"
  at Yandex — **Yandex Market** (`market.yandex.ru`, consumer e-commerce; its
  Partner API is **seller-side only**, exposing only your own shop cabinet; no
  official buyer-side catalog search) and **Yandex Cloud Marketplace**
  (software catalog for Yandex Cloud, irrelevant to physical materials).
  Feasible path: register a seller cabinet, list the catalog, use the Partner
  API for itemised lookup/costing; do not build competitor price discovery on
  scraping. Multi-org scoping: one folder + service account + scoped API key per
  SUN&POOL organisation.

## 17. GPS location: Photon, Mapbox, OpenStreetMap

- **Photon (self-hosted geocoder) exists in `~/matriza`:**
  - `matriza/docker/photon/Dockerfile`, `matriza/photon-data/`, and
    `matriza/scripts/setup-photon.sh` (TASK-2026-12-16-004).
  - The setup script downloads the weekly **Russia** Photon DB dump
    `photon-db-russia-1.0-latest.tar.bz2` from
    `https://download1.graphhopper.com/public/europe/russia/`, verifies its MD5,
    unpacks it, then flips `.env` switches: `COMPOSE_PROFILES=geocoder` (photon
    joins every compose up incl. `kiri:release`) and
    `PHOTON_BASE_URL=http://photon:2322` (the app geocode proxy targets the
    local container). Status check: `curl http://127.0.0.1:9333/status`.
    `--force` re-downloads the latest dump. Also deployed as `~/Kiri/matriza-photon`.
- **OpenStreetMap:** no repo by that name, but the Photon dataset is the
  Russia OpenStreetMap dump published by GraphHopper, so OSM data is the
  geocoder's source.
- **BoxMap:** no such name found; the local equivalent is **Mapbox**:
  `starworld/src/components/mapbox/MapboxMapPreview.tsx` and the
  `docs/features/mapbox-venues/` feature notes.

## 18. Google API and One Click Authentication

- Ultron's Google surface: Gmail (IMAP/SMTP in `ultron_brain.py`), Google
  Calendar (ICS in `assistant_tools.py`), and Google Drive-style OAuth
  connectors that build redirect URIs from `ULTRON_PUBLIC_URL` (Kiri compose
  comment). StarWORLD keeps its auth stack under `starworld/src/lib/auth/`.
- No document named "One Click Authentication" exists locally; if it is a
  product name you mean, point me at the repo and I'll extract it properly.

---

## What is missing locally (need a repo or a pointer from you)

**Kingsley** is the only requested topic with no artifact anywhere on this
machine. Everything else was located: Sunpool/Yandex/Photon via `~/sunpooltech`,
`~/matriza` and `~/Kiri`; the Russian-market deployment via `sunpooltech/DEPLOY.md`.

## How to go deeper

Each section above is one extraction. Tell me which ones you want expanded, and
for the absent ones, give me the repo path or a clone URL. I can also save this
to Notion (the Notion MCP is available in this session) if you want it there.
