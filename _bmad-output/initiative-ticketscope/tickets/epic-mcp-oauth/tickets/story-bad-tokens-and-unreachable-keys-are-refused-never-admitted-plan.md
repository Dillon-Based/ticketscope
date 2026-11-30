---
title: 'Bad tokens and unreachable keys are refused, never admitted'
type: 'feature'
ticket: '3'
created: '2026-11-30'
status: done
baseline_revision: 271a3f8684d7dfb6a4b6fdd434e085b42d47a4e0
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
- Stale-key bound: a cached key is fresh for `KEY_LIFETIME_SECONDS` (600 s) after the last good fetch. Past that, while a refresh fails, is in flight, or is in the retry cooldown, the cached key may still admit otherwise valid tokens for at most `STALE_GRACE_SECONDS` = 300 s (one access-token lifetime), i.e. 900 s after the last good fetch. Beyond 900 s the call is refused (503), never admitted, in all three states. Token expiry checks are unchanged. A failed refresh is remembered: during the cooldown after one, an uncached `kid` gets 503, not 401 `invalid_token`.
- Startup: the configured issuer's host and port are validated at startup; a missing host or a non-numeric or out-of-range port exits the process with an error rather than starting.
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
| Stale within grace | cached key, clock 601–900 s after last good fetch, issuer failing (also mid-refresh and in cooldown) | 200 (6.2 outage test at +601 s stays green) | n/a |
| Stale past grace | same, clock > 900 s after last good fetch | 503 in all three states | never admitted |
| Uncached kid in cooldown after failed refresh | unknown `kid`, within 30 s of a failed fetch | 503 (not 401) | never admitted |
| Bad issuer config | issuer with no host, or a non-numeric port | process exits at startup | n/a |
| Fetch timeout | slow discovery then slow JWKS | the two hops share one `FETCH_TIMEOUT_SECONDS` budget; a test proves the total, not each hop, is bounded | 503 |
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
- AC-6: Given a cached key and a failing issuer, when the clock is within 900 s of the last good fetch the call is admitted, and beyond 900 s it is 503, including while a refresh is in flight and during the cooldown; an uncached `kid` in the cooldown after a failure is 503 (R1).
- AC-7: Given a malformed issuer host or port, when the server starts, then it exits with an error; and a test shows discovery and JWKS share one timeout budget.
- AC-5: Given the change, when `scripts/check.sh` and the existing mcp tests run, then they pass (R3).

## Implementation Notes

Route full; implemented by a subagent, patched after review. Files: `src/ticketscope/mcp/auth.py`, `tests/mcp/stub_issuer.py`, `tests/mcp/test_auth.py`.

## Plan Change Log

- 2026-11-30 — Intent gap resolved (human decision): a cached key past `KEY_LIFETIME_SECONDS` (600 s) may admit otherwise valid tokens for at most `STALE_GRACE_SECONDS` (300 s) while a refresh fails, is in flight, or is in cooldown; beyond 900 s after the last good fetch the call is 503. The 6.2 outage test at +601 s stays green. The earlier unbounded-stale patch is not restored; re-drive from scratch.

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

### 2026-11-30 — Follow-up review pass

