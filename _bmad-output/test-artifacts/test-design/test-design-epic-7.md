---
workflowStatus: 'completed'
totalSteps: 5
stepsCompleted: ['step-01-detect-mode', 'step-02-load-context', 'step-03-risk-and-testability', 'step-04-coverage-plan', 'step-05-generate-output']
lastStep: 'step-05-generate-output'
nextStep: ''
lastSaved: '2026-12-23'
runScope: 'epic'
runKey: 'epic-7'
inputDocuments:
  - _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/epic-grafana-dashboard.md
  - _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/tickets/story-an-operator-sees-request-rate-and-latency-by-mode-on-kind.md
  - _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/tickets/story-an-operator-sees-tool-calls-and-errors-and-the-whole-dashboa.md
  - _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/tickets/tickets.toml
  - _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md
  - _bmad-output/initiative-ticketscope/tickets/epic-eks-environment/tickets/story-tracer-the-page-and-mcp-answer-over-https-on-the-fixed-hostn-plan.md
  - _bmad-output/test-artifacts/test-design/test-design-epic-6.md
  - deploy/charts/platform/ (Chart.yaml, values.yaml, values-kind.yaml, values-eks.yaml, templates/storageclass.yaml)
  - src/ticketscope/telemetry.py
  - src/ticketscope/http/app.py
  - src/ticketscope/mcp/server.py
  - src/ticketscope/apiclient/__init__.py
  - src/ticketscope/mcp/spans.py
  - .venv/lib/python3.14/site-packages/mcp/server/_otel.py (mcp 2.3.0)
  - scripts/kind-up.sh, scripts/eks-crds.sh, scripts/eks-deploy.sh, scripts/eks-teardown.sh, scripts/check-eks-gateway.sh
  - .github/workflows/_kind-deploy.yml, .github/workflows/mcp-e2e.yml, .github/workflows/ci.yml
  - tests/unit/test_chart_telemetry.py, tests/unit/test_chart_backup_expanded.py, tests/smoke/test_gateway.py, tests/mcp/test_trace.py, tests/tempo.py
  - docs/drills/env-check.md
  - README.md (results table)
  - opentelemetry-collector-contrib v0.164.0 (spanmetricsconnector and prometheusexporter READMEs)
  - prometheus-community/prometheus chart 31.3.1 (values and default render)
  - knowledge/risk-governance.md
  - knowledge/probability-impact.md
  - knowledge/test-levels-framework.md
  - knowledge/test-priorities-matrix.md
  - knowledge/nfr-criteria.md
---

# Test Design: Epic 7 - One Grafana dashboard shows the service's telemetry

**Date:** 2026-12-23
**Author:** Dillon
**Status:** Draft

**Story ids:** the epic has two stories in one lane. Story 7.1 proves the pipeline on kind with two panels. Story 7.2 adds two panels and shows the dashboard on EKS. Criterion tags follow `ticketscope--e7-s<n>--AC-<k>`.

---

## Executive Summary

**Scope:** full test design for Epic 7, against the refined epic and both stories with their acceptance criteria (commits `f800a3c`, `96e56b0`), and the adopted spine (AD-10, AD-11, AD-13, AD-14, AD-24, AD-25).

No epic 7 code exists. Every scenario below is planned, and none has run. Separately, this design ran a short **pipeline probe** (Appendix) to settle how the pinned collector behaves. Statements marked *(probe)* were observed there, with hand-made spans and outside the project's charts.

Three findings shape the plan. In each, the stories' acceptance criteria can pass while the dashboard misleads the operator.

- **The latency panel can show dense and hybrid as one line (R-003).** With the connector's default buckets, spans of 105 ms (dense) and 195 ms (hybrid) both read 195 ms, and 17 ms (keyword) reads 48 ms *(probe)*. Story 7.1's AC-4 compares 20 ms with 100 ms, which fall in different default buckets, so AC-4 passes on this configuration.
- **The first traffic after a start can be invisible (R-004).** A `rate()`-based p95 returned `NaN` for every mode after one batch of searches. A first error read `increase() = 0` when Prometheus scraped less often than the connector flushed, although the raw counter was 1 *(probe)*. The live check sends "one failing call", so it can meet this exact case.
- **Adding Prometheus with chart defaults adds much more than Prometheus (R-002, R-007).** The `prometheus-community/prometheus` chart's default render has three Deployments, a DaemonSet, a StatefulSet and two volume claims. The nodes' memory limits were already at 105% and 93%, and `env-down` deletes volume claims only in the app namespace.

**Risk Summary:**

- Total risks: 8
- High-priority risks (≥6): 3 (R-003, R-004 and R-007, all at 6)
- Critical categories: TECH (metric fidelity), OPS (node capacity, teardown)

**Coverage Summary:**

- P0 scenarios: 7 (~4–8 hours)
- P1 scenarios: 37 (~20–38 hours)
- P2/P3 scenarios: 11 (~4–8 hours)
- **Total effort**: ~28–54 hours (~1–1.5 weeks), plus one hand-run live window (Resource Estimates)

