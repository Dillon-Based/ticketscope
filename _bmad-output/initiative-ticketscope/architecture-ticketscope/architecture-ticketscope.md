---
name: ticketscope
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: ports and adapters (hexagonal) around a pure retrieval core, with batch jobs as driving adapters
scope: the whole ticketscope initiative — epics 1–8 (search-baseline, eval-gate, hybrid-retrieval, mcp-server, eks-environment, mcp-oauth, grafana-dashboard, reviewer-package); code search, first slice (provisionally epic 10), is in AD-27 to AD-30
status: final
created: '2026-11-05'
updated: '2026-12-23'
binds: [R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13]
sources:
  - _bmad-output/initiative-ticketscope/initiative-ticketscope.md
  - _bmad-output/initiative-ticketscope/tickets/tickets.toml
  - _bmad-output/initiative-ticketscope/brief-ticketscope/addendum.md
  - _bmad-output/initiative-ticketscope/tickets/epic-search-baseline/epic-search-baseline.md
  - _bmad-output/initiative-ticketscope/tickets/epic-search-baseline/tickets/spike-choose-the-jira-corpus-findings/findings.md
---

# Architecture Spine — ticketscope

## Design Paradigm

**Ports and adapters.**

- A pure `core` holds the retrieval modes, rank fusion, the result model and the derived-field functions.
- `core` reaches the outside only through its ports: `CorpusStore` and `Embedder`, and `CodeStore` for code search (added 2026-12-23, AD-27).
- The adapters (Postgres, embedding model, HTTP API and page, MCP) and the batch jobs (ingest, load, migrate, eval) are thin drivers around `core`.
- Each process has exactly one composition root, which wires the adapters into `core`.

| Layer | Package | May import |
| --- | --- | --- |
| Wire contract | `ticketscope.contract` | pydantic only |
| Core (domain + ports) | `ticketscope.core` | stdlib, pydantic |
| Driven adapters | `ticketscope.adapters.postgres`, `ticketscope.adapters.embedder`; `ticketscope.adapters.code_postgres` (AD-27) | core |
| Driving adapters | `ticketscope.http` (FastAPI + page) | core, contract |
| | `ticketscope.mcp`, `ticketscope.apiclient` | contract, apiclient (never core or adapters) |
| Jobs | `ticketscope.jobs.{ingest,load,migrate,eval}`; `ticketscope.jobs.load_code` (AD-28) | core, contract, driven adapters |
| Cross-cutting | `ticketscope.settings`, `ticketscope.telemetry` | stdlib, OTel, pydantic-settings |

```mermaid
flowchart LR
  subgraph proc_api[api process]
    http[http] --> core
    http --> contract
    core -.port.-> pg[adapters.postgres]
    core -.port.-> emb[adapters.embedder]
  end
  subgraph proc_mcp[mcp process]
    mcp[mcp] --> apiclient[apiclient]
    apiclient --> contract2[contract]
  end
  subgraph proc_jobs[job processes]
    jobs[jobs.ingest / load / migrate / eval] --> core
    jobs --> pg
    jobs --> emb
  end
  apiclient -- "HTTP /v1 + traceparent" --> http
  pg --> db[(Postgres 18<br/>pgvector + pg_textsearch)]
```

## Invariants & Rules

### AD-1 — Dependency direction, enforced [ADOPTED]

- **Binds:** all epics
- **Prevents:** retrieval logic leaking into routes or MCP tools; eval measuring something other than the shipped retrieval path; adapters wired ad hoc in several places.
- **Rule:**
  - **Layering.** The layer table above is binding, and `ci.yml` enforces it with import-linter. `core` imports nothing from adapters, jobs, `http` or `mcp`, and every retrieval mode lives in `core` against the ports. `mcp` reaches retrieval only through `apiclient` over HTTP.
  - **Wiring.** Each process wires its adapters in one composition root: the `ticketscope.http.app` factory, `ticketscope.mcp.main`, or `ticketscope.jobs.<job>.main`.
  - **Eval.** Eval calls `core` through the real Postgres adapter, so its p95 includes the database and excludes HTTP.
  - **Fakes.** Both ports have in-repo fakes: an in-memory `CorpusStore` and a deterministic hash `Embedder`. Unit tests and the page then run with no database, no model and no cloud credentials.

### AD-2 — One language, one codebase [ADOPTED]

- **Binds:** all epics
- **Prevents:** a second toolchain splitting the image, CI and test setup.
- **Rule:** Every component (ingest, load, migrate, eval, api, mcp) is Python 3.14 in one uv-managed repo. All but `ingest` ship in **one app image**, and each process is selected by its entrypoint command, not by a separate image. `ingest` runs only from a checkout (AD-6). Its dataset-reading dependencies live in a separate uv dependency group that the image excludes, and it exports no telemetry.

### AD-3 — Runtime topology: `api` and `mcp` are separate Deployments [ADOPTED]

- **Binds:** epics 1, 3, 4, 5, 6, 7
- **Prevents:** MCP touching the database or re-implementing retrieval, and an R8 trace that never crosses a service boundary.
- **Rule:**
  - `api` serves the page and `/v1`. It is the only long-running process that holds a database connection or loads the embedding model.
  - `mcp` holds neither. It calls `api` only through its in-cluster Service, carrying W3C `traceparent`.
  - Both are stateless and safe at any replica count.

### AD-4 — Retrieval API contract `/v1` [ADOPTED]