- verdicts: 26 findings — high 1, medium 12, low 11, false 2, maybe-false 0
- findings:
  - `[medium]` `[patch]` Blind — An RSA private entry can reach signature verification. PyJWT returns a private-key object whose interface lacks the verify method used here. Filter private entries from the public JWKS.
  - `[low]` `[patch]` Blind — The parser refuses valid bearer credentials with multiple separator spaces. The current split leaves a space in the token. See [RFC 6750 §2.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1).
  - `[medium]` `[defer]` Blind — A failed refresh of a fresh cache returns 503 for an unknown key, then 401 for the same key during cooldown. The same branching existed before this ticket. The ledger remains under orchestrator control.
  - `[medium]` `[patch]` Blind — The refusal matrix observes HTTP responses without counting downstream calls. The fake API would accept a call whose result the middleware discarded.
  - `[medium]` `[patch]` Blind — The rate-limit test mints from the same stranger key each time. A per-key cooldown would pass despite extra requests for distinct unknown keys.
  - `[medium]` `[patch]` Blind — The telemetry test serializes a subset of each span. A credential in status, an event name or a link would escape its checks.
  - `[low]` `[patch]` Blind — The reason-code test compares records from every captured logger. An unrelated INFO message can break that assertion.
  - `[low]` `[reject]` Blind — Carried. The local verification commands omit hosted workflow outcomes. The hand-back records that limitation. Editing the plan criterion cannot supply a workflow result.
  - `[medium]` `[patch]` Edge — Private JWK entries can parse successfully and then raise AttributeError at verification. This shares the public-key filtering defect above.
  - `[medium]` `[defer]` Edge — The verifier accepts keys whose issuer-designated operations exclude verification. The baseline also ignores key_ops. The prior review separately rejected excluding a key solely for its alg metadata.
  - `[false]` `[reject]` Edge — Both HTTP implementations in the configured Uvicorn server lowercase field names when constructing an ASGI scope. The claimed mixed-case duplicate cannot reach this middleware through that server.
  - `[low]` `[patch]` Edge — Multiple ASCII spaces after the scheme leave a leading space in the credential. This shares the bearer-separator issue above.
  - `[medium]` `[patch]` Edge — The trace scan omits link attributes, status and event names. The exporter receives all three.
  - `[false]` `[reject]` Edge — The application JSON log formatter explicitly selects its output fields. Arbitrary LogRecord extras do not reach its log lines.
  - `[low]` `[patch]` Edge — The unfiltered reason-code assertion also compares records emitted by other loggers under suite-wide INFO capture.
  - `[medium]` `[patch]` Edge — An empty refusal response alone cannot demonstrate that the tool stayed idle. The current fixture does not count calls.
  - `[low]` `[reject]` Edge — Carried. The stub's extra_entries hook appends, so one test clears its private key store. This affects test hygiene and the all-invalid test exercises the intended response.
  - `[medium]` `[patch]` Gap — Distinct unknown IDs never appear within one interval in the fetch-count test. Only the JWT identifier varies.
  - `[low]` `[patch]` Gap — Mixed JWKS fixtures put the good entry first. A scanner stopping at its first malformed entry would pass.
  - `[low]` `[patch]` Gap — All usable test keys set use to sig. The tests would miss a regression rejecting a valid public key with use omitted.
  - `[medium]` `[patch]` Gap — The in-memory exporter exposes complete spans but the leak test scans only selected fields.
  - `[low]` `[patch]` Gap — The KeyCache docstring promises a minimum interval between all fetches. The immediate refetch following a fill is an intentional exception.
  - `[high]` `[intent_gap]` Intent — A ten-minute refresh deadline and a ten-minute limit on using a key lead to different admission decisions. The retained outage test advances past the lifetime, observes a failed refresh and requires HTTP 200. Ticket 6.3 requires bounded caching and refusal when keys cannot be fetched. See the saved patch and decision below.
  - `[medium]` `[patch]` Intent — The HTTP tests exercise real MCP calls, but their negative assertions do not observe whether a downstream tool ran.
  - `[low]` `[reject]` Intent — Carried. The readiness test checks the configured /healthz handler and counts issuer requests. A cluster Ready condition is a separate observation.
  - `[low]` `[reject]` Intent — Carried. Neither named GitHub workflow has a result for this local tree. Local pytest and static checks provide narrower evidence.

Build-auto halted at the intent gap before applying lower-priority routes. The saved patch includes the implementation already on the story branch and the test changes present at dispatch. This review made no code edits to revert.

### 2026-11-30 — Re-drive review pass

