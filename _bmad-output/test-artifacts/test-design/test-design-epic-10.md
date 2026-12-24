---
workflowStatus: 'completed'
totalSteps: 5
stepsCompleted: ['step-01-detect-mode', 'step-02-load-context', 'step-03-risk-and-testability', 'step-04-coverage-plan', 'step-05-generate-output']
lastStep: 'step-05-generate-output'
nextStep: ''
lastSaved: '2026-12-23'
runScope: 'epic'
runKey: 'epic-10'
inputDocuments:
  - _bmad-output/initiative-ticketscope/tickets/epic-code-search/epic-code-search.md (commit f0e4a46)
  - _bmad-output/initiative-ticketscope/tickets/epic-code-search/tickets/story-a-model-searches-and-reads-ticketscope-s-own-code-on-kind.md (commit f0e4a46)
  - _bmad-output/initiative-ticketscope/tickets/epic-code-search/tickets/tickets.toml (commit f0e4a46)
  - _bmad-output/initiative-ticketscope/initiative-ticketscope.md (R14)
  - _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-4, AD-5, AD-7, AD-10, AD-22, AD-25, AD-27 to AD-30)
  - docs/decisions/adr-context-map.md
  - docs/glossary.md
  - src/ticketscope/http/app.py, src/ticketscope/mcp/server.py, src/ticketscope/telemetry.py
  - src/ticketscope/adapters/postgres.py, src/ticketscope/adapters/release.py, src/ticketscope/jobs/load/main.py
  - migrations/0001_init.sql, .importlinter
  - deploy/charts/ticketscope/ (values.yaml, values-kind.yaml, templates/jobs.yaml)
  - scripts/kind-up.sh, scripts/eval_chart_changed.py
  - .github/workflows/ (ci.yml, eval.yml, mcp-e2e.yml, _kind-deploy.yml), .github/kind-paths.yml
  - tests/ (mcp, postgres, integrated, unit)
  - knowledge/risk-governance.md
  - knowledge/probability-impact.md
  - knowledge/test-levels-framework.md
  - knowledge/test-priorities-matrix.md
  - knowledge/nfr-criteria.md
---

# Test Design: Epic 10 - A model finds and reads the right source file over MCP

**Date:** 2026-12-23
**Author:** Dillon
**Status:** Draft

**Story ids:** the epic has one story, 10.1. It numbers its criteria as requirements (`E10-REQ-01a`), not as `AC-<n>`; C-8 sets the criterion tags.

---

## Executive Summary

**Scope:** full test design for Epic 10, against the refined epic and story 10.1 (commit `f0e4a46`) and the adopted spine (AD-27 to AD-30).

No epic 10 code exists. Every scenario below is planned, and none has run. This design did run a short **ranking probe** (Appendix) on a throwaway Postgres, with its own simple term splitter. Statements marked *(probe)* were observed there.

Three findings shape the plan.

- **The 80% floor may not hold for questions from someone who does not know the code (R-005).** Of 14 plain-words questions written for this design, 8 (57%) had the expected file in the top 10 *(probe)*. The spine's trial had 25 of 27 (93%), with questions "written by sessions that knew the code". With `tests/` left out of the index, the same 14 questions gave 12 (86%) *(probe)*.
- **More existing checks change than the story lists.** `tests/unit/test_import_linter_enforcement.py` asserts `Contracts: 10 kept, 0 broken.`, so the two new contracts break it. It is not among the "three tests" in the story's Notes.
- **The file-read check cannot run as written.** The story compares a read with `git show <commit>:<path>`, but `_kind-deploy.yml` checks out one commit only, so the pinned commit is not there (C-6).

**Risk Summary:**

- Total risks: 5
- High-priority risks (≥6): 1 (R-005, at 6)
- Critical categories: BUS (search quality), SEC (what may be indexed)

**Coverage Summary:**

- P0 scenarios: 2 (~1–2 hours)
- P1 scenarios: 57 (~25–45 hours)
- P2/P3 scenarios: 37 (~11–22 hours)
- **Total effort**: ~37–69 hours (~1–2 weeks)

The spine's target date is 2026-12-31. The upper half of the estimate does not fit before it; Risks to Plan says what to keep.

---

## Not in Scope

