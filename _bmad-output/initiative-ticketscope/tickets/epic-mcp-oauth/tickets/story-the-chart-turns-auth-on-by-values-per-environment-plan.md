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

Oneshot, implemented in the main session (the diff is mostly tests and a small stub). Decisions:
- `mcp.auth.audience` for EKS carries the hostname, so like `hostname` it is not committed: `scripts/eks-deploy.sh` sets it to `https://<hostname>/mcp`; `values-eks.yaml` holds `enabled: true` and the AuthKit issuer the spike recorded. An EKS render without the audience fails (required).
- "Refuses an environment file that overrides a product default" is the existing `_overrides` check in `tests/unit/test_chart_eks.py` (Helm cannot tell which file set a key). `mcp.auth.{enabled,issuer,audience}` are added to its allowed environment keys; `mcp.auth.stubIssuer.enabled` is not, so a file that sets it is flagged.
- Stub issuer: `templates/stub-issuer.yaml` (ConfigMap, Deployment, Service) renders only with `mcp.auth.stubIssuer.enabled=true` (set by the story-5 check with `--set`); it runs `files/stub-issuer.py` from the app image. Helm cannot read `tests/mcp/stub_issuer.py` outside the chart, so the chart carries a small self-contained server imitating the same claims.
- The mcp HTTPRoute lacked AD-14's `/.well-known/oauth-protected-resource` match; it now has it (Exact), so the fixed table holds on the public host (R2).
- `.github/workflows/ci.yml` EKS `helm lint` passes the audience; existing EKS render tests pass it too.
- Files: `deploy/charts/ticketscope/{values.yaml,values-kind.yaml,values-eks.yaml,templates/_helpers.tpl,templates/mcp.yaml,templates/stub-issuer.yaml,files/stub-issuer.py}`, `scripts/eks-deploy.sh`, `.github/workflows/ci.yml`, `tests/unit/test_chart_auth.py` (new), and audience args in `tests/unit/test_chart_{eks,backup}.py`, `tests/unit/test_backup_irsa.py`.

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

## Auto Run Result

Status: built

- Summary: mcp auth is turned on by chart values. `values.yaml` holds `mcp.auth` (off); `values-kind.yaml` and `values-eks.yaml` hold enabled, issuer, audience only (EKS: on, AuthKit issuer from the spike; the audience carries the hostname, so `scripts/eks-deploy.sh` sets it). The mcp Deployment gets `TICKETSCOPE_MCP_AUTH_*`; auth on with an empty issuer or audience fails the render; an opt-in, test-only stub-issuer workload renders only with `mcp.auth.stubIssuer.enabled`; no Secret is added; the mcp route now carries AD-14's well-known match.
- Files: see Implementation Notes.
- Review: 1 patch (stub drift guard, found a missing `sid` claim), 2 test-tightening patches, 3 rejected lows and 1 false with reasons in the triage log; none deferred.
- Follow-up review recommended: false (no high patched; one medium).
- Verification: `scripts/check.sh` passed (ruff, pyright, lint-imports, pytest, README table, terraform, actionlint, shellcheck); chart auth/EKS/backup/mcp tests pass; `helm lint` of both environments passes. Platform-chart render tests skip locally (dependencies not built); kind and charts CI jobs not run here.
- Residual risks: the kind stub workload is untested on a cluster until story 5; the `python` command in the app image is assumed on PATH; a live EKS deploy needs `--set mcp.auth.audience` from eks-deploy.sh, which was not exercised.
- Operator actions: none for this ticket.

## Verification

**Commands:**
- `uv run pytest tests/unit/test_chart_auth.py tests/unit/test_chart_eks.py tests/unit/test_chart_backup.py tests/unit/test_backup_irsa.py tests/unit/test_chart_mcp.py -q` -- expected: pass
- `scripts/check.sh` -- expected: `check: all passed`
- `helm lint deploy/charts/ticketscope -f deploy/charts/ticketscope/values-eks.yaml --set-string hostname=lint.example.test --set-string mcp.auth.audience=https://lint.example.test/mcp --set-string image.app.tag=lint --set-string image.postgres.tag=18-lint` -- expected: 0 charts failed