- verdicts: 28 findings — high 0, medium 1, low 18, false 9, maybe-false 0
- findings:
  - `[medium]` `[patch]` Gap/Blind — no test covers issuer recovery after a failed refresh, so dropping `_failed = False` would pass — fixed: `test_an_uncached_kid_is_401_again_once_the_issuer_recovers` added (AC-6).
  - `[false]` `[reject]` Blind/Gap/Intent — 503 for an uncached kid in the cooldown of a fresh cache, 503 instead of 401/keys-unreachable status, and 200 inside the grace vs "refused": all specified by the human-decided stale-bound rule in the contract.
  - `[false]` `[reject]` Blind/Edge/Gap — shared-timeout production change and `stub_issuer.py` hooks "missing from the diff": both exist at baseline (`_fetch` uses `asyncio.timeout`; stub has `extra_entries`, `requests`, `current_kid`).
  - `[false]` `[reject]` Blind — cached kid past grace during an in-flight fetch raises at once: the contract says beyond 900 s is 503 in all three states, including in flight.
  - `[false]` `[reject]` Blind/Intent — redundant `_attempted_at = now` in the except branch (no effect, cosmetic); extra scope (private-key filter, space tolerance, host/port check) sits under "hardens the verifier" and the contract.
  - `[low]` `[reject]` Edge — cancelled fetch leaves the cooldown armed: the same ordering exists at baseline and the effect is one rotated kid seeing 401 for 30 s; the fix adds a guard.
  - `[low]` `[reject]` Edge/Blind — `urlsplit` raising on `https://[::1`, port 0, userinfo, IPv6 and uppercase-scheme cases: the process still exits with an error; no reachable harm shown.
  - `[low]` `[reject]` Blind/Edge — exact-900 s boundary unpinned; `<` matches the freshness check and the contract's "beyond 900 s".
  - `[low]` `[reject]` Blind/Edge — tab separator, bare `Bearer`, and skipped-entry logging: carried from earlier pass, still 401 with a challenge and no admission.
  - `[low]` `[reject]` Blind/Edge/Intent — untagged extra tests, module-global `API_CALLS`, unawaited cancel and unclosed client, wall-clock timeout test margin, `hasattr` vs `isinstance`, `noqa` expression, and a test name covering two behaviours: test hygiene with no failure shown.
  - `[low]` `[reject]` Intent — expectations at the deployed surface (readiness probe, workflows) are not run here: carried; `/healthz` makes no issuer call and is tested in-process.

### 2026-11-30 — Thorough follow-up review

- verdicts: 23 findings — high 4, medium 11, low 6, false 2, maybe-false 0
- findings:
  - `[high]` `[patch]` Blind — A refresh that fails after the grace cutoff could still admit the call. The fallback now reads the clock after the fetch fails. The HTTP regression checks 503 and downstream calls.
  - `[medium]` `[patch]` Blind — A slow successful fetch consumed part of the key lifetime. The cache now timestamps the fill at completion and the HTTP regression verifies the full grace window.
  - `[low]` `[reject]` Blind — Carried. The cache expires at the 900-second boundary, consistent with its strict freshness check and the 900-second upper bound.
  - `[medium]` `[patch]` Blind — A hostname with spaces passed startup. URL validation now checks the decoded hostname for whitespace, and the startup test covers it.
  - `[medium]` `[patch]` Blind — The shared-budget test could pass without attempting JWKS. It now records both hop attempts and checks that only discovery completed.
  - `[medium]` `[patch]` Blind — Two 503 responses alone could conceal an extra fetch in cooldown. The outage tests now require one discovery attempt after the initial fill.
  - `[medium]` `[patch]` Blind — The malformed-header test established the challenge only. It now checks the empty body and zero downstream API calls.
  - `[low]` `[patch]` Blind — Private-JWKS, omitted-`use` and extra-space cases lacked criterion markers. They now contribute evidence for the corresponding refusal and valid-token criteria.
  - `[low]` `[reject]` Blind — The automation summaries record earlier runs, including their then-current counts. This review records the current suite and evidence below.
  - `[high]` `[patch]` Verification gap — Neither the fixed-clock nor the concurrent-refresh case observed the initiating request across expiry. The new test advances the issuer clock during the failed refresh and checks that the request receives 503 before reaching the API.
  - `[medium]` `[patch]` Verification gap — A test now delays a successful JWKS response and exercises grace measured from that fill.
  - `[medium]` `[patch]` Verification gap — The private-JWK test previously used a key parsed before the private entry. It now signs the admitted request with a key whose public entry follows the private entry.
  - `[false]` `[reject]` Intent — The strict-outage reading of the original ticket leaves a choice for cached keys. The recorded human decision settles it with the 600-second lifetime and 300-second grace.
  - `[high]` `[patch]` Intent — A failure occurring after the cutoff could admit a call in violation of the decided grace rule. The fallback clock and HTTP regression now enforce the rule.
  - `[false]` `[reject]` Intent — The test observes downstream API calls as a proxy for tool runs. Both tool handlers call the API on entry for the valid arguments used by the refusal checks. The issuer-down assertion now observes downstream calls as well.
  - `[low]` `[reject]` Intent — Carried. `/healthz` is the configured readiness endpoint and its issuer independence is verified in process. Kubernetes Ready and the two named hosted workflows require separate execution.
  - `[high]` `[patch]` Edge — A failed refresh crossing the grace limit used its starting timestamp. The fallback now checks the time of failure.
  - `[medium]` `[patch]` Edge — A delayed successful fill could expire prematurely. `_filled_at` now records completion.
  - `[low]` `[reject]` Edge — Carried. Cancellation can leave the refetch cooldown armed for 30 seconds, as it did at baseline. The prior pass rejected the extra cancellation handling for this edge case.
  - `[medium]` `[defer]` Edge — Carried. The verifier ignores issuer-supplied `key_ops`, as it did at baseline and as recorded in the earlier follow-up. This is the same finding.
  - `[low]` `[reject]` Edge — Carried. The cache uses an exclusive upper bound at 900 seconds and applies it in each cache state.
  - `[medium]` `[patch]` Edge — Startup accepted an invalid IPv4 literal that the fetch client rejected. Startup now uses the same client's URL parser and the regression exercises the startup entry point.
  - `[medium]` `[patch]` Edge — Completion-only request records missed an early JWKS failure. The test now checks entry into the JWKS hop.