| Item | Reasoning | Mitigation |
| ---- | --------- | ---------- |
| **Dense search over code, several codebases, re-indexing on change, other languages** | Non-goals (epic Boundaries). | None needed. |
| **Code search on EKS** | "It stays off there" (epic Boundaries). | Row (P) checks that EKS values render no `load-code` Job. |
| **`find_text`, `code_from_log`, `investigate_ticket`** | They start the log-queries epic (epic Boundaries). | Row (N) checks that exactly four tools are listed. |
| **Code search in the eval gate** | Outside the gate by AD-30. | Row (R) checks that the baseline does not move. |
| **Code search on the search page** | Non-goal (epic Boundaries). | Existing page tests stay green. |
| **Load testing** | No source states a throughput or latency target for code search. | NFR Planning marks it UNKNOWN. |

---

## Risk Assessment

Sources were read in this order: the epic, story 10.1, its `tickets.toml`, the initiative, the spine, then the code and workflows they name. IDs follow the order in which each gap first appears. Statements that describe a decided control (digest check, excerpt order, off switch) carry coverage rows with `-` in `Risk Link`, not scored risks.

### High-Priority Risks (Score ≥6)

| Risk ID | Category | Description | Probability | Impact | Score | Mitigation | Owner | Timeline |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- | -------- |
| R-005 | BUS | "The queries were written by sessions that knew the code, so expect less from a stranger's; the 80% floor leaves room for that" (spine, Ranking trial). The result for a stranger's questions is unmeasured. In the probe it was 8 of 14, below the floor. Consequence: the top-10 check fails and blocks the story, or it passes only because the questions reuse words from the code, and R14 is met in form while real questions miss. | 3 | 2 | 6 | Commit the questions before their ranks are seen, and never edit one to make it pass. Below 80%, leave `tests/` out of the index first, and record both counts (C-1). | Dillon; story 10.1 | Before the question file is written; target 2026-12-31 |

Score rationale:

- **R-005:** probability 3, because the probe fell below the floor with the same ranker and commit as the trial. Impact 2, because the model reads several results and can search again, so a miss degrades the feature and does not break it.

### Medium-Priority Risks (Score 3-4)

| Risk ID | Category | Description | Probability | Impact | Score | Mitigation | Owner |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- |
| R-001 | SEC | INV-3, "distributable code only", has "Review" as its only check method (story, Verification), so no automated control exists. The repository and its CI are public. Consequence: a changed pin indexes code the project may not distribute, in public CI, and it cannot be recalled. | 1 | 3 | 3 | A unit test fixes the repository name in `values.yaml` and refuses a pin in any environment file. | Dillon; story 10.1 |
| R-002 | OPS | "A failed `load-code` fails the install, as a failed `load` does" (AD-22). `integrated-check` and `mcp-e2e` each install with code search on, so each PR adds two downloads from GitHub that can fail. Consequence: a GitHub outage fails two PR checks for a reason unrelated to the change. | 2 | 2 | 4 | A download timeout, the Job's `backoffLimit`, and a log line that names the URL and the cause. Eval deploys are already protected (E10-REQ-10). | Dillon; story 10.1 |
| R-004 | BUS | The live-model check is "Not in CI; a pattern for a later hand-run check" (spine, prototype table). The epic's outcome is about a model that finds and reads a file, but every planned check calls the tools with fixed input. The spike's 57% first pick was measured on other code. Consequence: the tools work and the outcome is still unproven. | 2 | 2 | 4 | One hand-run session with a live model and only the two code tools, recorded in the PR. | Dillon; story 10.1 |

Score rationale:

- **R-001:** probability 1, because the pin changes only by a reviewed edit. Impact 3, because publication cannot be undone.
- **R-002:** probability 2, because `load` already depends on GitHub in the same installs. Impact 2, because a re-run recovers it.
- **R-004:** probability 2, because the tool descriptions come from a spike that worked, on another codebase. Impact 2, because the search itself still answers.

### Low-Priority Risks (Score 1-2)

| Risk ID | Category | Description | Probability | Impact | Score | Action |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ------ |
| R-003 | TECH | The control count "is reported, not gated" (AD-30). Consequence: a ranking that returns the same popular files for every question raises both counts, and the check still passes. The control was 1 of 27 in the trial and 2 of 14 in the probe. | 1 | 2 | 2 | The report prints both counts on one line, and the PR review reads them together. Owner: Dillon; story 10.1. |

### Clarifications (decided by the PO, 2026-12-23)

None is in the epic, the story or the spine yet; Story and Spine Updates lists the edits.