- **Binds:** epics 1, 2, 3, 4 (R2, R5)
- **Prevents:** the page, MCP and eval coding to different result shapes, or reading `score` differently.
- **Rule:**
  - **The seam.** The contract below is the single seam. Within `/v1` only additive changes are allowed.
  - **Mode.** `mode` is validated against `core.modes.REGISTRY` (AD-19). If it is omitted, the server default applies (AD-25). An unknown `mode` returns 422.
  - **Errors.** Errors are RFC 9457 `application/problem+json`.
  - **Ordering and score.** `rank` is the only ordering contract. `score` is higher-is-better within one response and is not comparable across modes or queries. `score_kind` names its scale.
  - **`corpus_version`.** It comes from `corpus_meta` (AD-21).
  - **Outcome.** Epic 1 defines how `outcome` is derived. The shape and the enum are fixed here. For the Jira corpus, `source` is `label` for duplicate (the tracker's resolution field), `closing_comment` for answered, and null otherwise. A duplicate's `ref` is `https://bugs.mojang.com/browse/<target_key>` (AD-26).

```text
POST /v1/search   { query: str, mode?: "keyword"|"dense"|"hybrid", k?: int = 10 (1..50) }
→ 200 { mode, score_kind: "bm25"|"cosine"|"rrf", corpus_version,
        results: [ { rank, score,
          issue:   { number, title, url, kind: "short"|"log_heavy", state },
          outcome: { status: "fixed"|"duplicate"|"not_planned"|"stale"|"answered"|"unknown",
                     summary: str|null, source: "label"|"linked_pr"|"closing_comment"|null,
                     ref: url|null } } ] }
GET  /v1/issues/{number}  → { issue (+ body), outcome }
```

  - **Code endpoints** (added 2026-12-23, AD-27). `POST /v1/code/search` and `GET /v1/code/file` are additive. Their shapes are in AD-29. They report code versions, never `corpus_version`.

### AD-5 — MCP mirrors the API; `mcp` is a resource server only [ADOPTED]

- **Binds:** epics 4, 6 (R4)
- **Prevents:** MCP inventing a second result shape, auth logic leaking into `api`, and an authorization server landing on the public host.
- **Rule:**
  - **Protocol.** `mcp` uses the official `mcp` SDK v2 (`MCPServer`) over stateless Streamable HTTP at `/mcp`. It serves protocol 2026-07-28 plus the SDK's handshake-era versions.
  - **Host check.** `transport_security.allowed_hosts` comes from values, so the gateway's host header is accepted.
  - **Tools.**
    - `search_similar_issues(query, mode?, k?)`: structured output is the `/v1/search` body.
    - `get_issue(number)`: structured output is the `GET /v1/issues/{number}` body.
    - `search_code(query, codebase?, k?)` and `get_code(codebase, path, start_line?, end_line?)` (added 2026-12-23, AD-27; `codebase` added 2026-12-24): structured output is the `/v1/code/search` and `/v1/code/file` body. They are listed only when `code.enabled` is on.

    All output schemas are generated from `ticketscope.contract` (AD-20).
  - **Auth.** `mcp` is an OAuth 2.1 **resource server only**. It validates tokens and serves `/.well-known/oauth-protected-resource`.
    - The authorization server is an **external hosted service**, never deployed on the cluster or behind the public host.
    - Auth is on or off per environment value (AD-25).
    - `api` trusts in-cluster callers and has no auth.

### AD-6 — The frozen corpus snapshot is the source of truth [ADOPTED]

- **Binds:** epics 1, 2, 3, 5 (R1, R6, R7, R10)
- **Prevents:** eval scores drifting with the source, a 60 GB dataset restore inside CI or spin-up, per-environment data drift, ingest pre-computing an outcome that belongs to `core` (AD-8), and ingest, load and eval reading different snapshot shapes.
- **Rule:**
  - **Source.** The corpus comes from The Public Jira Dataset v7 (Zenodo 15719919): the Mojang MCL, REALMS and MCD issues the epic's Corpus scope names. `ingest` is the only component that reads it, from a copy of the dump restored on a person's machine. No workflow, cluster or environment reads the dataset.
  - **Publishing.** A person runs one committed publish script locally, which runs `ingest` and then publishes. The script enforces the guards `snapshot.yml` used to:
    - it runs only from a clean checkout of `main`, and the Release targets that commit SHA
    - it takes the next free version, tagged `snapshot-YYYY.MM.N`, with story 3's asset and SHA-256 checksum naming
    - before publishing, it validates every line against the committed JSON Schema and core's model, and runs the timed load within 10 minutes
    - it never overwrites a published asset; a takedown deletes assets and never rewrites them
    - its generated Release notes carry the commit, the counts, the load time and the attribution (Provenance)

    Story 13 deletes `snapshot.yml` and retires its GitHub token.
  - **Schema v2.** `core` owns the snapshot model and the one parser every reader uses: `ingest`'s self-check, `load` and eval. The JSON Schema in `snapshot/` is generated from that model, and CI fails when the two drift. Every line carries `schema_version: 2`, and `load` refuses any other version. For every issue, v2 carries:
    - `number` (the Jira issue id) and `key` (e.g. `MCL-123`), per the Identifiers convention
    - `url`, `title`, `body`, `issue_type`
    - `state` (`closed` exactly when a resolution is set), `resolution` (the raw Jira name, or null), `created_at`, `resolved_at`
    - `comments`, each with `body`, `created_at` and `from_reporter: bool`, which is true when the comment's author is the issue's reporter
    - `duplicate_links`, each with `target_number`, `target_key`, `direction` and `link_type`, whether or not the target is in the snapshot

    It carries no reporter, assignee or author id, masked UUIDs included. Text is masked per the Provenance convention before publishing.
  - **Selection.** Ingest selects the corpus scope with `core`'s duplicate rule (AD-26) and dedupes repeated keys deterministically, so a re-run selects byte-identical issues.
  - **Loading.** Every environment gets its data only from `load` reading the snapshot version pinned in values.
  - **Scope** (added 2026-12-23, AD-27). This decision covers issues. Code has its own pinned source (AD-28).
  - **Restore drill.** The CNPG restore drill (AD-18) is separate from this spin-up path.

### AD-7 — Database write ownership, schema and roles [ADOPTED]

- **Binds:** epics 1, 2, 3, 5
- **Prevents:** two schema owners, migration races, `api` mutating the corpus, and a new table that `api` cannot read while eval, connected as the owner, can.
- **Rule:**
  - **Schema.** The schema evolves through one ordered track of plain SQL migrations in `migrations/`, applied only by the `migrate` Job (AD-22).
  - **Writer.** `load` is the **only writer** of corpus tables, embeddings included. `load` and `migrate` connect as the app owner role.
  - **Code tables** (added 2026-12-23, AD-27). `load-code` is the only writer of the code tables, as the app owner role (AD-28). They use the same migration track, and `api` reads them as `ticketscope_ro` through the default grants.
  - **Read-only role.** `api` and `eval` connect as `ticketscope_ro`, a CNPG `managed.roles` entry. Its Secret, `ticketscope-db-ro`, is generated once by the chart.
  - **Grants.** Migration `0001` sets `ALTER DEFAULT PRIVILEGES … GRANT SELECT ON TABLES TO ticketscope_ro`, so every later table is readable without a per-table grant.

### AD-8 — Derived fields are computed once, in `core`, at load [ADOPTED]

- **Binds:** epics 1, 2, 3 (R1, R6)
- **Prevents:** eval splitting by a different "kind" than the API reports, two outcome derivations, and GitHub rules applied to Jira issues.
- **Rule:**
  - `kind` (`short` | `log_heavy`) and `outcome` are each computed by one entry-point function in `core`, called by `load`, and persisted.
  - The snapshot schema version selects the rule set inside that function: v2 uses the Jira rules (outcome from `resolution`; Jira `{code}` and `{noformat}` blocks count as fences). The GitHub rules remain only for v1-shaped synthetic tests.
  - Ingest writes no derived field into the snapshot: it passes raw fields such as `resolution` and `from_reporter`, never a kind or an outcome. It may call these `core` functions to select its scope and to report counts.
  - The API, page and eval read the persisted values and never recompute them.
  - Changing either function requires a reload and a baseline update (AD-12).

### AD-9 — Keyword retrieval is BM25 via pg_textsearch, in Postgres [ADOPTED]

- **Binds:** epics 1, 3, 5 (R2, R3)
- **Prevents:** passing `ts_rank` off as BM25, and stateful in-app indexes in each replica.
- **Rule:**
  - **Engines.** Keyword mode ranks with **pg_textsearch** BM25 inside Postgres. Dense mode uses **pgvector**.
  - **Image.** Postgres runs from an in-repo image: the CloudNativePG `standard` PostgreSQL 18 image (pgvector included) plus the PGDG `pg_textsearch` package. The `Cluster` preloads pg_textsearch via `shared_preload_libraries`.
  - **One BM25 provider.** `pg_search` and `vchord_bm25` are excluded.
  - **Score sign.** pg_textsearch's negative scores are negated in the adapter, so `score` is higher-is-better (AD-4).
  - **Fusion.** Hybrid fusion runs in `core`.

### AD-10 — Span contract [ADOPTED]

- **Binds:** epics 1, 3, 4, 7 (R8, R9)
- **Prevents:** divergent span names, attributes or service names that break the one-trace demo and the span-derived dashboard.
- **Rule:**
  - **The tree.** The span tree below is binding. It follows the OTel GenAI and MCP semantic conventions (the `semantic-conventions-genai` repo).
  - **Opt-in.** Every process sets `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental,database,http`, with OTel instrumentation ≥ 0.66b2.
  - **Service names.** `service.name` is exactly `ticketscope-api`, `ticketscope-mcp` or `ticketscope-jobs`.
  - **Propagation.**
    - `apiclient` uses `httpx2`, the `mcp` SDK's client, with OTel httpx instrumentation.
    - `mcp` continues the caller's trace context from the MCP request `_meta` when it is present.
  - **Attributes.** Custom attributes live only under `ticketscope.*`. Query text is recorded only when a value opts in.
  - **Data source.** `gen_ai.data_source.id` is `ticketscope-mojang-jira`. A change of corpus source renames it in the same PR.
  - **Code search** (added 2026-12-23, AD-27). The INTERNAL span is `retrieval code`, with `gen_ai.operation.name=retrieval`, `gen_ai.data_source.id=ticketscope-code`, `ticketscope.retrieval.k`, `ticketscope.code.version` (the commit, set only when the search covers one codebase) and `ticketscope.result.count`. It sets no `ticketscope.retrieval.mode`, so per-mode panels stay about issues. A file read has no retrieval span. Query text follows the same opt-in; source text is never recorded.
  - **Errors.** Errors set span status `ERROR`.
  - **Export.** Export is OTLP to the in-cluster collector, and nowhere else.

```mermaid
flowchart TD
  A["ticketscope-mcp · SERVER · tools/call search_similar_issues<br/>mcp.method.name, gen_ai.operation.name=execute_tool, gen_ai.tool.name"] --> B["ticketscope-mcp · CLIENT · POST (httpx2, traceparent)"]
  B --> C["ticketscope-api · SERVER · POST /v1/search"]
  C --> D["ticketscope-api · INTERNAL · retrieval {mode}<br/>gen_ai.operation.name=retrieval, gen_ai.data_source.id=ticketscope-mojang-jira,<br/>ticketscope.retrieval.mode, .k, ticketscope.corpus.version, ticketscope.result.count"]
  D --> E["ticketscope-api · INTERNAL · embeddings {model} (dense/hybrid)<br/>gen_ai.operation.name=embeddings, gen_ai.request.model"]
  D --> F["ticketscope-api · CLIENT · db query (psycopg)<br/>db.system.name=postgresql"]
```

### AD-11 — Telemetry pipeline: traces only, metrics derived from spans [ADOPTED]

- **Binds:** epics 1, 4, 7, 8 (R8, R9, R12)
- **Prevents:** the R12 trace screenshot depending on the first-cut epic, and hand-written metrics drifting from the spans.
- **Rule:**
  - **Epic 1.** The `platform` release ships the OTel Collector, Tempo and Grafana (Explore view over Tempo).
  - **Apps.** Apps emit traces and JSON logs only.
  - **Epic 7.** Epic 7 adds the collector's `spanmetrics` connector, Prometheus and the one dashboard. The connector's dimensions are `service.name`, `span.name`, `span.kind`, `status.code`, `ticketscope.retrieval.mode` and `gen_ai.tool.name`.
  - **Dashboard.** Every panel derives from AD-10 spans and excludes `ticketscope-jobs`.

### AD-12 — Eval gate and data lineage [ADOPTED]

- **Binds:** epics 2, 3, 8 (R6, R7, R12)
- **Prevents:** flaky latency blocks, invisible baseline drift, and comparing scores across corpora or models.
- **Rule:**
  - **Pairs.** Epic 2 derives labelled duplicate pairs deterministically from the snapshot's duplicate links, keyed by `number`, and commits them as `eval/pairs/<snapshot>.jsonl`.
  - **Kind floor.** A change to the kind threshold reports the in-snapshot pairs by kind. If log-heavy pairs fall below about 200, the floor in epic 2, the change needs the author's decision before it merges.
  - **Gate.** `eval.yml` is a required PR check. It gates Recall@k and MRR for each mode and ticket kind against the committed `eval/baseline.json`, within a small epsilon. Latency p95 is reported and never gated.
  - **Baseline lineage.** `baseline.json` records the snapshot version, the embedding model id and the preprocessing version. A PR that changes any of them, or that intentionally moves scores, updates `baseline.json` in the same diff.
  - **Code search** (added 2026-12-23, AD-27). It is outside this gate and has its own check (AD-30).
  - **README table.** It is generated from the CI results artifact and never edited by hand.

### AD-13 — Two Helm releases, identical on kind and EKS [ADOPTED]

- **Binds:** epics 1, 4, 5, 7 (R11)
- **Prevents:** operator and CRD ordering breakage, and kind/EKS chart drift.
- **Rule:** Two releases are installed the same way in every environment.
  - **`platform`**:
    - the one `Gateway`. On EKS the workflow installs the standard-channel Gateway API CRDs and the controller's own CRDs before this release, because the controller's chart ships neither (amended 2026-11-12, EKS research)
    - the GatewayClass implementation: Envoy Gateway with cloud-provider-kind on kind; the AWS Load Balancer Controller on EKS
    - external-dns, on EKS only
    - the CNPG operator and the Barman Cloud Plugin
    - SeaweedFS as the S3-compatible backup target, on kind only
    - the OTel Collector, Tempo and Grafana
    - Prometheus, added by epic 7
  - **`ticketscope`**: `api`, `mcp`, the CNPG `Cluster`, the `migrate`, `load` and `eval` Jobs, and the `HTTPRoute`s.

  The `ticketscope` chart uses no AWS-only feature, so the kind-only fallback survives an EKS cut.

### AD-14 — Exposure through the Gateway API: one public host, fixed route table [ADOPTED]

- **Binds:** epics 1, 4, 5, 6, 7 (R4, R5, R10)
- **Prevents:** a dependency on the retired ingress-nginx, two Gateways or two ALBs, OAuth metadata routed to the wrong service, and `mcp`→`api` traffic over the public edge.
- **Rule:**
  - **No `Ingress`.** The `ticketscope` chart ships only `HTTPRoute`s, attached to the `platform` Gateway, with this fixed route table:

    | Path | Service |
    | --- | --- |
    | `/`, `/v1` | `api` |
    | `/mcp`, `/.well-known/oauth-protected-resource` | `mcp` |

  - **Hostname.** The hostname is set on the listener and the routes. On EKS, a `LoadBalancerConfiguration` names the bootstrap ACM certificate by explicit ARN, because listener `certificateRefs` are unsupported and hostname discovery runs only when no certificate is given. external-dns writes the record into the bootstrap zone, reading the Gateway's address, or an `external-dns.kubernetes.io/target` annotation if the address is not usable (amended 2026-11-12, EKS research; end-to-end behaviour is proven by epic 5's tracer).
  - **Not public.** Grafana, Tempo and SeaweedFS are never public; reach them by port-forward.

