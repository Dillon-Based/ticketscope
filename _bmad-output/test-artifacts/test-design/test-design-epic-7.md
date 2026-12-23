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

**Scope:** full test design for Epic 7, against the refined epic and both stories with their acceptance criteria (commits `f800a3c`, `96e56b0`, `8022f9e`), and the adopted spine (AD-10, AD-11, AD-13, AD-14, AD-24, AD-25).

No epic 7 code exists. Every scenario below is planned, and none has run. Separately, this design ran a short **pipeline probe** (Appendix) to settle how the pinned collector behaves. Statements marked *(probe)* were observed there, with hand-made spans and outside the project's charts.

Three findings from the first review shaped the plan and the acceptance-criteria updates in `8022f9e`.

- **The latency panel can show dense and hybrid as one line (R-003).** With the connector's default buckets, spans of 105 ms (dense) and 195 ms (hybrid) both read 195 ms, and 17 ms (keyword) reads 48 ms *(probe)*. The original AC-4 pair of 20 ms and 100 ms falls in different default buckets and would pass. The updated AC-4 also checks 118 ms against 135 ms.
- **The first traffic after a start can be invisible (R-004).** A `rate()`-based p95 returned `NaN` for every mode after one batch of searches. A first error read `increase() = 0` when Prometheus scraped less often than the connector flushed, although the raw counter was 1 *(probe)*. The live check sends "one failing call", so it can meet this exact case.
- **Adding Prometheus with chart defaults adds much more than Prometheus (R-002, R-007).** The `prometheus-community/prometheus` chart's default render has three Deployments, a DaemonSet, a StatefulSet and two volume claims. The nodes' memory limits were already at 105% and 93%, and `env-down` deletes volume claims only in the app namespace.

**Risk Summary:**

- Total risks: 8
- High-priority risks (≥6): 3 (R-003, R-004 and R-007, all at 6)
- Critical categories: TECH (metric fidelity), OPS (node capacity, teardown)

**Coverage Summary:**

- P0 scenarios: 8 (~5–9 hours)
- P1 scenarios: 43 (~23–44 hours)
- P2/P3 scenarios: 12 (~5–10 hours)
- **Total effort**: ~33–63 hours (~1–2 weeks), plus one hand-run live window (Resource Estimates)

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
| R-003 | TECH | "The histogram buckets have to separate that range", 17 ms to 213 ms (story 7.1 Notes). The connector's default buckets jump from 10 to 50 to 100 to 200 to 400 ms. Overall p95 is 118 ms for dense and 135 ms for hybrid (README), which share the 100–200 ms bucket. At 105 ms and 195 ms, both modes read 195 ms *(probe)*. Consequence: the panel shows two modes as one line, or in an order set by bucket edges, so R2 is met in form and false in substance. The original 20 ms and 100 ms pair would pass with the default buckets. | 3 | 2 | 6 | Set explicit buckets that are dense between 10 and 300 ms. Extend AC-4 with a pair inside one default bucket (C-1). | Dillon; story 7.1 | AC-4 updated 2026-12-23; buckets in 7.1 |
| R-004 | TECH | Story 7.1 calls for two rounds of traffic. In the probe, one batch gave a new histogram series with no observed increase, and the p95 over `rate()` returned `NaN`. A slower scrape missed the initial zero sample for the new error series. The raw counter reached 1 while `increase()` returned 0. The probe did not use the chosen 15 s flush and 10 s scrape. Consequence: the operator sees an empty latency panel or a zero error count after a real failure, and a kind test that waits for data after one batch waits until it times out. | 3 | 2 | 6 | Flush every 15 s and scrape every 10 s (C-2). Kind tests and the live run send traffic in two rounds at least two scrapes apart. A test forces exactly one error on a series that did not exist. | Dillon; stories 7.1, 7.2 | Intervals in 7.1; single-error test in 7.2 |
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
| R-008 | TECH | "Count each service's own SERVER spans, so one call is not counted twice" (`tickets.toml`, story 7.1). The original verification only checked whether the count rose. Story 7.2 now requires exactly one increment per failure. When `/v1` answers 5xx or cannot be reached, `apiclient` sets `ERROR` on the `mcp` CLIENT span as well as the tool's SERVER span. A search that raises sets it on the `api` `retrieval` and SERVER spans. A check for any positive result would let two errors pass for one failure. The unknown-key case alone cannot reveal this because a 404 leaves the CLIENT span without an error. | 2 | 2 | 4 | Every request and error query filters on `span_kind="SPAN_KIND_SERVER"`. Story 7.2 checks both the exact raw count and the results of the installed query, including a tool call while `api` is unreachable (C-3). | Dillon; story 7.2 |

