---
title: 'Refactor sweep of the MCP auth work'
type: refactor
ticket: '6'
created: '2026-12-23'
status: built
baseline_revision: 606692ed575781a1a0610621748a7462c0907c47
route: 'full'
route_source: 'auto'
risk: 'low'
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** none (`covers` is empty); the ticket's verify protects R1, R2, R3, R4.

**Problem:** Stories 6.2 to 6.5 left the MCP tests with several copies of the same request headers, SSE parsing, in-process harness and cluster client. `KeyCache` keeps a parameter nobody passes, and the deferred-work ledger still lists four items that story 6.3 fixed.

**Approach:** Move the repeated test code into small helpers under `tests/mcp/`, remove the dead code in `auth.py`, and bring the ledger up to date. Cleanup only.

## Boundaries & Constraints

**Always:**
- Behaviour, the `/v1` contract, the span tree, refusals, log lines and startup errors stay the same.
- Every test keeps its name, parameters, `criterion` tags and assertions. The collected test ids are identical before and after.
- No token appears in a pytest failure message on kind (`_Hidden` in `tests/kind.py` still wraps it).
- `eval/baseline.json` stays byte-identical to the PR base.

**Never:**
- Edit `tests/mcp/captured/`, `tests/unit/test_mcp_captured_pin.py` or `tests/mcp/test_claude_desktop_replay.py`.
- Edit the chart, workflows, `scripts/`, or `tests/*.py` (the last matches the `eval` filter).
- Fix behaviour found on the way: it goes in the ledger. Live AuthKit work is 6.7.

</frozen-after-approval>

## Findings and decisions

| Finding (source) | Decision | Reason |
|---|---|---|
| `KeyCache`'s `clock` parameter has no caller; tests patch `_now` (code) | Include | Dead code |
| `_attempted_at = now` set again in `get`'s `except` (6.3 review) | Include | No effect: set just before the `try` |
| MCP headers, JSON-RPC envelope and SSE parsing repeated in up to 7 test files (6.5 Design Notes) | Include | Left to 6.6 by name |
| In-process app harness in 4 files, span exporter fixture in 2 (code) | Include | Same code each time |
| Cluster MCP client in 3 files; tunnel host, namespace and `_post` in 2 or more (6.5) | Include | Same code each time |
| `test_auth.py` spells out the same post about 50 times and the same clock setup 9 times (code) | Include | Hides what each test checks |
| Unsigned-token builder in `test_auth.py` and `test_auth_kind.py`; verifier setup twice in `test_chart_stub_issuer_runs.py` (code) | Include | Same code each time |
| Four 6.2 ledger items still open (ledger) | Include | Fixed by 6.3; mark them resolved, with the test that proves each |
| Verifier ignores a JWK's `key_ops` (6.3 review, deferred but not in the ledger) | Defer | Changes behaviour; add a ledger entry |
| Two stub issuers, chart and tests (6.4) | Reject | Helm cannot read `tests/`; a drift test covers them |
| Issuer and audience trimmed in both `_helpers.tpl` and `stub-issuer.yaml` (code) | Reject | Two short uses, and the edit would trigger a 45-minute eval |
| `build_app` takes `auth` and `key_client` separately (code) | Reject | Guarded and tested; a wrapper type adds more than it removes |
| The two tools' log blocks look alike (code) | Reject | Older than this epic, and the fields differ |
| Split the 1,000-line `test_auth.py` (code) | Reject | Moving tests would hide a changed assertion in the diff |
| Chart tests import private helpers from each other (code) | Reject | Older, repo-wide pattern |

## Code Map

- `src/ticketscope/mcp/auth.py:83-127` -- `KeyCache.__init__` and `get`. `_now` must still be looked up at call time, because tests patch `mcp_auth._now`. Keep the `_attempted_at` set before the `try` and the reset after a fill.
- `tests/mcp/test_auth.py` -- `_run`, `_rpc`, `_result`, `_bearer`, `_unsigned`, `exporter`, `_cached_then_failing`, `API_CALLS`.
- `tests/unit/test_mcp_server.py`, `test_mcp_trace.py`, `test_get_issue_by_key.py` -- in-process harness copies. `test_mcp_expanded.py` imports `HEADERS, _call, _result, _run` from the first.
- `tests/mcp/test_search_tool.py`, `test_trace.py`, `test_unreachable_api.py` -- `_client` copies, with timeouts of 30, 30 and 60 s; `test_trace.py` adds headers.
- `tests/unit/test_mcp_replica_check.py` -- patches `_mcp_pods`, `_pod_log`, `_search`, `eventually` and reads `TOOL` on `test_search_tool`: keep those names there.
- `tests/kind.py` -- reuse `gateway`, `bearer`, `mcp_auth_headers`; do not edit.