### AD-15 — Terraform: persistent `bootstrap`, ephemeral `env` [ADOPTED]

- **Binds:** epics 5, 6, 8 (R10, R11)
- **Prevents:** hostname and certificate churn breaking OAuth redirects and the Claude Desktop connector, and images vanishing on destroy.
- **Rule:**
  - **`bootstrap`** is persistent and applied once by the author locally. It holds:
    - the Route53 zone and the fixed hostname, plus the ACM certificate
    - the GitHub OIDC provider and the deploy role
    - the S3 bucket for Terraform state and CNPG backups, with a lifecycle rule
    - the ECR repositories, keeping the last 10 images
    - an AWS Budgets alarm at $8/month
  - **`env`** is ephemeral (AD-23 and AD-24).
  - **What "destroy" means.** "Destroy leaves nothing billing" means that once `env` is destroyed, only `bootstrap` remains, at cents a month. R10 has to say so (ticket update).

### AD-16 — Images: multi-arch, SHA-tagged; Kubernetes 1.36 everywhere [ADOPTED]

- **Binds:** epics 1, 5
- **Prevents:** Graviton nodes unable to run amd64-only images, CNPG on an untested Kubernetes minor, and kind/EKS skew.
- **Rule:**
  - **Images.** The app image (AD-2) and the Postgres image (AD-9) are each built for `linux/amd64` and `linux/arm64` and tagged with the git SHA.
  - **Registries.** kind gets images through `kind load docker-image`. EKS pulls them from bootstrap ECR.
  - **Versions.** EKS and the kind node image are both pinned to Kubernetes 1.36, on standard support only.
  - **Excluded.** No EKS Auto Mode, no Fargate.