- **C-1, `tests/` and a result below 80% (R-005).** *Decided:* `tests/` stays in the index. A question is never edited after its rank is seen. If the count is below 80%, the first change to try is leaving `tests/` out of the index, recorded in the PR with both counts. That makes the check easier to pass (59 files against 209 at `a359f09`), so the record says so.
- **C-2, questions with more than one right file.** *Decided:* one path for each question. A question that two files answer equally well is dropped at writing time.
- **C-3, line ranges the spine does not define.** *Decided:* a missing start means line 1. A missing end means the last line. An end past the last line is cut to it. A start past the last line returns 422, as do a start below 1 and a start after the end.
- **C-4, empty files.** 11 of the 223 Python files on `main` are empty. *Decided:* they are left out of the selection, so they are not in the digest or the index. Reading such a path returns 404.
- **C-5, decorators.** Python's `ast` starts a function at its `def` line. 533 of 2,748 functions, methods and classes have a decorator *(probe)*. *Decided:* an excerpt starts at the first decorator.
- **C-6, which commit is pinned, and how the test reads it.** *Decided:* the pin is a commit on `main`, because PRs are squash-merged. The kind test fetches it with `git fetch --depth=1 origin <commit>` before `git show`.
- **C-7, `scripts/eval_chart_changed.py`.** *Decided:* its render sets `code.enabled=false`, as the eval deploy does. Otherwise every later pin change would start the 45-minute eval for nothing.
- **C-8, criterion tags.** *Decided:* the requirement id is the last part of the tag: `ticketscope--e10-s1--E10-REQ-01a`.

### Risk Category Legend

- **TECH**: Technical/Architecture (flaws, integration, scalability)
- **SEC**: Security (access controls, auth, data exposure); here also the right to distribute what is indexed
- **PERF**: Performance (SLA violations, degradation, resource limits)
- **DATA**: Data Integrity (loss, corruption, inconsistency)
- **BUS**: Business Impact (UX harm, logic errors, revenue)
- **OPS**: Operations (deployment, config, monitoring)

---

## NFR Planning

**Purpose:** Capture epic-specific NFR thresholds, planned validation, and evidence expected for later `nfr-assess`. This is not a final evidence audit.

| NFR Category | Requirement / Threshold | Risk Link | Planned Validation | Evidence Needed |
| ------------ | ----------------------- | --------- | ------------------ | --------------- |
| Compliance | Only code the project may distribute is indexed (INV-3, AD-28) | R-001 | Unit test on the pin | `ci.yml` unit report |
| Security | No source text on any span; query text only by opt-in (E10-REQ-13b, AD-10) | - | Span tests in process and in Tempo | Unit and kind reports |
| Security | With auth on, the code tools need a token like the other tools | - | `tests/mcp` auth-on run | `reports/mcp-auth-on.xml` |
| Reliability | Ticket search and `/readyz` do not depend on the code index (INV-2) | - | Postgres-backed API test | `reports/containers.xml` |
| Reliability | A failed load keeps the previous index (E10-REQ-07) | R-002 | Postgres tests with a wrong digest and a failed download | `reports/containers.xml` |
| Maintainability | `core.code` stays separate from the rest of `core` (E10-REQ-14) | - | `lint-imports` and planted imports | `ci.yml` unit report |
| Search quality | At least 80% of at least 20 questions in the top 10 (E10-REQ-11a) | R-005 | Top-10 check on kind | `reports/kind.xml` and the printed counts |

| Unknown threshold | Owner and decision point |
| ----------------- | ------------------------ |
| Code search latency | UNKNOWN. No source states one. The story's PR can record a value; no test gates it. |
| `load-code` duration and deadline | UNKNOWN. Story 10.1 sets the Job's `activeDeadlineSeconds` from a measured run. |
| Live-model success rate (R-004) | UNKNOWN. The hand-run check records a count; the PO decides if it is good enough. |

---

## Independent Oracles

| Claim | Oracle that does not come from the code under test |
| ----- | -------------------------------------------------- |
| Lines returned are the lines at the pinned commit | `git show <commit>:<path>` (C-6) |
| The digest is computed as AD-28 says | A digest computed in the test over a small fixture, by hand-written code that does not import `load_code` |
| The excerpt is the right one | Expected line ranges written by hand for fixture files |
| The right file for each question | The committed question file, written before any rank was seen |
| Baseline unchanged | `git diff` against the PR base |

---

## Entry Criteria

