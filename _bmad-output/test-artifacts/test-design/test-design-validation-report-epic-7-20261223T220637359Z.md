---
validation_scope: epic-7
run_timestamp: 20261223T220637359Z
validated_artifacts:
  - _bmad-output/test-artifacts/test-design/test-design-epic-7.md
status: PASS
---

# BMAD TEA validation report — Epic 7

**Overall result: PASS.** All nine findings from the first validation are resolved in the revised design. The review verified eight scored risks, coverage for R1–R8 and all 18 acceptance criteria, and 63 numbered scenarios.

Validated SHA-256 1b56347ea0dc6db5251ffb574fd840f95db16088410878b4d35d8d85ed963c80 after the final edit. This result applies to the design document. Kind, EKS, and the collector probe were not run in this validation. The first validation report (21:54 UTC) is retained locally in the worktree.

## Retest of previous findings

| Finding | Status | Evidence in the saved design |
| --- | --- | --- |
| F-01 · Error query | PASS | R-008 gives exact raw counter expectations for the failed tool, upstream-unreachable, API ERROR and 4xx cases. Each case also checks the installed query against an independent SERVER-only reference in the same scrape window. Labels and the other service's result are checked. Exact integers come from raw deltas. [Oracles and coverage](test-design-epic-7.md#independent-oracles), [Prometheus rate and increase semantics](https://prometheus.io/docs/prometheus/latest/querying/functions/#increase). |
| F-02 · Request and tool rates | PASS | Rows C and E require positive, correctly grouped request and tool rates, and check the API's exact request count. The MCP fixture accounts for messages in initialization and discovery, checks they contribute to the request rate, checks the installed description, and checks that those messages do not contribute to tool-call rates. [Test coverage plan](test-design-epic-7.md#test-coverage-plan). |
| F-03 · Screenshot delivery | PASS | Row A ties the image to the AC-8 live run, checks content and metadata before commit, and verifies the story branch contains the reviewed bytes by path and digest. The operator records the evidence in the story 7.2 plan. [Test coverage plan](test-design-epic-7.md#test-coverage-plan), [live evidence](test-design-epic-7.md#live-evidence). |
| F-04 · Release gate | PASS | Exit criteria refer to one gate. It requires 100% P0, at least 95% P1 without rounding up, all eight requirements, all mandatory acceptance criteria, and all three high-risk mitigations verified. Ancillary P1 failures need recorded waivers and still count against the pass rate. P2/P3 rates are informational and mandatory criteria remain required. [Exit criteria](test-design-epic-7.md#exit-criteria), [gate](test-design-epic-7.md#quality-gate-criteria). |
| F-05 · First event and isolation | PASS | The plan calls for a fresh kind baseline, a single failed call, scrape-health and sample evidence, a bounded wait, separate synthetic p95 windows, and no extra failure inside the measurement window. The API scale test preserves its finalizer. The time-to-visible service target remains UNKNOWN. [NFR planning](test-design-epic-7.md#nfr-planning), [test data and prerequisites](test-design-epic-7.md#prerequisites). |
| F-06 · Configuration and panel controls | PASS | Render cases cover C-7 connector naming and duration units, the collector-only target and AD-25 values ownership. The collector restart case verifies multiple raw instance IDs combine into one logical panel series. The job-exclusion cases have matching API and MCP positive controls. [Test coverage plan](test-design-epic-7.md#test-coverage-plan). |
| F-07 · CI dependencies and routing | PASS | The build branch must include the story 6.5 auth-on workflow. The plan separates file, render and E2E assertions, assigns invocation order and JUnit paths, and specifies the two-round procedure for manual kind checks. The source story's older one-round manual sentence is disclosed in Story Updates. [Entry criteria](test-design-epic-7.md#entry-criteria), [execution strategy](test-design-epic-7.md#execution-strategy), [story updates](test-design-epic-7.md#story-updates-applied-2026-12-23). |
| F-08 · Residual risk and thresholds | PASS | Residual risks are documented for R-003, R-004 and R-007. Unknown thresholds are assigned decision points or kept outside scope. Live evidence observes readiness through traffic and records memory peak separately when a read-only source is available. [NFR planning](test-design-epic-7.md#nfr-planning), [live evidence](test-design-epic-7.md#live-evidence), [mitigations](test-design-epic-7.md#mitigation-plans). |
| F-09 · Source wording and design history | PASS | The plan uses source-aligned paraphrases for the two previously flagged passages, includes commit 8022f9e in scope and adds a timestamped revision entry. Original risk IDs, categories and scores match the previous design. [Story updates](test-design-epic-7.md#story-updates-applied-2026-12-23), [quality progress](test-design-epic-7.md#quality--testing-progress). |

## Checklist evaluation

| Section | Status | Evaluation |
| --- | --- | --- |
| Epic-level prerequisites | PASS | Epic, initiative, brief, nine criteria per story and adopted architecture are available. The separate system-level TEA documents are optional for this scope. The plan resolves the story's manual traffic mismatch by pointing implementers to the two-round verification procedure. Entries about updating the build branch and preparing live access are future execution prerequisites. |
| Step 1 · Context loading | PASS | Reviewed epic, both stories, architecture, chart and workflow boundaries, existing regression tests and the relevant TEA knowledge fragments. The brief and initiative supply product requirements. |
| Step 2 · Risk assessment | PASS | All eight are actionable TECH or OPS failure modes. Probability, impact, computed scores, banding and high-risk plans reconcile. Mitigations have owners and story milestones. The three high-risk plans state residual risk and how to check it. |
| Step 2A · NFR planning | PASS | Security, performance, reliability and maintainability have operational requirements, validation and planned evidence. Unknown thresholds have assigned decisions or explicit exclusion. Startup retains the source threshold of strictly under 1800 s. Capacity/telemetry risks use the normal risk register. |
| Step 3 · Coverage design | PASS | All 18 criteria map to named evidence at an appropriate test level. Scenarios distinguish raw count, installed query, structural render and human evidence. Data isolation, tool and access needs, cleanup and runnable phase order are documented. No final NFR assessment is inferred. |
| Step 4 · Deliverables | PASS | Correct epic artifact path and template sections, matrices, execution strategy, quality gate, estimates and NFR plan. |
| Output · Risk matrix | PASS | Unique IDs, valid 1–3 values, all products verified, three score-6 risks flagged, and an actionable linked coverage row for each of the eight risks. |
| Output · Coverage matrix | PASS | R1–R8 are represented. Levels, priorities, owners and risk links reconcile. The numbered scenarios total 8 P0, 43 P1, 12 P2 and 0 P3. When checks span both render and runtime, they validate different properties. |
| Output · Execution strategy | PASS | Functional PR checks use existing job families, with sequential isolation where shared state requires it. Live checks require an operator and paid environment. No nightly or weekly suite is planned. A Playwright throughput claim is inapplicable to these pytest, Helm and Grafana API checks. |
| Output · Resource estimates | PASS | Uses ranges for nonempty priorities, overall hours and weeks, and ranges for live time. A zero-scenario P3 has zero effort. Estimates include fixtures and isolated execution work. |
| Output · Quality gates | PASS | One release rule governs pass rates, acceptance evidence, serious defects, high-risk mitigations and NFR evidence. The final NFR assessment remains with nfr-assess. |
| Quality · Evidence | PASS | Historical observations, planned checks and assumptions are distinguished. The short-interval probe remains historical evidence. Unknown peak memory, thresholds and timings have explicit dispositions. |
| Quality · Risk classification | PASS | TECH covers metrics correctness and integration. OPS covers deployment, teardown and operating readiness. Directly decided security controls have coverage. |
| Quality · Priority assignment | PASS | Priority is separate from scheduling, with the checklist's impact and workaround criteria. Eight P0 cases represent 12.7% of scenarios, above the advisory 10% guideline. They cover two controls with critical consequences through independent render variants and image evidence steps. |
| Quality · Test levels | PASS | File guards and Helm checks are distinct from installed service behavior and live evidence. A new UI-component suite or application-logic API suite is inapplicable to the changed surface. |
| Integration · Knowledge base | PASS | Risk governance, probability/impact, priorities, test levels and NFR criteria apply. The design identifies the relevant stack and repositories. |
| Integration · Status file | PASS | The original checkpoint records the create workflow. The revised artifact includes a dated Quality & Testing Progress entry with epic scope and an explicit UTC revision timestamp. |
| Integration · Workflow dependencies | PASS | Red-mode Automate is a separate action. Chart guards can run red before implementation, while the human screenshot check requires the live story. Broader automation maps to existing CI families and the planned gate. |
| Logistics · Not in scope | PASS | Epic boundaries and reasons are explicit. Existing traces remain available, performance scope follows the source, and README image placement stays in the later epic. |
| Logistics · Entry | PASS | Branch, workflow, data, environment and live sign-in prerequisites are specified, with pending conditions visible. |
| Logistics · Exit | PASS | Required rates, severe-defect gate, evidence coverage and live completion are consistent with the single quality gate. |
| Logistics · Team, tooling and access | PASS | Optional roster and system-level inventory do not apply. The plan names story ownership and includes kind tooling and operator/read-only live responsibilities. |
| Logistics · Interworking and regression | PASS | Existing collector, Tempo, Grafana, chart, API, MCP and deployment regressions are identified. The live sign-in and failure-drill coordination is documented. |
| Document quality · Instructions | PASS | Cases identify actors, inputs and expected outputs. Execution precedes evidence collection, state-dependent checks have prerequisites, and repository commands and terminology are preserved. |
| Document quality · Evidence and uncertainty | PASS | The document distinguishes reported probe results, planned verification and unresolved measurements. Test timeouts are separate from service targets. |
| Document quality · Protected content | PASS | Risk scores, requirement IDs, current source conditions, critical timing and exclusions were checked. Required headings and columns are present, and scored tables are outside examples and callouts. The saved revision was hashed and checked after editing. |
| System documents and handoff | PASS | Inapplicable. The selected artifact is epic-level. |
| Completion | PASS | The revised saved design passed applicable document checks. Human approval and implementation evidence remain pending under the plan. |
| Post-workflow actions and rollback | PASS | Team review, mitigation implementation, fixtures, automation and runtime evidence belong to subsequent work. Rollback is inapplicable to this completed validation. |

The only edited artifact was the selected test design. Story sources and the prior validation report were preserved.