### AD-17 — CI/CD workflow layout [ADOPTED]

- **Binds:** epics 1, 2, 4, 5 (R7, R11)
- **Prevents:** each epic inventing its own kind setup or deploy path.
- **Rule:** One workflow per concern. `scripts/kind-up.sh` is the only kind bring-up, used both locally and by `_kind-deploy.yml`. No workflow runs `ingest` or publishes a snapshot: that is the person-run step in AD-6, and the old `snapshot.yml` leaves this table.

| Workflow | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | PR | lint, types, import-linter, unit tests |
| `_kind-deploy.yml` | `workflow_call` | build images → `scripts/kind-up.sh` → install `platform` + `ticketscope` |
| `eval.yml` | PR (required; skipped when nothing that can move a score changed) + weekly on `main` | `_kind-deploy` → eval Job → gate + results artifact |
| `mcp-e2e.yml` | PR | `_kind-deploy` → MCP client test against `/mcp` |
| `env-up.yml` | dispatch | via OIDC: push images → terraform `env` apply → helm `platform` + `ticketscope` → record wall-clock duration |
| `env-down.yml` | dispatch + schedule | the ordered teardown in AD-24 |

### AD-18 — Backups and drills through the Barman Cloud Plugin [ADOPTED]

- **Binds:** epics 1, 5, 8 (R3)
- **Prevents:** building on the in-tree `barmanObjectStore` (removed in CNPG 1.32), static backup keys, and losing the R3 drills if EKS is cut.
- **Rule:**
  - **Cluster.** The `Cluster` runs `instances: 2` in every environment.
  - **Backups.** It backs up through the Barman Cloud Plugin to an S3-compatible endpoint taken from values:
    - on EKS, the bootstrap bucket, through an IRSA role created in the `env` stack;
    - on kind, SeaweedFS.
  - **Archive naming.** Each environment incarnation archives under its own `serverName`, set as a plugin parameter on the `Cluster`, and a restore reads the previous incarnation's. A cluster recreated with the same name against the same bucket path fails the WAL archive check ("Expected empty archive"). `skipEmptyWalArchiveCheck` is never used (amended 2026-11-12, EKS research).
  - **Drills.** The restore drill and the failure drill are recorded on EKS, or on kind if epic 5 is cut.

### AD-19 — Retriever port and mode registry [ADOPTED]

- **Binds:** epics 1, 2, 3 (R2, R6)
- **Prevents:** eval hard-coding modes, mismatched mode signatures, and the query issue scoring itself as a hit.
- **Rule:**
  - **Interface.** Every mode implements `Retriever.search(query: str, k: int, exclude: frozenset[int] = frozenset()) -> list[Scored]` and registers itself in `core.modes.REGISTRY`.
  - **Issues only** (added 2026-12-23, AD-27). The registry holds ways to rank issues. Code search is not a mode (AD-27).
  - **Consumers.** `/v1` validates `mode` against the registry. Eval iterates the registry, skips any mode whose `available(store)` is false, and passes the query issue in `exclude`.
  - **Hybrid.** Hybrid fetches at least `k + |exclude|` candidates from each side.

### AD-20 — One wire contract module [ADOPTED]

- **Binds:** epics 1, 3, 4 (R2, R4)
- **Prevents:** duplicated response models in `apiclient` that reject or drop fields added within `/v1`.
- **Rule:** The `/v1` request and response models are defined once, in `ticketscope.contract` (code search in its own module, `contract.code`; AD-27). `http`, `apiclient` and `eval` import them, and the MCP output schemas are generated from them. The models allow unknown fields and pass them through.

### AD-21 — `corpus_meta` and embedding storage [ADOPTED]

- **Binds:** epics 1, 3, 5 (R2, R10)
- **Prevents:** `corpus_version` meaning different things in different places, `api` querying with a different model than `load` used, a fixed-dimension column breaking on a model change, and a 30-minute spin-up spent on embedding.
- **Rule:**
  - **`corpus_meta`.** `load` writes one `corpus_meta` row: `snapshot_version`, `embedding_model_id`, `preprocessing_version`, `loaded_at`. A migration that adds or changes a column `load` fills also bumps the preprocessing version, so the next load is not a no-op. `api` reads `corpus_version` from that row, and fails readiness if its configured model id differs from `embedding_model_id`.
  - **`issue_embedding`.** Embeddings live in an `issue_embedding` table keyed by `(issue_number, model_id)`. Epic 3 owns the table, through AD-7's migration track.
  - **Precomputed embeddings.** They are Release assets keyed by `(snapshot, model, preprocessing)`, and `env-up` never computes embeddings. `load` may compute them only on kind, and only when the asset is absent.

### AD-22 — Install and data-load order [ADOPTED]

- **Binds:** epics 1, 2, 5 (R10, R11)
- **Prevents:** `migrate` running before the database exists, and Job-immutability failures on upgrade.
- **Rule:** The order below is binding.

  1. `platform` is installed.
  2. The `ticketscope` release creates the `Cluster`.
  3. `migrate` runs as a post-install/pre-upgrade hook that waits for the `Cluster` to be ready.
  4. `load` runs as a post-install/post-upgrade hook. It is idempotent against `corpus_meta`: if the snapshot, model and preprocessing are unchanged, it does nothing.
  5. `api` and `mcp` become Ready.

  `load-code` (added 2026-12-23, AD-27) is a post-install/post-upgrade hook weighted after `load`, rendered only when `code.enabled` is set. It is idempotent against `code_meta`. A failed `load-code` fails the install, as a failed `load` does.

  The `eval` Job is rendered only when `eval.enabled` is set, which is in CI.

### AD-23 — Terraform owns AWS resources; Helm owns everything in-cluster [ADOPTED]

- **Binds:** epics 5, 6, 7
- **Prevents:** controllers installed twice, once by Terraform and once by the workflow, and in-cluster resources that Terraform state cannot see.
- **Rule:**
  - **Terraform `env`.** It owns only AWS resources:
    - a VPC with public subnets and no NAT
    - EKS and its node group
    - the EKS managed add-ons (vpc-cni, ebs-csi)
    - the IRSA roles for the LB controller, external-dns and CNPG backup
  - **Helm.** Every Helm release is installed by the workflow with `helm`, never by Terraform `helm_release`.
  - **Excluded.** No customer-managed KMS key. EKS control-plane logging is off.