- [ ] Epic 10 is on `main` (it was only on the local branch `worktree-code-search-architecture` on 2026-12-23)
- [ ] The decisions C-1 to C-8 are in the story and the spine (Story and Spine Updates)
- [ ] The pinned commit is on `main` and older than the question file
- [ ] A Postgres image is built for `tests/postgres` (`TICKETSCOPE_TEST_PG_IMAGE`)

## Exit Criteria

- [ ] All P0 and P1 tests pass
- [ ] The top-10 check passes with questions that were not edited after their ranks were seen
- [ ] The control count is in the job output beside the real count
- [ ] `eval/baseline.json` is byte-identical to the PR base, and the eval gate passes
- [ ] The hand-run model session (R-004) is recorded in the PR
- [ ] No open bug that breaks ticket search or lets a wrong index load

---

## Test Coverage Plan

P0 to P3 are priorities, not execution timing. Execution Strategy says when tests run. Row letters are for cross-reference in this document.

### P0 (Critical)

**Criteria**: Critical business, security, data-integrity, or compliance impact with no safe workaround. Risk score is supporting evidence and is not a required condition.

| Requirement | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ---------- | --------- | ---------- | ----- | ----- |
| (A) INV-3: the pin names only ticketscope's own repository | Unit | R-001 | 2 | DEV | **Consequence:** undistributable code in public CI; it cannot be recalled, and no workaround exists. **Mechanism:** a wrong value in a committed file, which crosses no boundary, so Unit. Scenarios: `values.yaml` names exactly `Dillon-Based/ticketscope` with a 40-character commit and a 64-character digest; neither `values-kind.yaml` nor `values-eks.yaml` sets any pin key. |

**Total P0**: 2 tests, ~1–2 hours

### P1 (High)

**Criteria**: Core, frequent, or complex behavior with material user reach and a limited workaround. Risk score is supporting evidence and is not a required condition.