## Design Notes

Stale bound: the 900 s limit is measured from the last good fetch (not from the last attempt), and applies identically to a failed refresh, a refresh in flight and the retry cooldown. Past it, a cached key is treated as absent: 503, never admitted.

Rate limit: `_attempted_at` is set when a fetch fails and when a fetch is an unknown-kid refetch (cache fresh, `kid` absent); an initial or post-expiry fill leaves it unset, so one unknown-kid refetch can follow a fill at once, and the next waits the window.

## Verification

**Commands:**
- `uv run pytest tests/mcp/test_auth.py tests/unit/test_mcp_server.py tests/unit/test_mcp_expanded.py tests/unit/test_mcp_trace.py -q` -- expected: all pass
- `uv run lint-imports` -- expected: all contracts kept
- `uv run pyright` and `uv run ruff check . && uv run ruff format --check .` -- expected: clean
- `scripts/check.sh` -- expected: passes

## Auto Run Result

Status: built

MCP rejects invalid bearer tokens, fetches rotated signing keys within the retry rules, and keeps `/healthz` independent of the issuer. The follow-up measures the 900-second limit from the successful JWKS fetch and checks cached-key age again when a refresh fails. An issuer timeout crossing the limit returns 503 without reaching the tool.

**Files changed**

- `src/ticketscope/mcp/auth.py` records successful fill completion and checks the stale cutoff at failure time.
- `src/ticketscope/mcp/main.py` uses the fetch client's URL parser to reject unusable issuer hosts at startup and validates the port range.
- `tests/mcp/test_auth.py` covers both timing regressions, malformed startup hosts, both hops in the timeout budget, cooldown request counts, malformed-token refusal before dispatch, and a usable JWKS entry after a private entry.
- This plan records the review and final evidence. The commit also preserves the three automation reports already present at dispatch.

**Review**

The four lenses reported 23 findings. Seven distinct fixes landed, graded one high, five medium, and one low. The prior `key_ops` finding carried forward with zero new deferrals.

- The two exact-boundary claims carry the prior verdict because the cache treats 900 seconds as its exclusive upper bound.
- The automation reports describe earlier runs. The commands below establish the current evidence.
- Cancellation during refresh carries the prior verdict because the same short cooldown behavior existed at baseline.
- The recorded human decision settles the original ticket's ambiguity about stale keys during an issuer outage.
- The downstream API is the first external call made by either tool for the tested inputs, so the observed absence of calls establishes refusal before tool use.
- The test reaches the configured `/healthz` endpoint, and the Helm template uses that endpoint for readiness. A Kubernetes Ready condition and hosted workflow results require separate observations.

**Follow-up review recommended** `false`. The high finding was verified at the `/mcp` HTTP boundary with a controlled clock and with a real issuer timeout over loopback.

**Verification**

- The targeted MCP pytest command passed all 143 tests. The four new timing and hostname cases failed before the fixes and passed afterward.
- `scripts/check.sh` passed. Pytest reported 1,770 passed, 32 skipped and 85 deselected. Ruff, pyright, the 10 import contracts, Terraform validation and offline plan checks, actionlint, and shellcheck passed.
- The ticketscope chart passed Helm lint for kind and EKS values. A loopback issuer timeout across the stale cutoff returned 503, left the tool idle, and allowed `/healthz` to return 200.

**Pending evidence**

Kubernetes Ready and hosted `mcp-e2e.yml` and `ci.yml` results are unverified. The local Docker daemon was unavailable and this commit is local.