### AD-24 — Teardown order and cost guardrails [ADOPTED]

- **Binds:** epics 5, 8 (R10, ticket cost constraint)
- **Prevents:** controller-created ALBs, ENIs and EBS volumes outliving `terraform destroy`, and a forgotten environment exceeding $10/month.
- **Rule:**
  - **Teardown order.** `env-down.yml` runs:
    1. `helm uninstall ticketscope`
    2. delete the PVCs
    3. delete every object the load balancer controller holds a finalizer on, and wait until each object itself is gone, while the controller still runs: the `Gateway` first, then the TargetGroupConfigurations, the LoadBalancerConfiguration and the GatewayClass. The object, not its AWS side, is what to wait on: the ALB leaves AWS's listings seconds before the controller releases the Gateway, and the controller's config objects outlive the Gateway. A wait that times out reports the finalizers and fails, never forcing (amended 2026-11-12, EKS research; amended 2026-11-19, story 5.4 live runs; `tests/unit/test_eks_teardown.py` fails if the platform chart gains a finalizer-carrying kind this step does not delete)
    4. `helm uninstall platform`
    5. wait until the tagged ENIs and EBS volumes are gone
    6. `terraform destroy` the `env` stack
    7. check that the hostname has no A or AAAA record left in the bootstrap zone (external-dns writes no ownership records yet, so it never deletes them), and run a tag-scoped leftover check that confirms each hit with its own service's describe call, since the tagging API lists deleted resources for minutes. Either failing fails the job; neither deletes anything (amended 2026-11-19)
  - **Expiry.** `env-up` stamps an expiry, 4 hours by default and at most 5, and its `expire` job waits until then and dispatches `env-down.yml` for expired environments only. The hourly schedule of `env-down.yml` is a backstop: GitHub ran about 2 of 19 slots in the story 5.4 runs (amended 2026-11-19).
  - **Budget.** About 25 env-hours a month.

### AD-25 — Chart values ownership [ADOPTED]

- **Binds:** epics 3, 4, 5, 6, 7
- **Prevents:** an environment file silently overriding product defaults, and `mcp` growing its own default mode.
- **Rule:**
  - **`values.yaml`.** It holds every default, including the retrieval default mode and the `api` resources (epic 3 owns those keys), and the snapshot version pin with its checksum. No environment file overrides the pin.
  - **Environment files.** `values-kind.yaml` and `values-eks.yaml` hold only environment facts: hostname, gateway class, storage class, backup endpoint, auth on/off and issuer, replica counts, the IRSA role annotation and the instance placement rule (the last two added 2026-11-12, epic 5 test design C-4).
  - **Code search** (added 2026-12-23, AD-27). `values.yaml` holds the codebase pin and `code.enabled: false`; `values-kind.yaml` turns it on. No environment file overrides the pin.
  - **`mcp`.** It has no mode default of its own.

### AD-26 — One duplicate rule, in `core`

- **Binds:** epics 1, 2 (stories 13, 14, 5; R1, R6)
- **Prevents:** ingest's scope, the Release-note counts, `outcome.ref` and epic 2's pairs each choosing a different duplicate target, and so a different ground truth.
- **Rule:**
  - **One function.** `core.duplicate_target(issue)` picks the one target of an issue resolved as a duplicate from its `duplicate_links`, per spike 12's rule: the "duplicates" direction first, then any Duplicate-mapped link. Ingest scope selection, its counts, `derive_outcome` and epic 2's pair extraction all call it, and none re-implements it.
  - **Pairs.** There is one pair per duplicate issue, and only when its target is in the snapshot. Each pair is counted under the duplicate issue's kind.
  - **Changes.** Changing the rule bumps the derivation version (AD-8) and updates the pairs file and `baseline.json` in the same PR (AD-12).

### AD-27 — Code is its own context, in `core/code` [ADOPTED]

- **Binds:** code search, first slice (provisionally story 10.1)
- **Prevents:** a hit that is "an issue or a file", eval scoring code search against duplicate issues, and a missing code index taking ticket search down.
- **Rule:**
  - **The context.** Code answers "which files of this codebase is this text about, and what do they say?" (`docs/decisions/adr-context-map.md`). Its model is in `ticketscope.core.code`: the source file, excerpt, code hit and code version, the term splitter, the excerpt rule, and the port `CodeStore`. That package imports nothing from the rest of `core`, and nothing else in `core` imports it.
  - **Not a mode.** Code search is not in `core.modes.REGISTRY` and does not implement `Retriever`, whose hits and `exclude` are issues (AD-19). Eval never sees it.
  - **Port.** `CodeStore` offers keyword search over files, reading one file by codebase and path, and the loaded code versions. Its in-memory fake lives in `core.code` too, not in `core.fakes`, which imports the issue model. The Postgres adapter is a new module, `adapters.code_postgres`, wired only in `http.app` and `jobs.load_code.main`.
  - **Linter.** `.importlinter` lets `http.app` import `adapters.code_postgres`, and gains two contracts: `core.code` imports no other `core` module, and no other `core` module imports `core.code`.
  - **Independence.** `/readyz` ignores the code index. With no index loaded, only the code endpoints fail, with 503.
  - **On or off.** `code.enabled` turns the feature on (AD-25): on for kind, off for EKS. Off means no `load-code` Job, and `mcp` does not list the code tools; the chart passes the switch to `mcp` as `TICKETSCOPE_CODE_ENABLED`, default false. The migration and the endpoints are always there, and `api` does not read the switch.
  - **Eval deploys.** `kind-up.sh` sets `code.enabled=false` when `EVAL_ENABLED=1`, so a failed code download cannot fail the eval gate. `scripts/eval_chart_changed.py` renders with the same override so a code-only pin change cannot trigger eval through the chart diff.

### AD-28 — A codebase is pinned to a commit and loaded by `load-code` [ADOPTED]

- **Binds:** code search, first slice
- **Prevents:** search results that drift with every push, line numbers that match no known version, code re-indexing tied to the frozen issue snapshot, and code the project may not distribute reaching an image or CI.
- **Rule:**
  - **Source.** The slice indexes nonempty Python files under `src`, `tests`, `scripts` and `images` of ticketscope's own public repository. Exclude empty files from both the digest and the index. `src` alone is too few files for a top-10 check to mean much. See AD-30 for the separate ranking experiment.
  - **Pin.** Values name the repository, the full SHA of a commit on `main` and a SHA-256 of the content. The digest is computed over the sorted paths and bytes of the selected files, not over the downloaded archive, because GitHub does not promise byte-stable source archives. `load-code` refuses a mismatch and keeps the previous index.
  - **Writer.** `load-code` (`jobs.load_code`) is the only writer of the code tables, connects as the app owner, and never touches a corpus table. `load` never touches a code table. It replaces its codebase's files, excerpts and `code_meta` row in one transaction, leaves every other codebase's rows alone, and does nothing when the commit, digest and `code_index_version` are unchanged.
  - **Index version.** `code_index_version` names the splitting and excerpt rules. Changing either bumps it, which forces a reload. It is separate from `preprocessing_version`, so a code change never forces an issue reload or a new baseline.
  - **Codebase name** (added 2026-12-24). Every codebase has a short name, set in values (`ticketscope` for this one). It is part of every code table's key, every hit and every file read, because two repositories can hold the same path. The slice loads one codebase; epic 12 loads many.
  - **Selection is configuration** (added 2026-12-24). The folders and file types to index are values passed to `load-code`, not constants in the code. `scripts/code_pin.py` prints the commit and digest for a repository and commit, with the same selection code as `load-code`.
  - **What may be indexed.** Only code the project may distribute. Minecraft's code, and any index built from it, is never committed, published, or put in CI or an image.