Score rationale:

- **R-002:** probability 2, because the defaults are wrong for this epic but the decision is explicit. Impact 2, because the wait for tagged volumes and the leftover check report it.
- **R-006:** probability 2, because story 6.7 is not done. Impact 2, because a second window recovers it at a small cost.
- **R-008:** probability 2, because one request can emit several ERROR spans and the panel needs a service and span-kind filter. Impact 2, because the count is wrong but not absent.

### Low-Priority Risks (Score 1-2)

| Risk ID | Category | Description | Probability | Impact | Score | Action |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ------ |
| R-001 | TECH | "No other attribute becomes a label" (epic Constraints, AD-11), but one allowed label takes client input. The MCP SDK copies the requested tool name into `gen_ai.tool.name` and the span name before it checks that the tool exists. Consequence: each made-up name adds a tool-call series and memory use, and the connector sets no limit by default. The live endpoint admits only signed-in callers. | 1 | 2 | 2 | Set a series limit (C-4). Test one unknown tool name. Owner: Dillon; story 7.1. |
| R-005 | OPS | "A new chart repository has to be added everywhere" (story 7.1 Notes). The guard test covers `kind-up.sh` and `ci.yml` but not `eks-crds.sh`, which `env-up` uses. Consequence: `helm dependency build` fails on EKS. The PR job `eks-gateway` runs the same script, so it would fail first, with a less direct message. | 1 | 2 | 2 | Add `scripts/eks-crds.sh` to the existing parametrised test. Owner: Dillon; story 7.1. |

### Clarifications (decided by the PO, 2026-12-23)

All seven are recorded as Decisions in the epic's Notes.

- **C-1, how finely the latency panel must separate modes.** *Decided:* AC-4 gains a second pair, 118 ms and 135 ms, the recorded overall p95 of dense and hybrid. Buckets are set explicitly.
- **C-2, the scrape and flush intervals.** *Decided:* flush every 15 s, scrape every 10 s. This replaces the first proposal of 15 s for both, which left no margin for a late scrape.
- **C-3, "rises" in story 7.2's AC-2 and AC-3.** *Decided:* "rises by exactly one", with a second AC-2 case while `api` is unreachable, where two `mcp` spans carry `ERROR`.
- **C-4, unknown tool names.** *Decided:* an unknown name shows as its own series, and the connector's `aggregation_cardinality_limit` is set. Story 7.1's plan picks the number.
- **C-5, what one `ticketscope-mcp` request is.** *Decided:* every protocol message counts, and the panel's description says so. The tool-call panel shows the calls alone.
- **C-6, which labels AC-7 allows.** *Decided:* a fixed list of eleven: the six AD-11 names plus `collector_instance_id`, `otel_scope_name`, `exported_job`, `job` and `instance`. The check ignores the histogram's own `le`. Every panel aggregates over `collector_instance_id`, which changes when the collector restarts.
- **C-7, names that will change upstream.** *Decided:* the connector is configured as `span_metrics`, with its duration unit set to `ms`.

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
| Security | No token, account id or person identifier in the committed screenshot (story 7.2 AC-9) | - | Person prepares the image, agent reviews it, and the person verifies the committed bytes match the reviewed image | Committed screenshot and matching digest in the live evidence record |
| Performance | `env-up` passes its smoke check in under 30 minutes, 1800 s (R8). The last recorded run took 908 s. | - | Live run | `scripts/run-summary.sh` output |
| Reliability | Every serving `platform` and `ticketscope` pod stays Ready on the two existing nodes during traffic (story 7.2 AC-7). Completed Jobs retain their terminal status. | R-007 | Chart render and read-only pod watch before, during and after AC-8 traffic | Live evidence record with readiness transitions, placement, requests, limits and restarts |
| Reliability | One failure is visible as one error | R-004, R-008 | Isolated kind cases compare exact raw counts and the installed query per service | `reports/mcp-telemetry-first-error.xml`, `reports/mcp-telemetry.xml`, `reports/mcp-telemetry-unreachable.xml`, `reports/kind-telemetry-spans.xml` |
| Maintainability | Panels derive from AD-10 spans only; no application code changes (R6, AD-11) | - | Kind tests run the stored queries; diff review | Kind junit report; PR diff |