---

## Not in Scope

| Item | Reasoning | Mitigation |
| ---- | --------- | ---------- |
| **Refused sign-ins** | "The auth check answers before any span opens, so no span-derived panel can count them" (epic Boundaries). | They stay in the `mcp` logs. |
| **Alerts, a second dashboard, metrics that outlive the environment** | Out by the epic's Boundaries. | None needed. |
| **Hand-written application metrics** | "The apps emit traces only" (Boundaries, AD-11). | Row (G) checks that no application code changed. |
| **Renaming AD-10 spans for the GenAI naming drift** | Decided against (epic Notes, 2026-12-23). | Row (G) keeps the span tree unchanged. |
| **Accuracy of the p95 against the eval's p95** | The README's p95 is measured inside the eval Job, on other hardware and without HTTP. | R-003's row uses spans of known duration instead. |
| **Placing the screenshot in the README** | epic-reviewer-package. | Row (A) keeps the committed image safe to reuse. |
| **Load testing** | No source states a throughput target. | NFR Planning marks it UNKNOWN. |

---

## Risk Assessment

Sources were read in this order: the epic file, story 7.1, story 7.2, the epic's `tickets.toml`, the spine, then the charts, scripts and SDK they name. IDs follow the order in which each gap first appears. Statements that describe a decided control (p95 only, 4xx not counted, no public route, screenshot content) carry coverage rows with `-` in `Risk Link`, not scored risks.

### High-Priority Risks (Score ≥6)

| Risk ID | Category | Description | Probability | Impact | Score | Mitigation | Owner | Timeline |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- | -------- |
| R-003 | TECH | "The histogram buckets have to separate that range", 17 ms to 213 ms (story 7.1 Notes). The connector's default buckets jump from 10 to 50 to 100 to 200 to 400 ms. Overall p95 is 118 ms for dense and 135 ms for hybrid (README), which share the 100–200 ms bucket. At 105 ms and 195 ms, both modes read 195 ms *(probe)*. Consequence: the panel shows two modes as one line, or in an order set by bucket edges, so R2 is met in form and false in substance. AC-4's 20 ms and 100 ms pass regardless. | 3 | 2 | 6 | Set explicit buckets that are dense between 10 and 300 ms. Extend AC-4 with a pair inside one default bucket (C-1). | Dillon; story 7.1 | AC-4 update before story 7.1's plan checkpoint |
| R-004 | TECH | "Rates need at least two scrapes" (story 7.1 Notes). Waiting is not always enough: (a) a new histogram series starts at its first value, so `histogram_quantile` over `rate()` is `NaN` until a second batch of searches arrives *(probe)*; (b) the connector exports an initial 0 for a new `calls` series for one flush only, so a slower scrape can miss it, and the first error then adds nothing to `increase()` *(probe)*. Consequence: the operator sees an empty latency panel or a zero error count after a real failure, and a kind test that waits for data after one batch waits until it times out. | 3 | 2 | 6 | Set `scrape_interval` no longer than `metrics_flush_interval` (C-2). Kind tests and the live run send traffic in two rounds at least two scrapes apart. A test forces exactly one error on a series that did not exist. | Dillon; stories 7.1, 7.2 | Intervals in 7.1; single-error test in 7.2 |
| R-007 | OPS | "Limits were 105% and 93%, and live peak was never measured" (story 7.2 Notes), while the node group "stays at two `t4g.medium`" with about 3.3 GiB allocatable each. The Prometheus chart sets no `server` resources by default, and enables Alertmanager, kube-state-metrics, node-exporter and Pushgateway. Consequence: pods stay Pending and `env-up` fails, or memory pressure evicts `api` or a database instance in the live window that story 6.7 and the failure drill share. | 2 | 3 | 6 | Disable the four extra components. Set a memory request and limit on Prometheus and scrape only the collector. A render test holds both. Record requests, limits, placement and restarts live. If it does not fit, story 7.2 stops for a scope decision. | Dillon; stories 7.1, 7.2 | Render test in 7.1; live record in 7.2 |

Score rationale:

- **R-003:** probability 3, because it happens on the default configuration. Impact 2, because the panel misleads but search still works.
- **R-004:** probability 3, because it happened on the first batch each time in the probe. Impact 2, because later traffic fills the panels.
- **R-007:** probability 2, because requests leave room (35% and 25%) while limits do not. Impact 3, because an eviction can take down the live service and spoil a paid window.

### Medium-Priority Risks (Score 3-4)