| Requirement | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ---------- | --------- | ---------- | ----- | ----- |
| (B) E10-REQ-11a, 11b: the top-10 check | API | R-005 | 2 | DEV | **Consequence:** the model misses the file; it can search again, so P1. **Mechanism:** the ranking answers through `/v1/code/search`, one service's HTTP contract, so API. Runs on kind in `integrated-check`, against the pinned index. Scenarios: at least 20 questions, and at least 80% have their file at rank 1 to 10; every answer path is in the index (a read returns 200), so a stale path fails with its own message and not as a miss. |
| (C) Epic outcome: a live model finds and reads the right file | E2E | R-004 | 1 | Dillon | **Consequence:** the outcome is unproven while the tools work, so P1. **Mechanism:** model, `mcp`, `api` and Postgres together, so E2E. Hand-run on kind: a live model with only `search_code` and `get_code` gets questions from the committed file. Record the model, the number right, and the number of searches for each question. No threshold (UNKNOWN). |
| (D) E10-REQ-07: wrong content is refused | Integration | - | 4 | DEV | On Postgres, after a good load. Scenarios: a wrong digest exits non-zero, and files, excerpts and `code_meta` are unchanged; one changed byte is refused; one renamed file with the same bytes is refused; the same files in an archive with different compression are accepted, because the digest covers files and not the archive (AD-28). |
| (E) E10-REQ-06a, 06b: load once, all or nothing | Integration | - | 5 | DEV | On Postgres. Scenarios: a first load fills the three tables and `ticketscope_ro` can read them; a second run leaves `loaded_at` unchanged; a new `code_index_version` alone reloads; an error in the middle of the write leaves the old index; `load-code` changes no corpus table, and `load` changes no code table. |
| (F) E10-REQ-05, INV-2: issues stand alone | API | - | 3 | DEV | API over a migrated Postgres with a corpus. Scenarios: with no code index, both code endpoints return 503 as `application/problem+json`; in the same state `/v1/search` and `/readyz` return 200; both bodies are equal before and after a code load. |
| (G) E10-REQ-02a: which excerpt wins | Unit | - | 6 | DEV | `core.code` alone. One scenario for each step of AD-29's order, each built so that the next step would choose differently: the method wins over its class; 60 lines or fewer wins over a longer one with more terms; most distinct terms; shortest; lowest start line on a full tie; the whole-file excerpt only when no other holds a term. |
| (H) E10-REQ-01a, 02a: ranking and term counts in Postgres | Integration | - | 4 | DEV | `adapters.code_postgres`. Scenarios: scores are positive and descending, and a tie has a stable order; a stemmed match counts ("masked" in the question, `mask` in the file); a stop word never counts toward the covered terms; a question with no matching word returns no file. |
| (I) E10-REQ-01b: one term rule | Unit | - | 5 | DEV | Scenarios: `loadCorpus` and `load_corpus` give the same terms; `HTTPServer` and `p95` split as the story's plan states; "issue" and "result" are kept; path terms are present once; load and search call the same function. |
| (J) E10-REQ-02c: excerpts from Python files | Unit | - | 6 | DEV | Fixture files with hand-written line ranges. Scenarios: function, async function, method and class; a function inside a function; a decorated function starts at its first decorator (C-5); a file with no definitions (12 on `main` *(probe)*) has only its whole-file excerpt; a syntax error gives only the whole-file excerpt with `symbol` null; an empty file is not selected (C-4). |
| (K) E10-REQ-03a, 03b: file read | API | - | 7 | DEV | Scenarios: an inner range is exact and inclusive; the first and last single lines; no range on a short file; a missing start or end (C-3); an end past the last line is cut to it (C-3); 500 lines return 400 with `truncated` true and the full `total_lines`; a file with non-ASCII text comes back unchanged (12 such files on `main`). |
| (L) E10-REQ-01a, 02b: search response | API | - | 4 | DEV | Scenarios: the body matches the AD-29 shape, with `score_kind` `bm25` and the full commit; `k` omitted gives at most 10; `k` of 1 and 50 are accepted; an excerpt longer than 60 lines is cut to its first 60 with `truncated` true. |
| (M) E10-REQ-08a, 08d, 09b: the tool list follows the switch | Unit | - | 4 | DEV | `tests/unit/test_mcp_server.py`. Scenarios: variable unset, two tools; false, two tools; true, four tools with output schemas from `contract.code`; the `search_code` description says to read several results and to search again in other words. |
| (N) E10-REQ-08a to 08c, 03a: the tools through the Gateway | E2E | - | 5 | DEV | `tests/mcp` in `mcp-e2e`, auth off, then on. Scenarios: exactly four tools; `search_code` equals the `/v1/code/search` body; `get_code` equals the `/v1/code/file` body; its lines equal the file at the pinned commit (C-6); an unknown path is a tool error with the API's detail. |
| (R) INV-1: eval does not move | E2E | - | 1 | DEV | The existing `eval` job runs on this PR, because `core`, `adapters` and `migrations` change. The gate passes and `eval/baseline.json` has no diff against the base. |

**Total P1**: 57 tests, ~25–45 hours

### P2 (Medium)

**Criteria**: Secondary behavior with narrower user reach and an acceptable workaround. Risk score is supporting evidence and is not a required condition.