```text
code_meta     codebase (primary key), repository, commit_sha, content_sha256, code_index_version, loaded_at
code_file     (codebase, path) (primary key), text, line_count, search_terms   ← BM25 index
code_excerpt  (codebase, path, ordinal) (primary key), start_line, end_line, symbol, search_terms
```

### AD-29 — Code search ranks files and returns an excerpt [ADOPTED]

- **Binds:** code search, first slice
- **Prevents:** the query and the index splitting words differently, wrong line ranges, and tickets' own vocabulary being dropped as noise.
- **Rule:**
  - **Ranking.** Whole files are ranked with pg_textsearch BM25 over `code_file.search_terms` (AD-9). The spike (PR #69) found whole files rank slightly better than methods (0.53 against 0.49 in the top 10).
  - **Terms.** One `core.code` function turns text into terms, for files at load and for the query at search. It splits camelCase and snake_case. It has no hand-written noise list: the spike's drops "issue" and "result", which are domain words here. Stemming and stop words are left to the index's `english` configuration. Path terms are part of `search_terms`, once and unweighted: the spike's file-name weight changed no top-10 count in the trial below.
  - **Excerpts.** At load, Python's `ast` gives one excerpt per function, method and class. For a decorated definition, start the excerpt on the line of its first decorator. Every indexed file also has one excerpt for the whole file, with no symbol, used only when no other excerpt holds a query term or the file does not parse. The spike's brace counting is not reused: on Python it made most files a single chunk labelled line 1.
  - **Which excerpt.** Among a file's excerpts that hold a query term, those of 60 lines or fewer come first, then the one covering the most distinct query terms, then the shortest, then the lowest start line. Ties must not go to the lowest start line first: that picks the enclosing class or function, and the 60-line cut then hides the match. The adapter counts the covered terms in Postgres, under the same `english` configuration as the ranking, so stop words never count; `core.code` applies the order above. Line numbers are 1-based and inclusive, and always match the file at `commit_sha`.
  - **Limits.** An excerpt returns at most 60 lines and a file read at most 400. A cut result says so. For a file read, default an omitted start to line 1. Resolve an omitted end or an end past the last line to the last line. Return 422 if start is below 1, past the last line or after the resolved end. With an index loaded, a request for an empty file excluded from that index returns 404.
  - **Tool descriptions.** `search_code` tells the model that the right file is often in the top 10 but not always first, and to read several results and search again in other words. The spike's live model worked with that text: its first pick was right for 57% of 37 tickets, against 27% for the top search result.

```text
POST /v1/code/search  { query: str, codebase?: str, k?: int = 10 (1..50) }
→ 200 { score_kind: "bm25", code_versions: [ { codebase, repository, commit } ],
        results: [ { rank, score, codebase, path,
                     excerpt: { start_line, end_line, symbol: str|null, text, truncated } } ] }
GET  /v1/code/file?codebase=&path=&start_line=&end_line=
→ 200 { code_version: { codebase, repository, commit }, path, start_line, end_line, total_lines, text, truncated }
  404 unknown codebase or path · 422 bad range or k · 503 no code index loaded
```

  - **Codebase in the contract** (added 2026-12-24). A search that names a codebase covers only that one; otherwise it covers all. `code_versions` lists the ones it covered. A file read must name its codebase from the first release, so adding codebases never changes the tool's inputs.

### AD-30 — The code top-10 check runs in the kind integrated check [ADOPTED]

- **Binds:** code search, first slice
- **Prevents:** a code score entering `eval/baseline.json`, and a check that passes by luck or finds its own questions.
- **Rule:**
  - **Where.** A `-m kind` test in `tests/integrated`, in the existing `integrated-check` job, asks through `/v1/code/search`. `mcp-e2e.yml` checks the two tools. No new workflow, and nothing under `eval/` changes.
  - **Queries.** Commit at least 20 plain-words questions, each paired with exactly one expected path, before the first ranking run. Drop a question during authoring if two files answer it equally well. Keep each question unchanged after its rank is seen.
  - **No leak.** The pinned commit predates the commit that introduced the question file. Fetch enough history to verify their order.
  - **File-read oracle.** Before comparing a kind file read with `git show <commit>:<path>`, fetch the pin with `git fetch --depth=1 origin <commit>` if it is absent.
  - **Pass rule.** At least 80% of the questions must have their expected path in the top 10. If the check falls below 80%, first try omitting `tests/` in a separate experiment using the same question and answer pairs. Record the real count, control count and corpus size for both runs in the PR. The CI index keeps the AD-28 selection until an approved update to AD-28 and story 10.1 adopts a different corpus.
  - **Control.** The report shows the same count with each query scored against another query's file. The real count is always read beside it. It is reported, not gated.
  - **Tool lists.** Three tests assert exactly two tools: `tests/mcp/test_search_tool.py`, `tests/mcp/test_claude_desktop_replay.py` and `tests/unit/test_mcp_server.py`. The first two run on kind and expect four; the unit test covers the switch on and off.
  - **Criterion tags.** Story 10.1 pytest evidence uses the story’s `E10-REQ-*` IDs as the last segment of each criterion tag, for example `ticketscope--e10-s1--E10-REQ-01a`.
  - **Eval still runs.** The slice changes `core`, `adapters` and `migrations`, so its PR triggers the full eval. `eval/baseline.json` must not change.

### Code search: what was decided, and by whom

| Choice | Status |
| --- | --- |
| Code search is a first-class feature, through the API, MCP and CI | Decided by the author |
| First slice: keyword only, one small codebase, on kind, top-10 check in CI, target 2026-12-31 | Decided by the author |
| No server-side LLM, and no connection to a log store | Decided by the author |
| The demo codebase is ticketscope's own source, with tests and scripts | Decided by the author, 2026-12-23 |
| Code search is its own bounded context, the fifth, named Code | Decided by the author, 2026-12-23 |
| Code is part of the Core Domain, beside finding duplicates | Decided by the author, 2026-12-23 |
| `load-code` is a second writer job, not part of `load` | Decided by the author, 2026-12-23 |
| Off on EKS | Settled in review, 2026-12-23: the live run should not wait on it. Turning it on later is one value |
| The slice lands before the epic 9 refactor | Settled in review, 2026-12-23: PR #111 holds tickets only, and the slice adds modules that epic does not rename |
| Off in eval deploys; 80% floor; shortest-excerpt rule | Settled in review, 2026-12-23 |
| The codebase name is in the keys, the hits and `get_code` before a second codebase exists | Decided by the author, 2026-12-24: dozens of repositories will follow (epic 12), and a later change to the tool's inputs would break its users |
| Table, endpoint, tool and span names, and the limits | Settled in review, 2026-12-23; tool names and limits are the spike's |

### Code search: what the spike's prototype gives the slice

The prototype is `scripts/code_corpus_spike/` in PR #69: SQLite and stdio, not product code. The slice reuses its design, and does not import it or depend on that PR merging.

| Prototype part | In the slice |
| --- | --- |
| `search_code` and `get_code`: names, descriptions, 60 and 400 line limits | Kept |
| Rank whole files, show the best method; cover the most query terms | Kept |
| SQLite index, noise list, file-name weight, brace-counted chunks | Replaced (AD-29) |
| `find_text`: exact text to file and line | Deferred; the first piece of log queries |
| `code_from_log` and the `investigate_ticket` prompt | Deferred to log queries |
| `llm_agent_check.py`: a live model with only the two tools | Not in CI; a pattern for a later hand-run check |

**Ranking trial, 2026-12-23.** Throwaway, on pg_textsearch 1.5.1, over the 209 non-empty Python files of `src`, `tests`, `scripts` and `images` at `a359f09`. 27 plain-words queries, each with one right file.

| Ranker | First | Top 5 | Top 10 |
| --- | ---: | ---: | ---: |
| Postgres, as in AD-29 | 8 | 22 | 25 |
| The prototype's SQLite ranker | 13 | 21 | 24 |

Scored against another query's file, Postgres had 1 of 27 in the top 10. The prototype puts the right file first more often, which matters less to a model that reads ten results. Adding PR #69's own scripts to the codebase changed neither top-10 count. The queries were written by sessions that knew the code, so expect less from a stranger's; the 80% floor leaves room for that.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Naming | Python packages `ticketscope.*`; K8s resources `ticketscope-<component>`; custom span attributes `ticketscope.*`; MCP tools `snake_case` verbs |
| Identifiers | An issue is keyed by `number`, its integer Jira issue id, unique within the one Mojang instance the corpus is drawn from. Every machine join uses `number`: the DB key, `/v1`, eval pairs and the kinds sidecar. The id is the one recorded in the 2022 dataset, not the id on today's Jira Cloud tracker; only the key carried over. The readable `key` (`MCL-123`) is for display and attribution only; it lives in the snapshot and in `url` (`https://bugs.mojang.com/browse/<key>`), and joins `/v1` only additively. The corpus is identified by snapshot version `YYYY.MM.N`. A source file is identified by its codebase name and its repository-relative path, within one code version, and a code version by its full commit SHA (AD-28) |
| Dates & formats | RFC 3339 UTC; JSON field names `snake_case` |
| Errors | RFC 9457 problem+json from `api`; MCP tool errors set `is_error` with the problem `detail`; spans set status `ERROR` |
| Config | Only `TICKETSCOPE_*` env vars, read by one pydantic-settings module per process; chart values map to env vars; no config files in images |
| Logging | JSON lines to stdout with `trace_id`/`span_id` |
| Secrets | K8s Secrets generated by CNPG or the chart; never committed or placed in values; no stored cloud keys (GitHub OIDC, IRSA) |
| Provenance | Mojang bug-tracker issue text from The Public Jira Dataset v7 (CC BY 4.0) only, under spike 12's terms. The attribution line goes in the Release notes and the README: it cites the dataset and the MSR 2022 paper, links the CC BY 4.0 licence, and says the text was modified (masked and fields dropped). Every record links to its source issue. No person identifiers anywhere, masked UUIDs included. `[~user]` mentions, emails and secrets are masked in every committed or published artifact: snapshots, recorded test slices, golden queries, eval pairs and embedding assets. Raw dump documents are never committed. A takedown puts the key on the exclusion list, and in one PR it deletes the earlier snapshot and embedding assets that hold the issue and bumps the values pin, the pairs file and `baseline.json`. Nothing from youscope (names, identifier keys, DB, logs, `.env`), and no real team or employer names |
| Wording | "a personal project, deployed and operated on Kubernetes", never "production"; no "vector database" in outward README text without a claims-ledger row |

## Stack

| Name | Version |
| --- | --- |
| Python / uv | 3.14 / 0.13 |
| FastAPI / Pydantic | 0.162 / 2.14 |
| `mcp` (official Python SDK) / httpx2 | 2.3 / 2.16 |
| psycopg / pgvector-python | 3.3 / 0.5 |
| fastembed / onnxruntime | 0.9 / 1.31 |
| opentelemetry-sdk / instrumentation / otelcol-contrib | 1.45 / ≥0.66b2 / 0.164 |
| import-linter | 2.15 |
| PostgreSQL / pgvector / pg_textsearch | 18 / 0.8.7 / 1.5.1 |
| CloudNativePG / Barman Cloud Plugin | 1.30 / 0.16 |
| Kubernetes (EKS + kind node) / kind / cloud-provider-kind | 1.36 / 0.33 / 0.12 |
| Helm / Terraform / terraform-aws-modules/eks | 4.3 / 1.17 / 21 |
| AWS Load Balancer Controller / Envoy Gateway / external-dns | 3.6 / 1.9 / 0.24 |
| Tempo / Grafana | 3.1 / 13.3 |
| SeaweedFS (kind backup target) | 4.52 |

## Structural Seed

```mermaid
flowchart LR
  user([Browser]) -->|"/ and /v1"| gw
  cd([Claude Desktop]) -->|"/mcp · OAuth"| gw
  oauth([External OAuth AS]) -.tokens.-> cd
  gw["Gateway (platform)<br/>ALB on EKS · Envoy on kind"] --> api & mcp
  subgraph rel_app[release: ticketscope]
    api[api Deployment]
    mcp[mcp Deployment] -->|"Service, traceparent"| api
    jobs[["migrate → load hooks · eval (CI)"]]
    pg[("CNPG Cluster ×2<br/>PG18 + pgvector + pg_textsearch")]
    api -->|ticketscope_ro| pg
    jobs --> pg
  end
  subgraph rel_plat[release: platform]
    otel[OTel Collector] --> tempo[Tempo]
    graf[Grafana] --> tempo
    prom["Prometheus · epic 7"]
  end
  api & mcp -.OTLP.-> otel
  dump[("Public Jira Dataset v7<br/>restored locally")] -->|"person-run ingest"| rel
  rel[("GitHub Release<br/>snapshot + embeddings")] --> jobs
  pg -."Barman plugin".-> s3[("S3 (EKS) / SeaweedFS (kind)")]
```

```mermaid
flowchart TB
  subgraph boot["bootstrap · persistent · applied once locally"]
    r53["Route53 zone + hostname"]
    acm[ACM cert]
    oidc["GitHub OIDC + deploy role"]
    s3["S3: tf state + CNPG backups"]
    ecr["ECR: app + postgres images"]
    bud["Budgets alarm $8"]
  end
  subgraph env["env · ephemeral · terraform"]
    vpc["VPC, public subnets, no NAT"] --> eks["EKS 1.36 + node group<br/>vpc-cni · ebs-csi"]
    irsa["IRSA roles: LB ctrl · external-dns · backup"]
  end
  subgraph helm["in-cluster · helm from workflow"]
    plat["platform"] --> app["ticketscope"]
  end
  gha[GitHub Actions] -->|OIDC| oidc
  eks --> helm
  env -.reads.-> boot
  kind["kind 1.36 (CI + local, scripts/kind-up.sh)"] -.same releases.-> helm
```

```mermaid
erDiagram
  CORPUS_META ||--|| SNAPSHOT : "loaded from"
  ISSUE ||--o{ COMMENT : has
  ISSUE }o--o| ISSUE : "duplicate of (snapshot only, AD-26)"
  ISSUE ||--|| OUTCOME : "ended as"
  ISSUE ||--o{ ISSUE_EMBEDDING : "per model (epic 3)"
  CODE_META ||--o{ CODE_FILE : "AD-28"
  CODE_FILE ||--o{ CODE_EXCERPT : has
```

```text
ticketscope/
  src/ticketscope/
    contract/        # /v1 wire models (AD-20)
    core/            # modes + REGISTRY, fusion, kind/outcome functions, ports, fakes
    adapters/        # postgres, embedder
    http/            # FastAPI app factory + the one page
    mcp/             # MCPServer tools
    apiclient/       # httpx2 /v1 client used by mcp
    jobs/            # ingest, load, migrate, eval
    settings.py  telemetry.py
  migrations/        # ordered plain SQL (AD-7)
  eval/              # baseline.json, pairs/<snapshot>.jsonl, report → README table
  images/            # app.Dockerfile, postgres.Dockerfile
  deploy/charts/     # platform/, ticketscope/ (+ values-kind.yaml, values-eks.yaml)
  infra/             # bootstrap/, env/
  scripts/           # kind-up.sh
  .github/workflows/ # AD-17
  docs/adr/          # 2–3 decision records (epic 8)
```

## Capability → Architecture Map

| Capability | Lives in | Governed by |
| --- | --- | --- |
| R1 ingest, both ticket kinds, outcomes | `jobs.ingest` (person-run) → snapshot → `jobs.load`; `core` kind/outcome/duplicate rule | AD-6, AD-7, AD-8, AD-26 |
| R2 keyword / dense / hybrid retrieval | `core` modes over `adapters.postgres`, `/v1/search` | AD-1, AD-4, AD-9, AD-19, AD-20, AD-21 |
| R3 pgvector on CNPG, backups, drills | CNPG `Cluster`, Barman plugin | AD-9, AD-13, AD-18 |
| R4 remote MCP, authenticated | `mcp` Deployment, `/mcp` | AD-3, AD-5, AD-14, AD-15 |
| R5 one search page | `http` in `api` | AD-4, AD-14 |
| R6 eval by mode × kind | `jobs.eval`, `eval/` | AD-1, AD-8, AD-12, AD-19, AD-26 |
| R7 gate on every PR, table from CI | `eval.yml` | AD-12, AD-17 |
| R8 one trace MCP → retrieval → DB | `telemetry`, collector, Tempo | AD-3, AD-10, AD-11 |
| R9 Grafana dashboard | `platform` (epic 7) | AD-11 |
| R10 apply < 30 min, destroy clean, < $10/mo | `infra/env`, `env-up/down.yml` | AD-15, AD-21, AD-22, AD-23, AD-24 |
| R11 Helm, OIDC deploys, same chart on kind | `deploy/charts`, workflows | AD-13, AD-16, AD-17, AD-25 |
| R12 README package | `docs/`, README, CI artifact | AD-11, AD-12 |
| R13 claims ledger | outside repo | Wording convention |
| Code search, first slice (no requirement yet) | `core.code`, `adapters.code_postgres`, `jobs.load_code`, `/v1/code/*`, two MCP tools | AD-27, AD-28, AD-29, AD-30 |

## Deferred

- **Outcome derivation rules**: epic 1 (story 14), from the Jira `resolution` per spike 12's `outcome-mapping.md`, with `/v1` `source` set to `label` for duplicate, `closing_comment` for answered and null otherwise. The shape and owner are fixed by AD-4 and AD-8.
- **The `short`/`log_heavy` threshold and the pair-extraction heuristics**: epics 1 and 2, under AD-8 and AD-12.
- **Snapshot file encoding and the exact v2 field types**: epic 1 (stories 13 and 14), within AD-6's field list. Corpus size is about 32,000 issues, capped at about 50,000, and must fit the 30-minute budget (AD-21).
- **How ingest reads the restored dump** (spike 12 used MongoDB 7) **and its client library**: story 13. It runs only on a person's machine, never in the image's runtime path.
- **The readable `key` on `/v1` and in MCP tool arguments**: epic 4, as an additive field (AD-4). See the open question below.
- **Which v2 fields fill the `0001` columns** (`resolved_at` into `closed_at`; `state_reason` left null): story 13, which owns the v2 load path.
- **Who builds and publishes the precomputed embedding assets** now that no snapshot workflow exists: epic 3, within AD-21 and AD-6's publish guards.
- **Source-link liveness**: story 13 checks a sample of `bugs.mojang.com/browse/<key>` links on today's tracker. If they fail, attribution falls back to the dataset DOI plus the key.
- **Embedding model, dimension and preprocessing**: epic 3, chosen by a scored eval behind the `Embedder` port. fastembed/ONNX is the default runtime.
- **Hybrid fusion method and weights, and the post-epic-3 default mode**: epic 3, decided by AD-12 scores.
- **OAuth provider and CIMD settings**: epic 6, under AD-5's external-AS rule. The settings are `client_id_metadata_document_supported`, `token_endpoint_auth_methods` `none`, and the Claude callback `claude.ai/api/mcp/auth_callback`.
- **Tunnel for kind before EKS**: epic 4, using a named tunnel. Cloudflare quick tunnels lack SSE and get a random hostname each time.
- **Node instance types, spot vs on-demand, and chart resource values**: epic 5 and epic 3 (AD-25).
- **Out of scope**: a youscope-style non-ML recommender (keyword BM25 is the baseline), an eval of tool-call behaviour, a second vector store, and server-side LLM generation.

- **Code search beyond the first slice**: linking tickets to their fixes stays deferred. Many large codebases, private repositories, re-indexing on change and Java are epic 12 (code handover), whose spike also decides whether code needs dense search. The slice loads one codebase, but its keys, hits and tools already carry the codebase name (AD-28, AD-29). Epic 12 replaces AD-28's hand-set pin for the repositories it follows, so it needs an architecture pass after its spike.
- **Log queries**: a separate feature after code search. The slice leaves room for it and designs none of it: `code_file.text` keeps the original text for exact lookup, and `code_version` is a commit that a log line's deployed version can be matched to. The prototype's `find_text`, `code_from_log` and prompt are the starting point.

### Open questions

- **Corpus terms.** Settled 2026-11-06 in epic 1: yes, with attribution, no author logins, masking of emails and secrets, and a takedown path (epic-search-baseline Constraints). No AD changes.
- **AWS account plan and credits.** Owner: epic 5. Partly answered 2026-11-12 (EKS research): the account runs on the Paid plan, because the Free plan closes the account after 6 months or when credits run out and would take the bootstrap layer with it. Whether the sign-up credits cover EKS is still open and does not gate the build.
- **Ground truth volume and corpus fit.** Answered by spike 12 (2026-11-06): 10,466 in-subset duplicate pairs (304 log-heavy at threshold 3, close to epic 2's floor), support-style player reports. The corpus switch drove AD-6, AD-8, AD-10, AD-17 and the Identifiers and Provenance conventions.
- **Embedding-model choice.** Stays on the initiative ticket. It doesn't change any AD.
- **MCP `get_issue` argument.** `number` is an internal Jira id, but an agent sees `MCL-6629` in a `url` and may call `get_issue(6629)`, silently getting a different issue. Owner: epic 4. It must settle this before the tool ships: either the tool takes `key`, or it exposes no bare integer argument.
- **GenAI semconv drift.** The current retrieval span in `semantic-conventions-genai` names `gen_ai.retrieval.top_k` and the span `retrieval`, where AD-10 has `ticketscope.retrieval.k` and `retrieval {mode}`. Revisit at the next telemetry change (epic 7 at the latest).