| Risk ID | Category | Description | Probability | Impact | Score | Mitigation | Owner |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- |
| R-002 | OPS | "Metrics are kept for the environment's life only, with no persistent volume" (epic Notes). The Prometheus chart enables an 8 GiB volume by default, and Alertmanager adds a second claim. `eks-teardown.sh` deletes claims with `kubectl -n "$APP_NS" delete pvc --all`, the app namespace only, and no template marks a default StorageClass. Consequence: a claim in `platform` stays Pending and fails `env-up`, or its EBS volume outlives the cluster, fails the leftover check and keeps billing. | 2 | 2 | 4 | Persistence off. A render test fails on any claim from the telemetry components in the default or EKS render. | Dillon; story 7.1 |
| R-006 | OPS | "With auth on, live tool calls need a signed-in client" (story 7.2 Notes), and the window is shared with story 6.7 and the failure drill. Consequence: with no signed-in client, the tool-call and `ticketscope-mcp` error panels stay empty, AC-8 cannot be met, and a second paid window is needed. | 2 | 2 | 4 | Story 6.7's sign-in works before the dashboard look starts. The runbook lists the traffic in order: searches, tool calls, the failing call, the screenshot, then the node loss. | Dillon (hitl); story 7.2 |
| R-008 | TECH | "Count each service's own SERVER spans, so one call is not counted twice" (`tickets.toml`, story 7.1). The request-rate panel has an exact-count check (AC-2), but story 7.2's AC-2 and AC-3 only ask that the error count "rises". When `/v1` answers 5xx or cannot be reached, `apiclient` sets `ERROR` on the `mcp` CLIENT span as well as the tool's SERVER span. A search that raises sets it on the `api` `retrieval` and SERVER spans. Consequence: the error panel shows two errors for one failure and still passes. AC-2's planned input, an unknown key, cannot reveal this: a 404 leaves the CLIENT span without an error. | 2 | 2 | 4 | Every request and error query filters on `span_kind="SPAN_KIND_SERVER"`. Story 7.2's checks assert a rise of exactly 1, and add a tool call made while `api` is unreachable (C-3). | Dillon; story 7.2 |

Score rationale:

- **R-002:** probability 2, because the defaults are wrong for this epic but the decision is explicit. Impact 2, because the wait for tagged volumes and the leftover check report it.
- **R-006:** probability 2, because story 6.7 is not done. Impact 2, because a second window recovers it at a small cost.
- **R-008:** probability 2, because only the request-rate panel has an exact check. Impact 2, because the count is wrong but not absent.

### Low-Priority Risks (Score 1-2)

| Risk ID | Category | Description | Probability | Impact | Score | Action |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ------ |
| R-001 | TECH | "No other attribute becomes a label" (epic Constraints, AD-11), but one allowed label takes client input. The MCP SDK copies the requested tool name into `gen_ai.tool.name` and the span name before it checks that the tool exists. Consequence: each made-up name adds a tool-call series and memory use, and the connector sets no limit by default. The live endpoint admits only signed-in callers. | 1 | 2 | 2 | Decide C-4. Test one unknown tool name. Owner: Dillon; story 7.1. |
| R-005 | OPS | "A new chart repository has to be added everywhere" (story 7.1 Notes). The guard test covers `kind-up.sh` and `ci.yml` but not `eks-crds.sh`, which `env-up` uses. Consequence: `helm dependency build` fails on EKS. The PR job `eks-gateway` runs the same script, so it would fail first, with a less direct message. | 1 | 2 | 2 | Add `scripts/eks-crds.sh` to the existing parametrised test. Owner: Dillon; story 7.1. |

### Clarifications for the PO (not scored)

None is decided yet. Each entry gives a proposal.

- **C-1, how finely the latency panel must separate modes.** AC-4 checks order for 20 ms and 100 ms only. *Proposed:* add a second pair, 118 ms and 135 ms, the recorded overall p95 of dense and hybrid. The two series must differ and keep their order.
- **C-2, the scrape and flush intervals.** No source states them. The defaults are 1 minute (chart) and 60 s (connector), so data would take minutes to appear. *Proposed:* 15 s for both, set explicitly, with a render test that the scrape is not slower than the flush.
- **C-3, "rises" in story 7.2's AC-2 and AC-3.** *Proposed:* "rises by exactly one", as story 7.1's AC-2 already does for requests, and a second AC-2 case with `api` unreachable, where two `mcp` spans carry `ERROR`.
- **C-4, unknown tool names.** *Proposed:* set the connector's `aggregation_cardinality_limit`, and show an unknown name as its own series, because it is a real failed call.
- **C-5, what one `ticketscope-mcp` request is.** The SDK opens a SERVER span for every protocol message (`initialize`, `tools/list`), not only `tools/call`. So one tool call by a new client counts as several requests, and a protocol error counts as an error. *Proposed:* accept this for R1 and R4, since the server did serve each message, and say "MCP messages" in the panel description. The tool-call panel shows the calls alone.
- **C-6, which labels AC-7 allows.** The pipeline adds `collector_instance_id`, `otel_scope_name`, `exported_job`, `job` and `instance` *(probe)*. None is a span attribute. *Proposed:* AC-7's check is an allow-list: the six AD-11 names plus these five. Every panel aggregates over `collector_instance_id`, which changes when the collector restarts.
- **C-7, names that will change upstream.** The v0.164.0 README deprecates `spanmetrics` for `span_metrics`, and says the default duration unit will change from `ms` to `s`, which renames the metric the latency panel reads. *Proposed:* use `span_metrics` and set the unit explicitly.