| Requirement | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ---------- | --------- | ---------- | ----- | ----- |
| (O) AD-22: a failed download | Integration | R-002 | 3 | DEV | **Consequence:** two PR checks fail; a re-run recovers them, so P2. **Mechanism:** `load-code` crosses one boundary to fetch its files, so Integration. Fake transport, real Postgres. Scenarios: a 503 exits non-zero with the old index intact; a timeout does the same; the log names the URL and the cause. |
| (P) E10-REQ-09a, 09c: chart switch | Unit | - | 5 | DEV | Scenarios: default values render no `load-code` Job; kind values render one; EKS values render none; the hook is post-install and post-upgrade with a weight above `load`'s 0; `mcp` gets `TICKETSCOPE_CODE_ENABLED` from the switch. Add a new test file to the `chart render tests` list in `ci.yml`, or no job with Helm runs it. |
| (Q) E10-REQ-10: eval deploys | Unit | - | 3 | DEV | Run `kind-up.sh` with stubbed tools, as `test_dense_expanded._run_kind_up` does. Scenarios: `EVAL_ENABLED=1` passes `code.enabled=false`; without it, the flag is absent; `eval_chart_changed.py` renders no `load-code` Job (C-7). |
| (S) E10-REQ-04a, 04b: refused requests | API | - | 7 | DEV | Scenarios: 404 for an unknown path and for `../` in a path; 422 for start below 1, start after end, start past the last line (C-3), `k` of 0, and `k` of 51. Each body is `application/problem+json`. |
| (T) E10-REQ-14: boundary | Unit | - | 3 | DEV | Extend `test_import_linter_enforcement.py`. Scenarios: `core.code` importing `core.model` breaks its contract; `core.modes` importing `core.code` breaks the other; the clean copy reports 12 contracts kept, not 10. |
| (U) E10-REQ-12: the verdict and its control | Unit | R-003 | 4 | DEV | **Consequence:** a weak check looks strong; a reader still sees both counts, so P2. **Mechanism:** a pure function over ranks, so Unit, like `tests/integrated/golden.py`. Scenarios: 16 of 20 passes; 15 of 20 fails; 19 questions fail whatever the count; the report has both counts, and the control never pairs a question with its own file. |
| (V) E10-REQ-13a, 13b: spans in process | Integration | - | 5 | DEV | In-memory exporter. Scenarios: `retrieval code` has exactly the AD-10 code attributes and no `ticketscope.retrieval.mode`; a file read has no retrieval span; query text is absent by default and present by opt-in; a marker string from an indexed file is on no span; the same holds when the store raises, and the span has status `ERROR`. |
| (W) E10-REQ-13a: the trace on kind | E2E | - | 1 | DEV | Extend `tests/mcp/test_trace.py`: one `search_code` call gives one trace, from the tool call to `retrieval code` to the database, with no source text. |
| (X) E10-REQ-11b: the search cannot find its questions | Unit | - | 1 | DEV | The question file is outside what the index selects, for example because it is not a `.py` file. This still holds after a later pin moves past it. |
| (Y) Code tools while `api` is down | E2E | - | 1 | DEV | Add both code tools to the cases in `tests/mcp/test_unreachable_api.py`. Each returns a tool error. |
| (Z) E10-REQ-06b: in-place upgrade on kind | E2E | - | 1 | DEV | After the second `kind-up.sh` in `integrated-check`, `code_meta.loaded_at` is unchanged. |

**Total P2**: 34 tests, ~10–20 hours

### P3 (Low)

**Criteria**: Rare, cosmetic, or experimental behavior with minimal impact and an easy workaround. Risk score is supporting evidence and is not a required condition.

| Requirement | Test Level | Risk Link | Test Count | Owner | Notes |
| ----------- | ---------- | --------- | ---------- | ----- | ----- |
| (AA) Questions with no usable word | API | - | 3 | DEV | An empty question, only stop words, only punctuation. Postgres returned no rows for each *(probe)*. Expect 200 with an empty list. No source states this; it follows from `SearchRequest`, which accepts an empty `query`. |

**Total P3**: 3 tests, ~1–2 hours

---

## Execution Strategy

**Philosophy:** run every functional scenario in pull requests, and defer only work with a material infrastructure or time cost. This project has no Playwright suite; its tests are pytest, and the kind jobs run in parallel with each other.

- **Pull request:** unit and chart tests (`checks`, `charts`), Postgres tests (`containers`), and the kind suites (`integrated-check`, `mcp-e2e`). `eval` also runs, about 45 minutes, because this epic changes `core`, `adapters` and `migrations`.
- **Nightly:** none.
- **Weekly:** the existing Monday eval on `main`. It covers `kind-up.sh` with `EVAL_ENABLED=1` on a real cluster.
- **Hand-run, once, before the story closes:** row (C).

---

## Resource Estimates

### Test Development Effort

Hours are for a person writing the tests, with setup.

| Priority | Count | Total Hours | Notes |
| -------- | ----- | ----------- | ----- |
| P0 | 2 | ~1–2 | Reads the chart values |
| P1 | 57 | ~25–45 | Postgres fixtures, the question file, MCP on kind |
| P2 | 34 | ~10–20 | Mostly extends existing test files |
| P3 | 3 | ~1–2 | One parametrised test |
| **Total** | **96** | **~37–69** | **~1–2 weeks** |

### Prerequisites

**Test Data:**

- The question file: at least 20 questions, each with one path, committed after the pinned commit (C-1, C-2)
- Small Python fixture files for excerpts, with hand-written line ranges: nested, decorated, syntax error, empty, longer than 60 lines
- A small file set with a digest computed independently

**Tooling:**

- `tests/postgres/conftest.py` for a migrated Postgres
- `tests/mcp/cluster.py` and `tests/mcp/protocol.py` for MCP calls on kind
- `tests/tempo.py` for traces

**Environment:**

- `TICKETSCOPE_TEST_PG_IMAGE`, with `TICKETSCOPE_REQUIRE_CONTAINER_TESTS=1` so a skip fails
- A kind cluster from `scripts/kind-up.sh`, with access to GitHub for the pinned commit

