---
title: 'Integrated check on kind: an auth-on server through the Gateway'
type: 'feature'
ticket: '5'
created: '2026-12-23'
status: done
baseline_revision: d69e3e2659c428bdc9323ace8a98caca10154068
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** R1, R2, R3, R4

**Problem:** Auth on `/mcp` is proven only in-process and by chart renders. No check runs an auth-on server on a cluster, through the Gateway, with an issuer reached over the network.

**Approach:** `mcp-e2e.yml` runs the existing MCP suite with auth off, turns auth on through chart values on the same cluster, then runs the same suite with stub-signed tokens plus a new auth suite.

## Boundaries & Constraints

**Always:**
- Auth on/off is selected by chart values only; the plain kind release stays auth off.
- CI uses the in-cluster stub issuer only. The stub stays off the Gateway, and its key stays in memory.
- A failure in any line of the job's check fails the job.
- The on-phase fails, never skips, if the server turns out to have auth off.
- No token is printed in a test failure message or a log.

**Never:**
- Edit `tests/mcp/captured/` or its pin test, `src/`, the route table, or `_kind-deploy.yml`.
- Call WorkOS from CI, or add a Secret or a dependency.
- Refactor `tests/mcp/` structure (6.6) or touch the live EKS check (6.7).

## I/O & Edge-Case Matrix

All rows go through the Gateway with auth on, unless stated.

| ID | Scenario | Input / State | Expected Output / Behavior |
|----|----------|--------------|---------------------------|
| R1 | No token | `POST /mcp` on the public and tunnel hosts | 401, `WWW-Authenticate` names the metadata URL, no `error=` |
| R1 | Bad token | malformed; unpublished key (known and unknown `kid`); expired; wrong issuer; wrong audience; `alg: none`; no `exp` | 401, `error="invalid_token"`, empty body |
| R2 | Metadata | tokenless GET on both hosts | 200; `resource` is the `/mcp` URL, `authorization_servers` is the stub issuer |
| R2 | Other tokenless paths | `/mcp/`, `/mcp/x`; `/healthz`, `/mint`, `/jwks`, other `.well-known` paths | 401 for `/mcp*`; 404 for the rest |
| R3 | Valid token | both tools | same bodies as direct `/v1` calls |
| R3 | Desktop replay | captured requests plus a stub token | existing replay assertions pass |
| R3 | `/v1` and `/` | no token | 200 as before, no `WWW-Authenticate` |
| R4 | Auth off | plain release, no token | existing suite passes; metadata path is 404 |

</frozen-after-approval>

## Code Map

- `.github/workflows/mcp-e2e.yml` -- `check` has two lines run by `_kind-deploy.yml` as `bash -c "$CHECK"`, without `-e`, so a failure in the first line is masked today.
- `scripts/kind-up.sh` -- `EVAL_ARGS` carries optional `--set` flags (`EVAL_ENABLED`, `EMBEDDINGS_COMPUTE`); step 6 waits for api and mcp rollouts. Writes `$GITHUB_ENV` when set.
- `deploy/charts/ticketscope/files/stub-issuer.py` -- `/mint` issues only valid tokens; key is per pod.
- `deploy/charts/ticketscope/values-kind.yaml` -- already holds the stub issuer URL and `http://ticketscope.kind.internal/mcp` as audience, auth off. No change needed.
- `tests/kind.py` -- `gateway()`; home for shared kind helpers.
- `tests/mcp/test_search_tool.py`, `test_trace.py`, `test_unreachable_api.py`, `test_claude_desktop_replay.py` -- each builds its own headers for `/mcp`.
- `tests/mcp/test_auth.py` -- in-process refusal cases to mirror; do not change.
- `tests/unit/test_chart_stub_issuer_runs.py` -- runs the rendered stub against the real verifier.
- `tests/unit/test_dense_expanded.py` -- `_run_kind_up`, a stubbed-tool harness for `kind-up.sh`.
- `tests/unit/test_mcp_workflow.py` -- pins the workflow text.

## Tasks & Acceptance