### Risk Category Legend

- **TECH**: Technical/Architecture (flaws, integration, scalability)
- **SEC**: Security (access controls, auth, data exposure)
- **PERF**: Performance (SLA violations, degradation, resource limits)
- **DATA**: Data Integrity (loss, corruption, inconsistency)
- **BUS**: Business Impact (UX harm, logic errors, revenue)
- **OPS**: Operations (deployment, config, monitoring)

---

## NFR Planning

**Purpose:** Capture epic-specific NFR thresholds, planned validation, and evidence expected for later `nfr-assess`. This is not a final evidence audit.

| NFR Category | Requirement / Threshold | Risk Link | Planned Validation | Evidence Needed |
| ------------ | ----------------------- | --------- | ------------------ | --------------- |
| Security | Prometheus and Grafana have no `HTTPRoute`, `Ingress`, `LoadBalancer` or `NodePort` (R7) | - | Chart render tests on the default, kind and EKS values | `ci.yml` charts job |
| Security | No token, account id or person identifier in the committed screenshot (story 7.2 AC-9) | - | Person checks, agent reviews before the commit | Story 7.2's plan |
| Performance | `env-up` passes its smoke check in under 30 minutes, 1800 s (R8). The last recorded run took 908 s. | - | Live run | `scripts/run-summary.sh` output |
| Reliability | Every `platform` and `ticketscope` pod stays Ready on the two existing nodes (story 7.2 AC-7) | R-007 | Render test on resources; read-only `kubectl` in the live window | Placement, requests, limits and restarts in story 7.2's plan |
| Reliability | One failure is visible as one error | R-004, R-008 | Kind tests that force a single failure | `mcp-e2e` junit report |
| Maintainability | Panels derive from AD-10 spans only; no application code changes (R6, AD-11) | - | Kind tests run the stored queries; diff review | Kind junit report; PR diff |

**Unknown thresholds:** scrape and flush intervals (C-2), the p95 resolution the panel needs (C-1), Prometheus's memory request and limit, how soon a new event must appear on the dashboard, and a throughput target. None is guessed here.

---

## Independent Oracles

| What is checked | Independent oracle | Row |
| --------------- | ------------------ | --- |
| The p95 a panel shows | Test spans whose duration the test sets, sent straight to the collector | R-003 |
| The number of requests and errors | The number of calls the test itself made, compared with the change in the raw counter | R-008 |
| The panel's query works | The query is read from the dashboard Grafana returns, never copied into the test | (C) |
| Metrics agree with traces | Tempo's SERVER spans for the same calls, through the existing `tests/tempo.py` | R-008 |

---

## Entry Criteria

- [x] Architecture spine adopted, with AD-11's pipeline and dimensions
- [x] Epic refined and sliced, with acceptance criteria for both stories
- [x] Story 6.5 merged to `main` (`dc19119`), so CI has a token for tool calls
- [ ] Branch `worktree-epic-7-slice` merged to `main`
- [ ] C-1 to C-7 decided by the PO
- [ ] Proposed Story Updates applied before story 7.1's plan checkpoint
- [ ] For story 7.2's live window: story 6.7's sign-in works, or the person has another signed-in client

## Exit Criteria

- [ ] All P0 tests passing
- [ ] All P1 tests passing (or failures triaged)
- [ ] No open high-priority / high-severity bugs
- [ ] The kind checks for all four panels pass on a PR (R1–R7)
- [ ] One live window recorded: start-up under 1800 s, pod placement and restarts, four panels with data, a reviewed screenshot, and a clean leftover check after `env-down` (R5, R8)
- [ ] R-003, R-004 and R-007 mitigations complete

---

## Test Coverage Plan

P0, P1, P2 and P3 are priorities, not execution timing. The Execution Strategy section decides when each test runs. The Owner column names the story whose build writes the test or performs the run. The R ids column names the epic requirements each row proves.

Test Level uses the template's canonical names:

- **Unit:** file scans, with nothing running.
- **Integration:** one owned boundary, here a chart render (`helm template` to manifests).
- **E2E:** kind (`-m kind`), from a request or test span through the collector and Prometheus to the query stored in the dashboard, or a person's live window on EKS.

### P0 (Critical)