---

## Quality Gate Criteria

### Pass/Fail Thresholds

- **P0 pass rate**: 100% (no exceptions)
- **P1 pass rate**: 100% in required PR checks; row (C) is recorded, not scored
- **P2/P3 pass rate**: ≥90%, with each failure triaged
- **High-risk mitigations**: R-005 complete, or a waiver approved by the PO

### Coverage Targets

- **Requirements E10-REQ-01 to E10-REQ-14 and INV-1 to INV-3**: 100% have at least one planned row
- **Compliance scenarios**: 100%
- **`core.code` and `adapters.code_postgres`**: ≥80%

### Non-Negotiable Requirements

- [ ] All P0 tests pass
- [ ] R-005 is mitigated: questions committed before their ranks were seen, and none edited afterwards
- [ ] `eval/baseline.json` is unchanged
- [ ] Planned NFR evidence exists, or `nfr-assess` has documented CONCERNS or waivers

Final PASS, CONCERNS or FAIL for each NFR is left to `nfr-assess`.

---

## Mitigation Plans

### R-005: Real questions may miss the top 10 (Score: 6)

**Mitigation Strategy:**

1. Apply C-2: one right file for each question.
2. Write each question from what a reader wants to know, without identifiers or file names from the answer.
3. Commit the question file before anyone runs it. The commit order is the evidence.
4. Run the check. If the count is below 80%, keep the questions and leave `tests/` out of the index first (C-1). If that is not enough, change one ranking or term rule at a time. Bump `code_index_version` when a term or excerpt rule changes.
5. Record each attempt, its real count and its control count in the PR.

**Owner:** Dillon
**Timeline:** before the question file is written; target 2026-12-31
**Status:** Planned
**Verification:** row (B) passes on kind, and `git log` shows no edit to a question after the first run.

---

## Story and Spine Updates (not applied)

This workflow treats the epic, story and spine as read-only, so these edits are still to be made.

| Where | Edit | From |
| ----- | ---- | ---- |
| Spine AD-28, Source | Empty files are left out of the selection and the digest | C-4 |
| Spine AD-28, Pin | The pinned commit is on `main` | C-6 |
| Spine AD-29, Excerpts | An excerpt starts at the first decorator | C-5 |
| Spine AD-29, response shapes | The line-range rules | C-3 |
| Spine AD-30, Pass rule | Questions are never edited after their ranks are seen; below 80%, `tests/` leaves the index first | C-1, C-2 |
| Story 10.1, Requirements and Verification | The same rules in E10-REQ-02, 03, 04b, 06a and 11, and the pinned commit fetched before `git show` | C-1 to C-6 |
| Story 10.1, Notes | `tests/unit/test_import_linter_enforcement.py` also changes (10 contracts become 12); `eval_chart_changed.py` sets `code.enabled=false`; the tag format | C-7, C-8 |

---

## Assumptions and Dependencies

### Assumptions

1. The probe's term splitter is close to the one `core.code` will have. A different splitter can move the counts.
2. The 14 probe questions are a small sample with one author. They show that the floor is at risk; they do not predict the final number.
3. GitHub serves source archives by commit without a token, because the repository is public.

### Dependencies

1. Epic 10 merged to `main` - required before story 10.1 starts
2. The updates below in the story and the spine - required before the pin and digest are set

### Risks to Plan

- **Risk**: the tests do not fit before 2026-12-31.
  - **Impact**: the story slips, or tests are skipped without a decision.
  - **Contingency**: keep P0, P1 and rows (Q), (S) and (T). Move the other P2 and P3 rows to `deferred-work.md`, with the PO's agreement.
- **Risk**: epic 9 also edits `.importlinter`.
  - **Impact**: the contract count in row (T) conflicts.
  - **Contingency**: epic 10 lands first (epic Notes), and epic 9 updates the count.

---

## Interworking & Regression

