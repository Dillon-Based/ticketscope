---
title: 'The chart turns auth on by values, per environment'
type: 'feature'
ticket: '4'
created: '2026-11-30'
status: built
baseline_revision: d0cbd895819d02394714aca292f849b135fe9c74
route: 'oneshot'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 6.3's verifier is controlled by `TICKETSCOPE_MCP_AUTH_*` settings, but the ticketscope chart has no auth keys, so no environment can turn auth on by values, and the kind check has no issuer to validate against.

**Approach:** Add `mcp.auth.{enabled,issuer,audience}` to `values.yaml` (off), set the environment facts in `values-kind.yaml` and `values-eks.yaml`, pass them to the mcp Deployment as env, fail the render for auth on with an empty issuer or audience, and add an opt-in stub-issuer workload for kind. No Secret is added; the route table stays AD-14's.

</intent-contract>

## Implementation Notes

- The kind and EKS values each derive the audience from the release hostname. Kind uses HTTP and ships with auth off. EKS uses HTTPS, enables auth with the AuthKit issuer from the spike, and reuses the hostname that `scripts/eks-deploy.sh` already supplies.
- The chart tests enforce the environment key allowlists and catch changes to empty product defaults such as `mcp.hosts`. The charts CI job runs those checks and the rendered stub process tests.
- The opt-in stub requires auth on and an issuer URL that identifies the stub Service in the release namespace. The ConfigMap runs the self-contained `files/stub-issuer.py` from the app image. The tests compare its claims to the stub in `tests/mcp/` and run the chart script through the real token verifier.
- The MCP HTTPRoute includes AD-14's exact `/.well-known/oauth-protected-resource` match. The public EKS smoke checks the tokenless challenge and the metadata against the EKS chart values. The authenticated live tool call is part of the Claude Desktop session in story 6.7.

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 8 findings — high 0, medium 1, low 3, false 1, maybe-false 0 (3 more rows are test-quality `low`/`medium` noted below)
- findings:
  - `[medium]` `[patch]` chart stub-issuer can drift from `tests/mcp/stub_issuer.py` — added `test_the_chart_stub_issuer_serves_what_the_test_stub_and_the_verifier_use`; it caught a real gap (`sid` claim) now fixed in `files/stub-issuer.py`.
  - `[false]` `[reject]` route table "must not change" — the ticket's verify requires `/.well-known/oauth-protected-resource` to reach mcp and AD-14's fixed table lists it; the chart lacked it, so adding it is the table, not a change to it.
  - `[low]` `[reject]` kind values hard-code namespace and audience host — inert while auth is off; story 5 sets them with the kind check, and deriving them adds template complexity.
  - `[low]` `[reject]` stub renders without checking auth.enabled / on EKS by `--set` — harmless without auth, deliberate operator flag; committed environment files are guarded by the override test.
  - `[low]` `[patch]` weak "BEGIN" assertion — replaced with PRIVATE KEY / private_bytes checks.
  - `[low]` `[patch]` neither-set refusal assertion too loose — now asserts `mcp.auth.issuer is required`.
  - `[low]` `[reject]` AC keys not in ticket — the ticket has no numbered ACs; the `e6-s4` keys follow stories 6.2/6.3's convention.

### 2026-11-30 — Follow-up review pass

- verdicts: 8 findings — high 1, medium 5, low 2, false 0, maybe-false 0
- findings:
  - `[high]` `[patch]` The EKS smoke sent an unauthenticated tool call after the chart enabled auth. It now checks the expected 401 challenge and public metadata with the issuer from the EKS values, so the credential-free smoke can pass before the backup.
  - `[medium]` `[patch]` The opt-in flag could render the stub alongside an external issuer. The template now requires enabled auth and the release's internal stub Service URL, which the EKS and default renders do not use.
  - `[medium]` `[patch]` Kind advertised an HTTPS audience on its HTTP Gateway. The kind audience uses HTTP and resolves the configured hostname. EKS derives the HTTPS audience from its hostname in the environment values.
  - `[medium]` `[patch]` Helm accepted whitespace-only auth settings that the process refused. The render trims both settings before validation and rejects blank values.
  - `[medium]` `[patch]` The environment guard exempted empty product defaults. The guard now catches overrides such as `mcp.hosts`, and both environment files are checked against explicit allowlists.
  - `[medium]` `[patch]` The charts job did not run the auth tests. It now runs both auth modules with Helm installed and passes the required EKS backup values for lint.
  - `[low]` `[patch]` The subprocess test's wrong-audience token failed at the algorithm check. The test now passes the same valid RS256 token to a verifier configured for another audience and requires `bad_audience`.
  - `[low]` `[patch]` The automation notes used terminology that conflicts with the repository instructions. Their descriptions now refer to the test expansion.

### 2026-11-30 — Follow-up review pass 2

- verdicts: 4 findings — high 0, medium 1, low 3, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` The EKS smoke kept the `e5-s3--AC-1` tag though it no longer lists tools or calls one, so `live_results.py` would report that criterion passing falsely — removed the tag; the test keeps `e6-s4--AC-2`.
  - `[low]` `[reject]` carried: kind values hard-code the namespace in the issuer — inert while auth is off; rejected in the first pass, code unchanged.
  - `[low]` `[reject]` carried: stub flag renders nothing without a matching issuer — deliberate operator flag; a render failure adds a branch for a case nobody meets in everyday use.
  - `[low]` `[reject]` the stub process test binds 127.0.0.1 and not the Service URL — the Service port wiring is covered by the render-string check; a kind run in story 6.5 exercises it for real.

## Verification

- Run the `charts` job's Helm lint and chart render tests from `.github/workflows/ci.yml`.
- Run `uv run pytest tests/unit/test_backup_irsa.py tests/unit/test_env_up_workflow.py tests/mcp -q`.
- Run `scripts/check.sh` and confirm `check: all passed`.


## Auto Run Result

Status: built

- Summary: the ticketscope chart turns MCP auth on by values. `values.yaml` holds auth off; kind and EKS hold the environment facts; the mcp Deployment receives `TICKETSCOPE_MCP_AUTH_*`; the render refuses blank issuer or audience and environment overrides of product defaults; an opt-in stub issuer renders only for kind with auth on. No Secret is added and the route table is unchanged apart from AD-14's metadata path.
- Files changed: `deploy/charts/ticketscope/` (values, templates, `files/stub-issuer.py`), `.github/workflows/ci.yml` (auth tests in the charts job), `tests/unit/test_chart_auth.py`, `test_chart_stub_issuer_runs.py`, `test_chart_eks.py`, `tests/eks/test_public_smoke.py` (credential-free 401 and metadata smoke), `docs/runbooks/env-up.md`.
- Review this pass: 1 patch (medium; dropped the stale `e5-s3--AC-1` tag from the EKS smoke), 3 rejected lows with reasons in the triage log, 0 deferred.
- Verification: helm lint passed for the kind and EKS values; 106 chart tests, 114 focused backup, workflow and MCP tests, and `scripts/check.sh` (`check: all passed`) passed.
- Residual risks: the live HTTPS Gateway and the in-cluster kind stub are exercised in stories 6.7 and 6.5.
- Follow-up review recommended: false.