**Criteria**: Critical business, security, data-integrity, or compliance impact with no safe
workaround. Risk score is supporting evidence and is not a required condition.

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |
| (A) The committed screenshot shows no token, account id or person identifier | R5 | E2E | - | 3 | Story 7.2 | Constraint: story 7.2 AC-9 and AGENTS.md. Consequence: an identifier in a public repository. No workaround once pushed, short of a history rewrite. Scenarios: (1) the person crops the image to the dashboard, without the browser's address bar, tabs or account menu. (2) The agent views the image before the commit, and the plan records what was checked. (3) The image metadata holds no user name, email or host name. |
| (B) Prometheus and Grafana have no public path | R7 | Integration | - | 4 | Story 7.1 | Constraint: R7 and AD-14. Consequence: Prometheus has no login, so a public route would open its query API to anyone, and nothing would signal it. Scenarios: (1) default, (2) kind and (3) EKS renders: every telemetry Service is `ClusterIP`, and no `HTTPRoute`, `Ingress` or target group names one. (4) Positive control: the same check fails on a render that sets the Prometheus Service to `NodePort`. |

**Total P0**: 7 tests, ~4–8 hours

### P1 (High)

**Criteria**: Core, frequent, or complex behavior with material user reach and a limited workaround.
Risk score is supporting evidence and is not a required condition.

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |
| The latency panel tells the three modes apart | R2 | E2E | R-003 | 4 | Story 7.1 | Mechanism: coarse histogram buckets. Boundary: collector, Prometheus and Grafana, so E2E. Consequence: the operator reads the wrong mode as faster. Workaround: open the traces in Tempo. Scenarios, on the panel's stored query: (1) real searches in all three modes give exactly three series with finite values (AC-3). (2) Test spans of 20 ms and 100 ms: the faster mode has the lower p95 (AC-4). (3) Test spans of 118 ms and 135 ms: the two series differ and keep their order (C-1). (4) Each p95 in cases 2 and 3 lies in the same configured bucket as the true duration. |
| The first events after a start are visible | R2, R4 | E2E | R-004 | 4 | Stories 7.1, 7.2 | Mechanism: a new series has no earlier sample to compare with. Boundary: collector and Prometheus, so E2E. Consequence: an empty panel, or a real failure shown as zero. Workaround: send more traffic. Scenarios: (1) the rendered scrape interval is not longer than the flush interval (C-2). (2) Two rounds of searches, at least two scrapes apart, give a finite p95 for each mode. (3) One failed call on an error series that did not exist before makes the error panel's query non-zero. (4) Every wait polls with a timeout and names the missing series when it fails, with no fixed sleep. |
| Prometheus fits the two existing nodes | R8 | E2E | R-007 | 4 | Stories 7.1, 7.2 | Mechanism: extra components and missing resource limits. Boundary: the `platform` and `ticketscope` releases on shared nodes, so E2E; the render checks support it. Consequence: `env-up` fails, or `api` or the database is evicted. Workaround: a larger node, which changes the monthly cost and needs a decision. Scenarios: (1) the EKS render has no Alertmanager, kube-state-metrics, node-exporter or Pushgateway. (2) Prometheus has a memory request and limit in the render. (3) *Live:* every pod in both namespaces is Ready while the AC-8 traffic runs (AC-7). (4) *Live:* requests and limits per node, placement and restart counts are recorded, and no container was OOM-killed. |
| One failure is counted once, for the right service | R4 | E2E | R-008 | 6 | Story 7.2 | Mechanism: CLIENT and INTERNAL spans carry `ERROR` beside the SERVER span. Boundary: `mcp`, `api` and the pipeline, so E2E. Consequence: an inflated error rate. Workaround: check Tempo. Scenarios, on the raw counter with the panel's filter: (1) `get_issue` with an unknown key raises `ticketscope-mcp` by exactly 1 (AC-2). (2) The same call raises `ticketscope-api` by 0, because `/v1` answered 404 (AC-4). (3) A direct 422 from `/v1/search` raises `ticketscope-api` by 0 (AC-4). (4) A test trace with `ERROR` on the `api` SERVER span and its `retrieval` child raises `ticketscope-api` by exactly 1 (AC-3). (5) One tool call while `api` is scaled to zero raises `ticketscope-mcp` by exactly 1, not 2; it runs with `test_unreachable_api.py`. (6) Tempo holds one SERVER `ERROR` span for scenario 5's call. |
| (C) The dashboard arrives with the release, and every panel's query works | R1, R5 | E2E | - | 4 | Stories 7.1, 7.2 | Constraint: R5. Consequence: a manual import, or a blank panel. Scenarios: (1) Grafana's API returns the dashboard, marked as provisioned, after a fresh install (AC-5). (2) Every panel names the provisioned Prometheus datasource, and every stored query runs with no error. (3) After API and MCP traffic, the request-rate query returns one series for each of the two services (AC-1). (4) A known number of MCP searches raises the `ticketscope-api` request count by that number (AC-2). |
| (D) Job spans appear in no panel | R6 | E2E | - | 3 | Stories 7.1, 7.2 | Constraint: R6 and AD-11. Consequence: a load or eval run distorts the service's figures. Scenarios: (1) after a `ticketscope-jobs` test span with a retrieval mode, no panel query returns that service, and the mode's count does not change (7.1 AC-6). (2) The same for a SERVER span with status `ERROR` (7.2 AC-5). (3) Positive control: an identical span from `ticketscope-api` does change the panels. |
| (E) Tool calls show one series per tool | R3 | E2E | - | 2 | Story 7.2 | Constraint: R3. Consequence: the operator cannot see which tool is used. Scenarios: (1) calls to both tools give two series named after them (AC-1). (2) `initialize` and `tools/list` messages add no series. |
| (F) The live dashboard shows data in all four panels | R5 | E2E | - | 3 | Story 7.2 | Constraint: story 7.2 AC-8. Consequence: the epic's Outcome is unmet. Scenarios, by a person through a port-forward: (1) the dashboard is present with no import. (2) After two rounds of searches in three modes, calls to both tools and one failing call, all four panels show data. (3) The public hostname serves no Grafana or Prometheus page. |
| (G) The trace path does not change | R6 | Integration | - | 5 | Story 7.1 | Constraint: story 7.1's Invariants. Consequence: epic 1's and epic 4's trace evidence breaks. Scenarios: (1) the rendered traces pipeline still exports to Tempo, with the connector as a second exporter. (2) The metrics pipeline's only receiver is the connector, and its dimensions are the AD-11 names. (3) Tempo stays Grafana's default datasource. (4) The PR changes no file under `src/`. (5) The existing trace tests in `tests/smoke` and `tests/mcp` pass unchanged. |
| (H) The environment still starts in time and tears down clean | R8 | E2E | - | 2 | Story 7.2 | Constraint: R8 and initiative R10. Consequence: the initiative's 30-minute claim fails. Workaround: 892 s of slack against the last recorded run. Scenarios: (1) `env-up` records under 1800 s from apply start to smoke pass (AC-6). (2) After `env-down`, the leftover check is clean. |

