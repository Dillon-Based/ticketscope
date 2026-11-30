---
title: 'Bad tokens and unreachable keys are refused, never admitted'
type: 'feature'
ticket: '3'
created: '2026-11-30'
status: built
baseline_revision: 'b2550c6aaabf5e8d1eb92a9885b42dc17827eda2'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'thorough'
review_source: 'pinned'
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 6.2's verifier admits the right tokens, but four gaps are left for this story: a key rotated in just after a cache fill is refused for up to 30 s; one bad JWKS entry fails the whole fetch; the discovery document and `jwks_uri` are trusted unchecked; and non-bearer or duplicated Authorization headers do not follow RFC 6750. Nothing yet proves that logs and spans never carry a token, header or key, or that an unreachable issuer leaves the readiness probe passing.

**Approach:** Tighten `KeyCache` and the header parsing in `ticketscope.mcp.auth`, and add tests that pin each refusal case, the rotation rule, the issuer-down behaviour and the no-leak rule. Server code and tests only.

## Boundaries & Constraints

**Always:**
- Every refusal case in the ticket (malformed, unknown signer, expired, wrong issuer, wrong audience, `none`/unsigned, no expiry) is 401 with `WWW-Authenticate` and never reaches a tool. The body stays empty.
- An unknown `kid` triggers at most one refetch per `MIN_REFETCH_SECONDS`; the first one after a fill is allowed at once, so a rotation needs no wait and no restart. Failed fetches still consume the window.
- Keys that cannot be fetched and are not cached: the call is refused (503), never admitted. `/healthz` never calls the issuer.
- The discovery `issuer` must equal the configured issuer (trailing slash ignored); `jwks_uri` must be https when the configured issuer is https (http stays allowed for the kind stub). A mismatch is "keys unavailable".
- A JWKS entry that fails to parse, is not RSA, or has `use` other than `sig` is skipped; the rest are kept. A document with no usable key is "keys unavailable".
- RFC 6750: no header or a non-Bearer scheme gets a bare challenge (401, no `error=`); two Authorization headers get 400 `error="invalid_request"`; a Bearer header with a bad token stays 401 `error="invalid_token"`.
- Auth off stays byte-identical. No scope check.

**Never:** logging, or putting on a span, a token, an Authorization header or key material; touching the chart, values, `ci.yml`, `mcp-e2e.yml`, or the epic and ticket files; new dependencies; `tickets.py mark`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Rotation | token with a new `kid` right after a fill | one refetch, 200 | n/a |
| Unknown kid stream | many unknown `kid`s | at most one refetch per 30 s, rest 401 | n/a |
| Issuer down | no cached keys; tokenless call and token-bearing call | 401 (no token) and 503; `/healthz` 200 | never admitted |
| Bad JWKS entry | one malformed or `use: enc` entry beside a good key | good key still verifies | entry skipped |
| Discovery mismatch | discovery `issuer` differs, or `jwks_uri` is http under an https issuer | 503 | not fetched |
| Non-Bearer | `Basic x`, `abc` | 401, bare challenge | n/a |
| Two headers | two Authorization headers | 400 `invalid_request` | n/a |
| Leak check | one refused and one admitted call | logs and spans hold no token, header or key | n/a |

</intent-contract>

## Code Map

- `src/ticketscope/mcp/auth.py` -- `KeyCache.get/_fetch` (rate limit, JWKS parse), `_bearer`, `AuthMiddleware.__call__/_reply`.
- `tests/mcp/stub_issuer.py` -- add hooks to serve a custom discovery or JWKS document and to rotate; `handle` is the one entry.
- `tests/mcp/test_auth.py` -- existing cases; `test_a_new_key_inside_the_refetch_interval_is_refused_not_refetched`, `test_a_malformed_or_non_bearer_header_is_401_invalid_token` and `test_two_authorization_headers_are_401_invalid_token` pin the old behaviour and change.
- `src/ticketscope/mcp/server.py` -- `/healthz` route; `mcp-e2e.yml`, `ci.yml` -- unchanged.
- `_bmad-output/initiative-ticketscope/deferred-work.md` -- the four 6.2 entries for story 6.3 are resolved by this work; the orchestrator closes them, do not edit.

## Tasks & Acceptance

**Execution:**
- [x] `src/ticketscope/mcp/auth.py` -- exempt the first unknown-kid refetch after a fill from the window; check discovery `issuer` and `jwks_uri` scheme; skip bad or non-sig entries and fail on none; RFC 6750 header handling -- the hardening
- [x] `tests/mcp/stub_issuer.py` -- let a test replace the discovery document and the JWKS entries -- needed for the new cases
- [x] `tests/mcp/test_auth.py` -- update the three pinned tests; add every matrix row; add leak tests that capture logs (all loggers, DEBUG) and spans (in-memory exporter) for a refused and an admitted call; tag `criterion` ids `ticketscope--e6-s3--AC-1..AC-4` -- the ticket's verify