## Tasks & Acceptance

**Execution:**
- [x] `tests/mcp/protocol.py` (new) -- `MCP_HEADERS`, `rpc`, `tool_call`, `result` (the SSE `data:` line) -- one copy of the wire format
- [x] `tests/mcp/in_process.py` (new) -- run a scenario against an ASGI app with its lifespan; attach an in-memory span exporter -- one harness
- [x] `tests/mcp/cluster.py` (new) -- `NAMESPACE`, `TUNNEL_HOST`, `mcp_client(headers, timeout)`, `post` -- one way to reach `/mcp` on kind
- [x] `tests/mcp/stub_issuer.py` -- add `unsigned_token(claims, kid)` -- shared by both auth suites
- [x] `tests/mcp/test_auth.py` -- use the helpers; add a `clock` fixture and a post helper -- shorter scenarios
- [x] `tests/mcp/test_auth_kind.py`, `test_auth_state.py`, `test_search_tool.py`, `test_trace.py`, `test_unreachable_api.py` -- use the helpers
- [x] `tests/unit/test_mcp_server.py`, `test_mcp_expanded.py`, `test_mcp_trace.py`, `test_get_issue_by_key.py`, `test_chart_stub_issuer_runs.py` -- use the helpers
- [x] `src/ticketscope/mcp/auth.py` -- remove the `clock` parameter and the repeated assignment
- [x] `_bmad-output/initiative-ticketscope/deferred-work.md` -- add a `resolution:` line to the four 6.2 items; append the `key_ops` item

**Acceptance Criteria:**
- AC-1: The collected test ids, default and `-m kind`, shall be identical to the baseline's.
- AC-2: WHEN the PR runs, `ci.yml` and `mcp-e2e / deploy` (auth off, auth on, Claude Desktop replay) shall pass, and every import-linter contract shall hold.
- AC-3: The diff shall touch no file under **Never**, and `eval/baseline.json` shall match the PR base.
- AC-4: No changed path matches the `eval` filter, so the eval job shall report its filtered skip.

## Implementation Notes

- Call sites import the `protocol` module, not its names: many tests have a local `result`, which would shadow the helper inside their nested scenarios.
- `cluster.post` adds no token, so the tokenless checks stay tokenless; callers pass `mcp_auth_headers()`.
- No kind cluster was used. AC-2 and AC-4 are open until the PR runs.

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 1 finding — high 0, medium 0, low 1, false 0, maybe-false 0
- findings:
  - `[low]` `[patch]` `unsigned_token`'s docstring said PyJWT would not make an unsigned token with a `kid`; running `jwt.encode(claims, None, "none", {"kid": ...})` makes one — the false clause is removed. Applied directly, not by the implementer, because it only deletes a clause.

## Design Notes

- Helpers live in `tests/mcp/`, not `tests/`: `tests/*.py` matches the `eval` filter, and a cleanup should not cost a 45-minute run.
- Different timeouts and expected bodies stay at the call site. A helper takes what differs as an argument and has no assertion of its own, except those the copies already share.

## Verification

**Commands:**
- `uv run pytest --collect-only -q` and `uv run pytest -m kind --collect-only -q`, before and after -- expected: the same ids
- `uv run pytest tests/mcp tests/unit/test_mcp_*.py tests/unit/test_get_issue_by_key.py tests/unit/test_chart_auth.py tests/unit/test_chart_stub_issuer_runs.py -q` -- expected: pass, none skipped
- `scripts/check.sh` -- expected: `check: all passed`
- `git diff --exit-code origin/main -- eval deploy scripts .github tests/kind.py tests/mcp/captured tests/mcp/test_claude_desktop_replay.py tests/unit/test_mcp_captured_pin.py` -- expected: no diff
- `gh pr checks` -- expected: `mcp-e2e / deploy` passes and the eval job is skipped