**Total P1**: 37 tests, ~20–38 hours

### P2 (Medium)

**Criteria**: Secondary behavior with narrower user reach and an acceptable workaround. Risk score
is supporting evidence and is not a required condition.

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |
| Prometheus claims no volume | R8 | Integration | R-002 | 4 | Story 7.1 | Mechanism: a chart default that the teardown does not cover. Boundary: the chart render, so Integration. Consequence: a failed `env-up`, or a volume that keeps billing. Workaround: the leftover check names the volume, and a person deletes it. Scenarios: (1) default and (2) EKS renders hold no `PersistentVolumeClaim` or `volumeClaimTemplates` from the telemetry components. (3) Prometheus's data directory is an `emptyDir` in the render. (4) Positive control: the check fails with persistence turned on. |
| The tool panels have live traffic | R3, R4 | E2E | R-006 | 2 | Story 7.2 | Mechanism: no signed-in client in the window. Boundary: AuthKit, Claude Desktop and the live server, so E2E. Consequence: a second window. Workaround: rerun the window. Scenarios, by a person: (1) before the dashboard look, one signed-in tool call succeeds. (2) The look and the screenshot are recorded before the node loss begins. |
| Labels stay within the allow-list | R6 | E2E | R-001 | 3 | Story 7.1 | Mechanism: a client-supplied tool name, or an extra attribute copied to a label. Boundary: `mcp`, the collector and Prometheus, so E2E. Consequence: extra series and memory use. Workaround: restart Prometheus and the collector. Scenarios: (1) after real traffic, the metrics' labels are a subset of the C-6 allow-list (AC-7). (2) A search with a unique query string leaves that string in no label value. (3) A call to an unknown tool behaves as C-4 decides. |
| The new chart repository is added wherever the chart is built | R5 | Unit | R-005 | 2 | Story 7.1 | Mechanism: a missing `helm repo add`. Boundary: none, a file scan, so Unit. Consequence: `env-up` fails early. Workaround: add the line and rerun. Scenarios: (1) the existing repository test also covers `scripts/eks-crds.sh`. (2) `Chart.lock` pins the new dependency, through the existing lock test. |

**Total P2**: 11 tests, ~4–8 hours

### P3 (Low)

**Criteria**: Rare, cosmetic, or experimental behavior with minimal impact and an easy workaround.
Risk score is supporting evidence and is not a required condition.

No scenario meets these criteria. Panel layout and colours are judged by the person in row (F).

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |

**Total P3**: 0 tests, 0 hours

---

## Execution Strategy

**Philosophy:** Run every functional scenario in pull requests. Defer only work that needs a person or a paid environment. P0 through P3 are priority and are not execution timing.

- **Pull request, `ci.yml`:** the Unit and Integration rows in the existing jobs. The kind checks that need only `/v1` and test spans run in `integrated-check`.
- **Pull request, `mcp-e2e.yml`:** the kind checks that call tools. This workflow already runs with auth off and then on, and holds the token helper from story 6.5. The panel checks need one pass, not both.
- **Hand-run, hitl:** story 7.2's live window. A person runs `env-up` and `env-down`; the agent only reads.
- **Nightly and weekly:** none planned. Nothing here is long-running.