**Acceptance Criteria:**
- AC-1: Given auth on, when a malformed, wrong-signer, expired, wrong-issuer, wrong-audience, `none`-alg or no-expiry token is sent, then the response is 401 with `WWW-Authenticate`, an empty body, and no tool runs (R1).
- AC-2: Given a stub key rotation, when a token names the new `kid`, then one refetch admits it with no restart, and repeated unknown `kid`s refetch at most once per interval (R1).
- AC-3: Given the stub issuer is stopped, when a tokenless call and a token-bearing call are made, then both are refused, and `/healthz` still answers 200 (R1).
- AC-4: Given a refused and an admitted call, when logs and spans are captured, then none contains the token, the Authorization header or key material (R1).
- AC-5: Given the change, when `scripts/check.sh` and the existing mcp tests run, then they pass (R3).

## Implementation Notes

Route full; implemented by a subagent, patched after review. Files: `src/ticketscope/mcp/auth.py`, `tests/mcp/stub_issuer.py`, `tests/mcp/test_auth.py`.

## Plan Change Log

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 33 findings — high 0, medium 2, low 10, false 3, maybe-false 0 (rows grouped by lens)
- findings:
  - `[medium]` `[patch]` Blind/Edge/Gap: leak test never asserted a span was captured — assertion added; it passes, so the app emits a span in-process.
  - `[medium]` `[patch]` Gap: rotation right after an expired-cache refill untested — test added (AC-2).
  - `[low]` `[patch]` Blind/Edge: stub `discovery or {...}` hides an empty override — `is not None`.
  - `[low]` `[reject]` Blind/Edge: `jwks_uri` host not compared with the issuer — the configured issuer is the trust root; scheme check is what the deferred item asked for.
  - `[false]` `[reject]` Blind: trailing-slash configured issuer breaks the issuer comparison — `KeyCache.__init__` strips it, and a test covers it.
  - `[low]` `[reject]` Blind/Edge: skipped JWKS entries and 503 reasons not logged — operator nicety; adds branches, no reachable harm.
  - `[low]` `[reject]` Blind/Edge: duplicate `kid` and non-RS256 `alg` entries — verify pins RS256 and the issuer is trusted.
  - `[low]` `[reject]` Edge: bare `Bearer` and tab-separated scheme give invalid_token / bare challenge — still 401 with a challenge, no admission.
  - `[low]` `[reject]` Edge/Blind: 503 rather than 401 for an unknown kid when a refetch fails — matches "keys cannot be fetched is refused", never admitted.
  - `[low]` `[reject]` Blind/Edge/Intent: two fetches at each expiry, free refetch after a fill — the specified rotation rule; still one refetch per interval for unknown kids.
  - `[low]` `[reject]` Blind: exporter fixture leaves a processor on the global provider; secrets list omits `e`/payload; criterion tags on extra tests; private `_keys` access in a test — test hygiene, no failure shown.
  - `[low]` `[reject]` Blind: plan checkboxes and empty sections — filled by this finalisation.
  - `[low]` `[reject]` Intent: `mcp-e2e.yml`/`ci.yml` not run by `check.sh` — not touched; the kind job needs a cluster.
  - `[low]` `[reject]` Intent: only an expired token in the leak test, in-process readiness check — probe is `/healthz`, which makes no issuer call.

## Design Notes

Rate limit: `_attempted_at` is set when a fetch fails and when a fetch is an unknown-kid refetch (cache fresh, `kid` absent); an initial or post-expiry fill leaves it unset, so one unknown-kid refetch can follow a fill at once, and the next waits the window.

## Verification

**Commands:**
- `uv run pytest tests/mcp/test_auth.py tests/unit/test_mcp_server.py tests/unit/test_mcp_expanded.py tests/unit/test_mcp_trace.py -q` -- expected: all pass
- `uv run lint-imports` -- expected: all contracts kept
- `uv run pyright` and `uv run ruff check . && uv run ruff format --check .` -- expected: clean
- `scripts/check.sh` -- expected: passes

## Auto Run Result

Status: built

**Summary:** `KeyCache` and the header parsing in `ticketscope.mcp.auth` are hardened. A key rotated in just after a fill is admitted by one refetch. The discovery `issuer` and an https `jwks_uri` are checked. Bad or non-signing JWKS entries are skipped. Non-Bearer headers get a bare 401 and two Authorization headers get 400.

**Files changed**
- `src/ticketscope/mcp/auth.py`: rotation window, discovery checks, `_usable_keys`, RFC 6750 refusals.
- `tests/mcp/stub_issuer.py`: discovery and extra-entry hooks.
- `tests/mcp/test_auth.py`: updated and new tests, including a leak test over logs and spans, tagged `ticketscope--e6-s3--AC-1..4`.

**Review:** 4 lenses. Patches applied: 3 (2 medium, 1 low). Deferred: none. Rejected: see the Review Triage Log for each reason.

**Follow-up review recommended:** false. No high was patched, and the two mediums were test gaps.

**Verification:** the four-file pytest command gives 123 passed. `scripts/check.sh` prints "check: all passed".

**Residual risks:** `-m kind` tests and `mcp-e2e.yml` were not run. The four 6.2 deferred entries for this story are resolved by this work; the orchestrator closes them. A first fetch failure still gives up to 30 s of 503.