**Execution:**
- [x] `deploy/charts/ticketscope/files/stub-issuer.py` -- let `/mint` query parameters override a claim; an empty value drops it; `exp` is an integer -- bad claims must carry a valid signature, or every case would fail on the signature
- [x] `tests/unit/test_chart_stub_issuer_runs.py` -- check each override is refused by the real verifier for its own reason (`expired`, `bad_issuer`, `bad_audience`, `invalid`)
- [x] `scripts/kind-up.sh` -- `MCP_AUTH=1` sets `mcp.auth.enabled` and `mcp.auth.stubIssuer.enabled` and waits for the stub rollout; default off
- [x] `tests/unit/test_mcp_workflow.py` -- cover the flag on and off with stubbed tools, and the new check order
- [x] `tests/kind.py` -- `mcp_auth_headers()`: empty unless `TICKETSCOPE_MCP_AUTH=1`, else a fresh bearer token from the stub
- [x] `tests/mcp/` four suites above -- add those headers to `/mcp` calls only; assertions unchanged
- [x] `tests/mcp/test_auth_kind.py` -- the matrix, tagged `ticketscope--e6-s5--AC-<n>`
- [x] `.github/workflows/mcp-e2e.yml` -- `set -euo pipefail`; off suite, `MCP_AUTH=1` kind-up, on suite, then unreachable-API last; a distinct JUnit file per run

**Acceptance Criteria:**
- AC-1 (R1): WHEN a call without a valid token reaches `/mcp` through the Gateway, the server shall refuse it with 401 and a challenge naming the metadata URL.
- AC-2 (R2): The metadata path shall be the only path that `mcp` answers without a token through the Gateway.
- AC-3 (R3): WHEN a stub-signed token is sent, both tools and the captured Claude Desktop requests shall answer as they do with auth off, and `/v1` and `/` shall need no token.
- AC-4 (R4): WHEN only chart values change, the same release shall switch from auth off to auth on, and the existing suite shall pass in both states.
- AC-5 (R3): WHEN any command in the check fails, the `mcp-e2e / deploy` job shall fail.

## Implementation Notes

- The auth-state test sits in `tests/mcp/test_auth_state.py`, because it runs in both phases and `test_auth_kind.py` runs only with auth on.
- Local checks passed (`scripts/check.sh`, the targeted pytest, Helm lint with auth on). The `-m kind` suites passed in `mcp-e2e / deploy` on PR #108 (run 51428745167, commit `4d80eb4`): 27 with auth off, 57 with auth on, and the unreachable-API case, none skipped.

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 3 findings — high 0, medium 2, low 1, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` The auth-off run records the on-only tests as skipped with their AC-1/2/3 tags, and `live_results.py` ranks any skip above a pass, so those criteria could never read `pass` from the mcp-e2e artifact — the off run no longer collects them; the auth-state test, which both runs need, gets its own file.
  - `[medium]` `[patch]` Three unit tests on stubs or loopback carry cluster-level AC-1 and AC-4 tags, so `ci.yml` would record both as passed without a cluster — tags removed; AC-5 stays, because its test runs the real check script.
  - `[low]` `[patch]` A changed stub script under an unchanged image tag does not roll the stub pod, so a local re-run mints with the old code — a checksum annotation on the pod template rolls it.

## Design Notes

- **One cluster, off then on.** Covers both states for about 4 extra minutes instead of a second 10-minute job, needs no `_kind-deploy.yml` input, and exercises the in-place switch. Clear `GITHUB_ENV` for the second `kind-up.sh` so it does not overwrite the fresh cluster's time in the runner-fit summary.
- **Reaching the stub.** Tests mint through the API server's service proxy: `kubectl get --raw /api/v1/namespaces/<ns>/services/ticketscope-stub-issuer:80/proxy/mint?exp=1`. No port-forward, and no route to the stub.
- **Client-made cases.** `alg: none`, malformed and unpublished-key tokens are built in the test. The known-`kid` case reads the `kid` from a minted token's header.
- **Repetition.** Header building repeats in four suites. Add one shared helper and leave the rest to 6.6.
- **CI cost.** Editing `kind-up.sh` matches the `eval` filter, so the PR also runs the eval job. No score input changes.

## Verification

**Commands:**
- `uv run pytest tests/unit/test_chart_auth.py tests/unit/test_chart_stub_issuer_runs.py tests/unit/test_mcp_workflow.py tests/unit/test_mcp_captured_pin.py tests/mcp -q` -- expected: pass
- `scripts/check.sh` -- expected: `check: all passed`, including the import contracts
- `gh pr checks` -- expected: `mcp-e2e / deploy` and `ci.yml` pass, and the job log shows both suites ran
- `git diff --exit-code origin/main -- src tests/mcp/captured tests/unit/test_mcp_captured_pin.py .github/workflows/_kind-deploy.yml` -- expected: no diff

**How to run them:**
- Run independent slow checks at the same time (for example the targeted pytest and `scripts/check.sh`'s separate parts), without dropping any check.
- `-m kind` tests need a cluster and run in CI on the PR. Do not create a cluster, and never run `kubectl` or `helm upgrade` against the current context.
- `gh pr checks` runs after review, once a PR exists. The implementer does not commit, push or open a PR.