The kind jobs already take about 15 minutes, because they build a cluster (`.github/kind-paths.yml`). No scenario here adds another cluster. There are no Playwright tests: the panel checks use Grafana's API.

---

## Resource Estimates

### Test Development Effort

| Priority | Count | Hours/Test | Total Hours | Notes |
| -------- | ----- | ---------- | ----------- | ----- |
| P0 | 7 | 0.6–1.1 | ~4–8 | Render checks with a positive control, image review |
| P1 | 37 | 0.5–1.1 | ~20–38 | Test-span sender, panel-query runner, kind checks |
| P2 | 11 | 0.4–0.7 | ~4–8 | Mostly renders and file scans |
| P3 | 0 | - | 0 | None planned |
| **Total** | **55** | **-** | **~28–54** | **~1–1.5 weeks** |

**Hand-run session:** one live window shared with story 6.7 and the failure drill. The dashboard part needs ~0.5–1 environment-hour and ~1–2 person-hours.

### Prerequisites

**Test Data:**

- A test-span sender: one OTLP/HTTP request with a chosen service, name, kind, status, duration and attributes. The collector is not exposed, so it goes through a port-forward or the API server's proxy.
- **Isolation:** test spans change the same counters that real traffic does. A test with an invented mode breaks AC-3's "exactly three series" if it runs first. So counts are compared before and after, and the test-span checks run in their own pytest invocation after the real-traffic checks, as `test_unreachable_api.py` does today.

**Tooling:**

- A panel-query runner: reads the dashboard from Grafana's API and runs each stored query through Grafana's datasource proxy, building on `_grafana()` in `tests/smoke/test_gateway.py`.
- `tests/waiting.eventually` for every wait, and `tests/tempo.py` for the trace oracle.

**Environment:**

- kind from `scripts/kind-up.sh`, with `MCP_AUTH=1` where tool calls need a token.
- Epic 5's live environment and the read-only AWS profile.

---

## Quality Gate Criteria

### Pass/Fail Thresholds

- **P0 pass rate**: 100% (no exceptions)
- **P1 pass rate**: ≥95% (waivers required for failures)
- **P2/P3 pass rate**: ≥90% (informational)
- **High-risk mitigations**: 100% complete or approved waivers

### Coverage Targets

- **Critical paths**: ≥80%, measured as R1–R8 each covered by at least one passing row
- **Security scenarios**: 100% (rows (A) and (B))
- **Business logic**: N/A, because the epic adds no application code
- **Edge cases**: ≥50% of the positive controls and first-event cases automated

### Non-Negotiable Requirements

- [ ] All P0 tests pass
- [ ] No high-risk (≥6) items unmitigated
- [ ] Security tests pass 100%
- [ ] Performance target met: `env-up` under 1800 s
- [ ] Planned NFR evidence exists, or `nfr-assess` has documented CONCERNS or waivers

Full NFR PASS/CONCERNS/FAIL status is deferred to `nfr-assess` once evidence exists.

---

## Mitigation Plans

### R-003: Coarse buckets merge the modes (Score: 6)

**Mitigation Strategy:** explicit buckets in `values.yaml`, dense between 10 and 300 ms. AC-4 gains the 118 ms and 135 ms pair (C-1).
**Owner:** Dillon; story 7.1
**Timeline:** AC update before 7.1's plan checkpoint
**Status:** Planned
**Verification:** P1 row R-003, scenarios 2 to 4.

### R-004: The first events are invisible (Score: 6)

**Mitigation Strategy:** scrape no slower than the flush (C-2), traffic in two rounds, and a test of one single error.
**Owner:** Dillon; stories 7.1, 7.2
**Timeline:** intervals in 7.1; single-error test in 7.2
**Status:** Planned
**Verification:** P1 row R-004, scenarios 1 to 3.

### R-007: Prometheus does not fit the nodes (Score: 6)

**Mitigation Strategy:** only the Prometheus server, with a memory request and limit, scraping only the collector. The live window records headroom. If pods do not fit, story 7.2 stops for a scope decision.
**Owner:** Dillon; stories 7.1, 7.2
**Timeline:** render test in 7.1; live record in 7.2
**Status:** Planned
**Verification:** P1 row R-007.

---

## Proposed Story Updates

These are proposals for the PO. This workflow changed no epic or story file.

| Story | Item | Proposed change | Source |
| ----- | ---- | --------------- | ------ |
| 7.1 | AC-4 | Add: "WHEN one mode's retrievals take 118 ms and another's take 135 ms, the latency panel shall show two different p95 values in that order." | R-003, C-1 |
| 7.1 | AC-7 check | Compare against a fixed list: the six AD-11 names plus the five labels the pipeline adds. | C-6 |
| 7.1 | Notes | Replace "wait for data rather than sleep" with "send traffic in two rounds, then wait for data": waiting after one batch never gives a p95. | R-004 |
| 7.1 | Notes | Add: Prometheus server only, no volume, a memory limit, and scrape no slower than the flush. | R-002, R-004, R-007 |
| 7.2 | AC-2, AC-3 checks | "rises" becomes "rises by exactly one". Add an AC-2 case with `api` unreachable: the unknown-key case cannot show a double count. | R-008, C-3 |
| 7.2 | AC-8 input | "Searches in three modes" becomes "two rounds of searches in three modes". | R-004 |