| Service/Component | Impact | Regression Scope |
| ----------------- | ------ | ---------------- |
| **`mcp`** | Four tools when the switch is on | `tests/mcp/test_search_tool.py`, `tests/mcp/test_claude_desktop_replay.py` and `tests/unit/test_mcp_server.py` change from two tools to four. The captured requests in `tests/mcp/captured/` stay unchanged. |
| **`api`** | Two new endpoints, one new store | `tests/unit/test_app.py`, `tests/unit/test_contract.py`, `tests/smoke` |
| **Import contracts** | Two new contracts | `tests/unit/test_import_linter_enforcement.py` (10 becomes 12), `tests/unit/test_layer_imports.py` |
| **Chart and `kind-up.sh`** | A new hook Job and a new switch | `tests/unit/test_chart_*.py`, `tests/unit/test_eval_workflow.py`, `tests/unit/test_eval_chart_changed.py`, `tests/smoke` after the upgrade |
| **Eval** | Runs on the PR and must not move | `eval` job and gate |
| **EKS** | Off; nothing renders | `tests/unit/test_chart_eks.py`, `tests/eks/test_public_smoke.py` |

---

## Follow-on Workflows (Manual)

- Run `/bmad-tea-automate` in red mode for the P0 and P1 rows, after the story and spine updates.
- Run `/bmad-tea-automate` for broader coverage once the implementation exists.
- Run `/bmad-tea-trace` and `/bmad-tea-nfr` when CI evidence exists.

---

## Approval

**Test Design Approved By:**

- [ ] Product Owner: Dillon Date:
- [ ] Tech Lead: Dillon Date:

**Comments:**

---

## Appendix

### Ranking probe (2026-12-23)

Throwaway, on pg_textsearch 1.5.1 with the `english` configuration, ranking whole files as AD-29 describes. The questions were fixed before the first run and not changed.

| Commit | Files indexed | Questions with the expected file in the top 10 |
| ------ | ------------: | ---: |
| `159ebc6` (`main`) | 223, all folders | 8 of 14 (control: 2 of 14) |
| `a359f09` (the trial's commit) | 209 non-empty, all folders | 8 of 14 |
| `a359f09` | 59 non-empty, without `tests/` | 12 of 14 |

Ranks at `a359f09`, by question:

| Question | Expected file | All folders | Without `tests/` |
| -------- | ------------- | ---: | ---: |
| where are mentions and emails masked before publishing (the story's Verify question) | `src/ticketscope/jobs/ingest/mask.py` | 1 | 1 |
| how does the server check that a login token is valid | `src/ticketscope/mcp/auth.py` | 2 | 1 |
| which part decides that two bug reports are the same problem | `src/ticketscope/core/derive.py` | 19 | 7 |
| what stops a pull request from merging when search quality drops | `src/ticketscope/jobs/eval/gate.py` | not in 50 | 20 |
| where does the web page the user types a search into get built | `src/ticketscope/http/page.py` | 13 | 2 |
| how are results from the two search methods combined into one list | `src/ticketscope/core/modes.py` | not in 50 | 26 |
| where is the machine learning model downloaded when the container is built | `images/fetch_model.py` | 9 | 5 |
| how does the program read its environment variables | `src/ticketscope/settings.py` | 3 | 1 |
| code that turns text into vectors | `src/ticketscope/adapters/embedder.py` | 22 | 9 |
| where are database schema changes run | `src/ticketscope/jobs/migrate/main.py` | 20 | 8 |
| what writes the results table into the readme | `scripts/render_readme_table.py` | 1 | 1 |
| how do we download a file and verify its checksum | `src/ticketscope/adapters/release.py` | 1 | 1 |
| where are the tools an assistant can call defined | `src/ticketscope/mcp/server.py` | 4 | 1 |
| how are timing records sent to the tracing system | `src/ticketscope/telemetry.py` | 9 | 2 |

Limits: one author, 14 questions, one accepted file each, and a splitter that is not the product's. Do not reuse these questions in the committed file, because their ranks are now known.

### Knowledge Base References

- `risk-governance.md` - Risk classification framework
- `probability-impact.md` - Risk scoring methodology
- `test-levels-framework.md` - Test level selection
- `test-priorities-matrix.md` - P0-P3 prioritization
- `nfr-criteria.md` - NFR planning

### Related Documents

- Epic: `_bmad-output/initiative-ticketscope/tickets/epic-code-search/epic-code-search.md`
- Story: `_bmad-output/initiative-ticketscope/tickets/epic-code-search/tickets/story-a-model-searches-and-reads-ticketscope-s-own-code-on-kind.md`
- Architecture: `_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md` (AD-27 to AD-30)
- Decision: `docs/decisions/adr-context-map.md`

---

**Generated by**: BMad TEA Agent - Test Architect Module
**Workflow**: `bmad-tea-test-design`