| Unknown threshold | Owner and decision point |
| ----------------- | ------------------------ |
| Collector series limit (C-4) | Story 7.1 sets the value before render assertions are written, using the expected series budget and R-001. |
| Prometheus memory request and limit | Story 7.1 sets both before the render check is written. Story 7.2 reviews the observed fit before closing R-007. |
| Time-to-visible service target | UNKNOWN. Story 7.1 records the resolved query lookback and the SDK export allowance in its plan before implementation. The first-error polling ceiling adds two configured collector flush intervals and three scrape intervals to that allowance. Story 7.2 records the observed scrape-to-panel timing and refers any proposed service target to the PO before claiming one. The CI timeout is a test budget. |
| Throughput target | UNKNOWN and outside this epic's scope. |

---

## Independent Oracles

| What is checked | Independent oracle | Row |
| --------------- | ------------------ | --- |
| The p95 a panel shows | Test spans whose duration the test sets, sent straight to the collector | R-003 |
| The number of requests and errors | The test counts its own protocol messages, requests and failures and checks exact raw-counter deltas for the expected SERVER spans | (C), R-008 |
| The installed request and error rates | Compute rates from independently selected raw SERVER counter samples at the same evaluation time and lookback, grouped by expected service. Compare the installed query's returned labels and sample values against that reference. | (C), R-008 |
| The panel's query works | The query is read from the dashboard Grafana returns, never copied into the test | (C) |
| Metrics agree with traces | Tempo's SERVER spans for the same calls, through the existing `tests/tempo.py` | R-008 |

---

## Entry Criteria

- [x] Architecture spine adopted, with AD-11's pipeline and dimensions
- [x] Epic refined and sliced, with acceptance criteria for both stories
- [x] Story 6.5 merged to `main` (`dc19119`, reachable from `origin/main`)
- [ ] Epic build branch includes story 6.5's auth-on workflow and token helper before MCP telemetry CI is added
- [ ] Branch `worktree-epic-7-slice` merged to `main`
- [x] C-1 to C-7 decided by the PO (2026-12-23)
- [x] Story updates applied before story 7.1's plan checkpoint
- [ ] For story 7.2's live window: story 6.7's sign-in works, or the person has another signed-in client

## Exit Criteria