---

## Assumptions and Dependencies

### Assumptions

1. The Prometheus figures come from the `prometheus-community/prometheus` chart 31.3.1. The epic names no chart. Another choice reopens R-002 and R-007.
2. The probe used hand-made spans, short intervals and default buckets. Its numbers show the mechanism, not the project's future configuration.
3. No default StorageClass on EKS is inferred from the chart template, which sets no default annotation. It was not checked on a cluster.
4. The Grafana chart's `dashboards.<provider>.<name>.file` option reads files packaged inside the Grafana chart. A dashboard kept in the `platform` chart therefore needs a ConfigMap from a `platform` template.

### Dependencies

1. C-1, C-2, C-6 and C-7: required before story 7.1's plan checkpoint. C-3 to C-5: required before story 7.2's plan.
2. Story 6.7's sign-in: required before story 7.2's live look.

### Risks to Plan

- **Risk**: the epic is cut, as the first item on the brief's cut list.
  - **Impact**: R9 is dropped, and trace viewing stays.
  - **Contingency**: cut between stories. Story 7.1 alone gives a working two-panel dashboard on kind.

---

## Interworking & Regression

| Service/Component | Impact | Regression Scope |
| ----------------- | ------ | ---------------- |
| **OTel Collector** | Gains a connector and a metrics pipeline | `tests/unit/test_chart_telemetry.py`. Its "traces only" assertion is replaced, and its receiver and Tempo assertions stay. |
| **Tempo and Grafana** | Grafana gains a datasource and a dashboard | `test_the_trace_is_served_by_grafanas_tempo_datasource`; `tests/mcp/test_trace.py` |
| **`platform` chart on EKS** | New subchart | `tests/unit/test_chart_eks.py` (environment facts only), `test_eks_teardown.py` (finalizer kinds), the `eks-gateway` job |
| **`kind-up.sh` and `env-up`** | One more image to pull and pod to wait for | The runner-fit summary (memory and time) before and after; `env-up`'s `platform` stage, 145 s in the last recorded run |
| **`api` and `mcp`** | None expected | `lint-imports`; no diff under `src/` |

---

## Follow-on Workflows (Manual)

- Run `/bmad-tea-automate` in red mode to generate failing P0 tests (separate workflow; not auto-run). R-003, R-004 and R-008 also suit red tests before each story builds.
- Run `/bmad-tea-automate` for broader coverage once implementation exists.

---

## Approval

**Test Design Approved By:**

- [ ] Product Manager: Dillon Date:
- [ ] Tech Lead: Dillon Date:
- [ ] QA Lead: Dillon Date:

**Comments:**

---

## Appendix

### Pipeline probe (2026-12-23)

A local `otelcol-contrib` 0.164.0 (the chart's pin) and Prometheus 3.17.0, run in Docker for this design and removed after. The connector had default buckets and the two extra AD-11 dimensions. Hand-made spans were sent over OTLP/HTTP.

| Question | Observed |
| -------- | -------- |
| p95 with default buckets, from cumulative counts, 20 spans per mode | 17 ms read as 48; 105 ms read as 195; 195 ms read as 195 |
| p95 over `rate()` after one batch, flush 5 s, scrape 5 s | `NaN` for all three modes |
| `increase()` of a first error, flush 5 s, scrape 5 s | About 1 per span: the connector's initial 0 was scraped |
| `increase()` of a first error, flush 2 s, scrape 10 s | 0, while the raw counter was 1 |
| One failed tool call whose SERVER and CLIENT spans both carry `ERROR` | Counted 2 for `ticketscope-mcp` without a `span_kind` filter |
| Labels beyond the six AD-11 names | `collector_instance_id`, `otel_scope_name`, `exported_job`, `job`, `instance` |
| Duration metric name | `traces_span_metrics_duration_milliseconds_bucket` |

### Knowledge Base References

- `risk-governance.md` - Risk classification framework
- `probability-impact.md` - Risk scoring methodology
- `test-levels-framework.md` - Test level selection
- `test-priorities-matrix.md` - P0-P3 prioritization
- `nfr-criteria.md` - NFR planning

### Related Documents

- Epic: `_bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/epic-grafana-dashboard.md`
- Architecture: `_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md`
- Runbook: `docs/runbooks/eks-tracer.md`
- Connector: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.164.0/connector/spanmetricsconnector/README.md

---

**Generated by**: BMad TEA Agent - Test Architect Module
**Workflow**: `bmad-tea-test-design`