- [ ] Every mandatory rule in [Quality Gate Criteria](#quality-gate-criteria) passes.
- [ ] Kind verification for the four panels is recorded on the PR.
- [ ] The live evidence record links startup under 1800 s, pod readiness and restarts, four populated panels, the reviewed and committed AC-9 screenshot, and the clean leftover check after `env-down` (R5, R8).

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
| (A) The committed screenshot shows no token, account id or person identifier | R5 | E2E | - | 4 | Story 7.2 | Constraint: story 7.2 AC-9 and AGENTS.md. A public image containing an identifier would require takedown. Scenarios: (1) after AC-8 succeeds, the operator captures and crops that live dashboard to omit browser chrome and account controls. (2) The person checks for visible sensitive content, the agent reviews the candidate before commit, and the operator records the reviewed image's SHA-256. (3) Image metadata contains no user name, email or host name. (4) The operator verifies that the story branch contains the image at `docs/drills/epic-7-dashboard.png` and its committed bytes match the reviewed digest. The AC-8 evidence record identifies the same live run and links the commit path. |
| (B) Prometheus and Grafana have no public path | R7 | Integration | - | 4 | Story 7.1 | Constraint: R7 and AD-14. Consequence: Prometheus has no login, so a public route would open its query API to anyone, and nothing would signal it. Scenarios: (1) default, (2) kind and (3) EKS renders: every telemetry Service is `ClusterIP`, and no `HTTPRoute`, `Ingress` or target group names one. (4) Positive control: the same check fails on a render that sets the Prometheus Service to `NodePort`. |

**Total P0**: 8 tests, ~5–9 hours

### P1 (High)

**Criteria**: Core, frequent, or complex behavior with material user reach and a limited workaround.
Risk score is supporting evidence and is not a required condition.

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |
| The latency panel tells the three modes apart | R2 | E2E | R-003 | 4 | Story 7.1 | Mechanism: coarse histogram buckets. Boundary: collector, Prometheus and Grafana, so E2E. Consequence: the operator reads the wrong mode as faster. Workaround: open the traces in Tempo. Scenarios, on the panel's stored query: (1) real searches in all three modes give exactly three series with finite values (AC-3). (2) Test spans of 20 ms and 100 ms: the faster mode has the lower p95 (AC-4). (3) Test spans of 118 ms and 135 ms: the two series differ and keep their order (C-1). (4) Each p95 in cases 2 and 3 lies in the same configured bucket as the true duration. |
| The first events after a start are visible | R2, R4 | E2E | R-004 | 3 | Stories 7.1, 7.2 | A new series can lack a baseline. Scenarios: (1) send two rounds of searches in all three modes, separated by at least two observed successful scrapes, and assert finite p95 values. (2) On fresh kind telemetry, establish that the selected raw SERVER ERROR series is absent, send exactly one failed call, and capture the real scrape samples around it. Require the raw count to reach 1 and the installed error query to show a positive result only for `ticketscope-mcp`. (3) Poll until the expected series arrives or the observation budget expires. Failure output includes the missing series, sample timestamps and scrape health. See Test Data for distinguishing a lost baseline from delayed collection. |
| The collector and Prometheus use the agreed intervals | R2, R4 | Integration | - | 1 | Story 7.1 | (1) The chart render sets a 15 s flush and a 10 s scrape (C-2). This checks the configuration used by R-004. |
| Prometheus fits the two existing nodes | R8 | E2E | R-007 | 2 | Story 7.2 | A Pending or evicted pod can fail the paid window. A larger node needs a cost decision. Scenarios: (1) on the two existing nodes, record pod Ready transitions from before the AC-8 traffic until the dashboard check ends. Active pods in `platform` and `ticketscope` stay Ready, and finished Jobs remain completed (AC-7). (2) Record per-node requests and limits, pod placement, restart deltas and container termination reasons. No container was OOM-killed during the window. |
| Prometheus renders with bounded resources and one scrape target | R8 | Integration | - | 3 | Story 7.1 | Scenarios: (1) the EKS render has no Alertmanager, kube-state-metrics, node-exporter or Pushgateway. (2) Prometheus has the chosen memory request and limit. (3) The complete effective scrape configuration has exactly the collector metrics endpoint as its target, including any generated discovery jobs. These checks support R-007. |
| One failure is counted once, for the right service | R4 | E2E | R-008 | 6 | Story 7.2 | Use the raw count and stored-query oracles for each case. Pair the expected raw SERVER deltas with the installed query at the same scrape window. Scenarios: (1) `get_issue` with an unknown key adds exactly 1 for `ticketscope-mcp`, whose query series is positive and matches its SERVER-only reference (AC-2). (2) In that case, the API's 404 adds 0 for `ticketscope-api` and its query series stays zero or absent (AC-4). (3) A direct `/v1/search` 422 adds 0 for both services and neither query series becomes positive (AC-4). (4) A synthetic `api` SERVER and child `retrieval` span both carry ERROR. Expect exactly 1 and the corresponding reference rate for `ticketscope-api`, with no MCP increment or positive series (AC-3). (5) One tool call with `api` scaled to zero adds exactly 1 and the corresponding reference rate for `ticketscope-mcp` despite an ERROR CLIENT span. The API delta is zero and its query series is zero or absent (AC-2). (6) Tempo has exactly one SERVER ERROR span for that tool call's trace. |
| (C) The dashboard arrives with the release, and every panel's query works | R1, R5 | E2E | - | 6 | Stories 7.1, 7.2 | Scenarios: (1) Grafana's API returns the dashboard as provisioned after a fresh install (7.1 AC-5). (2) Every panel names the provisioned Prometheus datasource and its stored query executes. (3) After API and MCP traffic, the request query returns exactly one positive series per service, with the expected labels and reference values (7.1 AC-1). (4) With no other traffic, a known number of MCP searches increments the API SERVER counter by that count and produces its corresponding reference rate (7.1 AC-2). (5) Record the protocol messages actually sent in initialize, discovery and tool-call traffic. A batch containing initialize and tools/list without a tool call contributes its accounted-for messages to the MCP SERVER count and the installed request-rate series (C-5). (6) The installed request-rate panel's description says that all MCP protocol messages count (C-5). |
| (D) Job spans are excluded and collector instances do not split panels | R6 | E2E | - | 4 | Stories 7.1, 7.2 | Scenarios: (1) replay request-role SERVER and retrieval-role spans as `ticketscope-jobs`. Installed request and p95 queries show no new series or value attributable to those spans (7.1 AC-6). (2) Repeat with ERROR SERVER and tool-role spans for the error and tool queries (7.2 AC-5). (3) For each negative case, replay the same shape with the correct service, `ticketscope-api` for retrieval and `ticketscope-mcp` for tools. Require the expected positive panel response, including the relevant request and error series. (4) At the end of the synthetic kind invocation, restart only the collector and repeat matching traffic for the same logical service, mode and tool. Confirm that both collector IDs show counter increases in the fixed query window. Each installed panel emits one series per intended grouping with the combined result. For p95, compare against the combined input histogram (C-6). |
| (E) Tool calls show one series per tool | R3 | E2E | - | 2 | Story 7.2 | Scenarios: (1) on the installed tool query, known calls to `search_similar_issues` and `get_issue` produce exactly two correctly named, strictly positive rate series consistent with the observed raw calls in the window (AC-1). (2) An isolated initialize and tools/list batch produces no new tool series or positive tool rate, while row (C) verifies those messages count as MCP requests. |
| (F) The live dashboard shows data in all four panels | R5 | E2E | - | 3 | Story 7.2 | Constraint: story 7.2 AC-8. Consequence: the epic's Outcome is unmet. Scenarios, by a person through a port-forward: (1) the dashboard is present with no import. (2) After two rounds of searches in three modes, calls to both tools and one failing call, all four panels show data. (3) The public hostname serves no Grafana or Prometheus page. |
| (G) The rendered trace path and telemetry defaults follow the spine | R6 | Integration | - | 5 | Story 7.1 | Scenarios: (1) the rendered traces pipeline still exports to Tempo, with the connector as a second exporter. (2) The metrics pipeline's only receiver is the connector and its added dimensions match AD-11. (3) Tempo stays Grafana's default datasource. (4) The configured connector type is `span_metrics`, with duration unit `ms`, and both pipelines reference its configured ID (C-7). (5) Product telemetry defaults live in `platform/values.yaml`, and kind/EKS overlay files only set environment facts. Compare the effective collector, Prometheus and dashboard settings with the base render using equivalent required environment inputs (AD-25). |
| (G) Application code is unchanged | R6 | Unit | - | 1 | Story 7.1 | (1) Compare with the PR base and verify no files under `src/` changed. |
| (G) Existing trace checks still pass | R6 | E2E | - | 1 | Story 7.1 | (1) Require the existing Tempo and MCP trace regression checks in `tests/smoke` and `tests/mcp` to pass unchanged. |
| (H) The environment still starts in time and tears down clean | R8 | E2E | - | 2 | Story 7.2 | Constraint: R8 and initiative R10. Consequence: the initiative's 30-minute claim fails. Workaround: 892 s of slack against the last recorded run. Scenarios: (1) `env-up` records under 1800 s from apply start to smoke pass (AC-6). (2) After `env-down`, the leftover check is clean. |

**Total P1**: 43 tests, ~23–44 hours

### P2 (Medium)

**Criteria**: Secondary behavior with narrower user reach and an acceptable workaround. Risk score
is supporting evidence and is not a required condition.

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |
| Prometheus claims no volume | R8 | Integration | R-002 | 4 | Story 7.1 | Mechanism: a chart default that the teardown does not cover. Boundary: the chart render, so Integration. Consequence: a failed `env-up`, or a volume that keeps billing. Workaround: the leftover check names the volume, and a person deletes it. Scenarios: (1) default and (2) EKS renders hold no `PersistentVolumeClaim` or `volumeClaimTemplates` from the telemetry components. (3) Prometheus's data directory is an `emptyDir` in the render. (4) Positive control: the check fails with persistence turned on. |
| The tool panels have live traffic | R3, R4 | E2E | R-006 | 2 | Story 7.2 | Mechanism: no signed-in client in the window. Boundary: AuthKit, Claude Desktop and the live server, so E2E. Consequence: a second window. Workaround: rerun the window. Scenarios, by a person: (1) before the dashboard look, one signed-in tool call succeeds. (2) The look and the screenshot are recorded before the node loss begins. |
| Labels stay within the allow-list | R6 | E2E | R-001 | 3 | Story 7.1 | Scenarios: (1) after real traffic, metrics labels are within the C-6 allow-list apart from histogram `le` (AC-7). (2) A search using a unique synthetic query string leaves that string in no label value. (3) An unknown tool call adds one series with its name (C-4). Story 7.1 verifies the exported series. Story 7.2 also checks it through the installed tool panel after the normal two-tool check. |
| The collector caps aggregation cardinality | R6 | Integration | - | 1 | Story 7.1 | (1) The render sets `aggregation_cardinality_limit` to the positive value chosen in the story 7.1 plan. This check supports R-001 and C-4. |
| The new chart repository is added wherever the chart is built | R5 | Unit | R-005 | 2 | Story 7.1 | Mechanism: a missing `helm repo add`. Boundary: none, a file scan, so Unit. Consequence: `env-up` fails early. Workaround: add the line and rerun. Scenarios: (1) the existing repository test also covers `scripts/eks-crds.sh`. (2) `Chart.lock` pins the new dependency, through the existing lock test. |

**Total P2**: 12 tests, ~5–10 hours

### P3 (Low)

**Criteria**: Rare, cosmetic, or experimental behavior with minimal impact and an easy workaround.
Risk score is supporting evidence and is not a required condition.

No scenario meets these criteria. Panel layout and colours are judged by the person in row (F).

| Requirement | R ids | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ----- | ---------- | --------- | ---------- | ----- | ----- |

**Total P3**: 0 tests, 0 hours

### Acceptance evidence by story

| Story | Acceptance criteria and required evidence |
| ----- | ----------------------------------------- |
| 7.1 | AC-1, AC-2 → (C) request results and count; AC-3, AC-4 → R-003 and R-004; AC-5 → (C) provisioning; AC-6 → (D) on the first two panels; AC-7 → R-001 label check; AC-8, AC-9 → (B) render guards for Prometheus and Grafana. |
| 7.2 | AC-1 → (E); AC-2 → R-008 unknown-key and unreachable cases plus R-004 first-error evidence; AC-3, AC-4 → R-008 API ERROR and 4xx cases; AC-5 → (D) on all four panels; AC-6 → (H) startup summary; AC-7 → R-007 live watch; AC-8 → (F) live dashboard; AC-9 → (A) committed image and review. |

---

## Execution Strategy

**Philosophy:** Run every functional scenario in pull requests. Defer work that needs a person or a paid environment. Enable checks as each story delivers the panels they require. For the story 7.1 manual kind check, use the two rounds in its Verification table and wait for the data before opening both panels.

- **Pull request, `ci.yml`:** run file guards in `checks` (`reports/unit.xml`) and render assertions in `charts` (add `reports/chart-telemetry.xml` and upload it). In `integrated-check`, keep the existing integrated and smoke suites in `reports/kind.xml` and the in-place upgrade smoke in `reports/kind-upgrade.xml`. Run the dashboard provisioning check on the fresh release. Add a separate synthetic invocation after the initial suites, with `reports/kind-telemetry-spans.xml` for the p95 pairs, API ERROR pair, job controls and collector instance case.
- **Pull request, `mcp-e2e.yml`:** use story 6.5's auth-off/auth-on workflow after updating the epic build branch to include it. Keep the existing auth suites and their reports, and exclude dedicated telemetry cases from their broad collection. After switching on auth, run the cold-error case first in fresh telemetry state (`reports/mcp-telemetry-first-error.xml`). Run real traffic, message accounting and ordinary failure/4xx assertions in a dedicated invocation (`reports/mcp-telemetry.xml`) using the story 6.5 token helper. Run the scaled-to-zero telemetry case in a separate invocation after the normal suites (`reports/mcp-telemetry-unreachable.xml`), with the existing restore fixture. Keep the existing unreachable behavior cases and their `reports/mcp-unreachable.xml` outside the single-event measurement window. The reusable workflow uploads the reports directory. Mark each automated case with the applicable `pytest.mark.criterion` tag.
- **Hand-run, hitl:** the operator performs [Live evidence](#live-evidence) before the failure drill. Use the startup and teardown summaries and the recorded readiness and screenshot results for AC-6 through AC-9.
- **Nightly and weekly:** none planned.

The kind jobs already take about 15 minutes, because they build a cluster (`.github/kind-paths.yml`). No scenario here adds another cluster. There are no Playwright tests: the panel checks use Grafana's API.

---

## Resource Estimates

### Test Development Effort

| Priority | Count | Hours/Test | Total Hours | Notes |
| -------- | ----- | ---------- | ----------- | ----- |
| P0 | 8 | 0.6–1.1 | ~5–9 | Render checks with a positive control, screenshot review and delivery check |
| P1 | 43 | 0.5–1.1 | ~23–44 | Test-span sender, installed-query oracles, isolated kind invocations |
| P2 | 12 | 0.4–0.9 | ~5–10 | Mostly renders and file scans |
| P3 | 0 | - | 0 | None planned |
| **Total** | **63** | **-** | **~33–63** | **~1–2 weeks** |

**Hand-run session:** one live window shared with story 6.7 and the failure drill. The dashboard part needs ~0.5–1 environment-hour and ~1–2 person-hours.

### Prerequisites

**Test Data:**

- A test-span sender: one OTLP/HTTP request with a chosen service, name, kind, status, duration and attributes. The collector is not exposed, so it goes through a port-forward or the API server's proxy.
- **Scrape windows:** on kind, record successful scrape timestamps and capture the raw baseline before each event batch. Stop unrelated traffic and use a fixed evaluation time and the installed query's resolved lookback for paired checks. Confirm prior increments from earlier cases are outside that window before measuring another batch. When testing p95 pairs, send two batches per pair with at least two successful scrapes between them. Confirm the queried histogram count delta includes only that pair's spans. Keep the 20/100 ms and 118/135 ms pairs in different windows after the ordinary traffic suite. Start from clean kind telemetry if a case cannot otherwise establish isolation within its budget.
- **Raw count and query comparison:** compare integer counter snapshots before and after the event, with matching series labels and collector instance for ordinary cases. Check the independent expected service and SERVER status from the stimulus or trace. Derive reference rates from those raw samples using Prometheus rate semantics, the exact panel window and an independent grouping by the expected service or tool. Compare the installed query's complete result to the reference, including zero or absent controls and exclusion of unexpected labels. Use a floating-point comparison for rates. The raw delta is the exact integer oracle because Prometheus extrapolates rates and increases over the range. The restart case uses both collector IDs and evaluates each counter before combining per-service, per-mode or per-tool results.
- **First error:** in the dedicated kind invocation, confirm fresh Prometheus data and collector aggregation state for the selected ERROR series. If earlier suites populated it, reset only the ephemeral kind telemetry before taking the baseline and wait for the collector target to be healthy. Submit one failed call. Observe the first zero and positive counter samples where present, the query result and scrape timestamps. Poll with the observation budget in NFR Planning. Collect target health and actual sample timestamps throughout the budget. At expiry, report whether the raw sample arrived, whether a zero was scraped, and whether there was a scrape gap. An absent or nonpositive panel result at the deadline fails this case. The scrape record shows whether the initial zero was missed. Sending a second error would conceal the condition.
- **MCP traffic:** count the client-side protocol messages, including initialization and discovery, without recording bodies or credentials. Use the same trace window to diagnose any protocol message that has no SERVER span. A mismatch with C-5 stays open for the story before the check can pass.
- **Unreachable API:** bracket only the measured tool call between baseline and final samples. Keep the two existing behavior calls outside that window. Wait for the scaled-to-zero fixture before measuring. Restore the original replica count in the existing finalizer even on failure.

**Tooling:**

- A panel-query runner: reads the dashboard from Grafana's API and runs each stored query through Grafana's datasource proxy, building on `_grafana()` in `tests/smoke/test_gateway.py`.
- `tests/waiting.eventually` for every wait, and `tests/tempo.py` for the trace oracle.

**Environment:**

- kind from `scripts/kind-up.sh`, with `MCP_AUTH=1` where tool calls need a token.
- Epic 5's live environment and the read-only AWS profile.

### Live evidence

1. Before the failure drill, the operator dispatches `env-up`. Record the run link and apply-to-smoke time from `scripts/run-summary.sh` in the story 7.2 plan under AC-6–AC-9 evidence.
2. Before traffic, start a read-only pod watch in both namespaces and record Ready state, placement, requests, limits and restart counts. Carry the watch through the dashboard check. Record readiness transitions and compare restart counts and termination reasons at the end. A watch interruption leaves a gap to resolve before claiming continuous Ready evidence. If a read-only metrics source is available, record its observed memory peak separately. Otherwise record peak as UNKNOWN. Pod requests, limits and restarts document different observations.
3. The operator opens Grafana by port-forward and confirms a signed-in client works. Send searches in keyword, dense and hybrid in two rounds at least two observed successful scrapes apart. Then call both tools and send one failing tool call. Confirm all four panels show data before the drill starts.
4. The operator captures and reviews the dashboard as row (A) specifies. Link the reviewed SHA-256 and the final commit's `docs/drills/epic-7-dashboard.png` to the startup run and traffic window in the story plan.
5. After the shared window, the operator dispatches `env-down`. Record the teardown run link and clean leftover result from `scripts/run-summary.sh`. The agent uses the read-only profile and kubeconfig for observation and does not perform the writes or dispatches.

---

## Quality Gate Criteria

### Pass/Fail Thresholds

- **P0 pass rate**: 100% (no exceptions)
- **P1 pass rate**: ≥95% of all planned P1 scenarios, with no rounding up. Any non-passing P1 scenario must be ancillary and have a recorded waiver with the reason, approver and expiry. A waiver does not count as a pass.
- **P2/P3 pass rate**: ≥90% of applicable scenarios is informational. Mandatory acceptance checks still have to pass at either priority. Record N/A for a priority with zero scenarios.
- **High-risk mitigations**: R-003, R-004 and R-007 must all be verified complete.

### Coverage Targets

- **Epic requirements**: all eight of R1–R8 have passing evidence. Every acceptance criterion in both stories must have passing evidence at its specified level.
- **Security scenarios**: 100% (rows (A) and (B))
- **Business logic**: N/A, because the epic adds no application code
- **Edge cases**: ≥50% of the positive controls and first-event cases automated

### Non-Negotiable Requirements

- [ ] All pass-rate and coverage rules above are met.
- [ ] No high-priority or high-severity defect remains open.
- [ ] Live evidence shows `env-up` under 1800 s, continuous readiness during traffic, all four populated panels, the reviewed and committed screenshot, and a clean teardown leftover check.
- [ ] Planned NFR evidence is present. Unknown measurements are recorded with the dispositions in NFR Planning.

Full NFR PASS/CONCERNS/FAIL status is deferred to `nfr-assess` once evidence exists.

---

## Mitigation Plans

### R-003: Coarse buckets merge the modes (Score: 6)

**Mitigation Strategy:** explicit buckets in `values.yaml`, dense between 10 and 300 ms. AC-4 gains the 118 ms and 135 ms pair (C-1).
**Owner:** Dillon; story 7.1
**Timeline:** AC updated 2026-12-23; buckets in 7.1
**Status:** Planned
**Verification:** P1 row R-003, scenarios 2 to 4.

**Residual risk:** classic buckets still approximate p95. Story 7.1 reruns the separation checks if the bucket layout changes.

### R-004: The first events are invisible (Score: 6)

**Mitigation Strategy:** a 15 s flush and a 10 s scrape (C-2), traffic in two rounds, and a test of one single error.
**Owner:** Dillon; stories 7.1, 7.2
**Timeline:** intervals in 7.1; single-error test in 7.2
**Status:** Planned
**Verification:** the chart interval check, P1 row R-004 and its sample evidence.

**Residual risk:** a missed scrape can still hide the first delta. Story 7.2 records observed scrape gaps and keeps the mitigation open if the single-event check fails.

### R-007: Prometheus may not fit the nodes (Score: 6)

**Mitigation Strategy:** only the Prometheus server, with a memory request and limit, scraping only the collector. The live window records headroom. If pods do not fit, story 7.2 stops for a scope decision.
**Owner:** Dillon; stories 7.1, 7.2
**Timeline:** render test in 7.1; live record in 7.2
**Status:** Planned
**Verification:** the Prometheus render checks and P1 row R-007's live evidence.

**Residual risk:** the recorded workload cannot establish peak memory for other traffic patterns. Story 7.2 records the sampled load and hands unresolved fit or eviction observations to the PO before closing the risk.

---

## Story Updates (applied 2026-12-23)

The PO accepted these, and they are in the epic and story files.

| Story | Item | Change | Source |
| ----- | ---- | --------------- | ------ |
| 7.1 | AC-4 | AC-4 checks that the faster mode has the lower p95 for both the 20/100 ms and 118/135 ms pairs (story 7.1 Requirements). | R-003, C-1 |
| 7.1 | AC-7 check | Compare against a fixed list: the six AD-11 names plus the five labels the pipeline adds. | C-6 |
| 7.1 | Notes | The Notes and automated verification use two traffic rounds before checking the p95. The manual Verify line still says one round. Use the two-round procedure in this design. | R-004 |
| 7.1 | Notes | Add: Prometheus server only, no volume, a memory limit, a 15 s flush and a 10 s scrape, and the connector name, unit and series limit. | R-002, R-004, R-007, C-2, C-4, C-7 |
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

1. The build branch includes story 6.5 before MCP telemetry CI runs.
2. Before the story 7.2 live look, a person verifies the story 6.7 sign-in or prepares another signed-in client.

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

## Quality & Testing Progress

- **Scope:** Epic 7 test design, both stories.
- **Revision completed (UTC):** 2026-12-23T22:05:50+00:00.
- **Revision record:** addressed findings F-01 through F-09 from the first validation report. The original design checkpoint records the create workflow. This revision records the coverage, gate and evidence changes in the design. Planned checks await implementation.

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
