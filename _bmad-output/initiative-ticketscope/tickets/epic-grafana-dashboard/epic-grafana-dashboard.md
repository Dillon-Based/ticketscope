---
type: epic
title: "One Grafana dashboard shows the service's telemetry"
parent: initiative-ticketscope
covers: [R9]
sources: []
companions: []
after: []
refined: true
risk: medium
---

# One Grafana dashboard shows the service's telemetry

## Description

One Grafana dashboard is provisioned by the platform release on epic 5's live environment. It shows:

- request rate
- retrieval latency for each of epic 3's modes
- epic 4's MCP tool calls
- errors

Its metrics come from the spans that epics 1, 3 and 4 emit, through the collector's spanmetrics connector into Prometheus, which this epic adds.

## Outcome

An operator sees ticketscope's health and retrieval latency by mode at a glance on the live environment (initiative R9).

## Requirements

- R1 (parent R9): WHEN an operator opens the dashboard, the dashboard shall show the rate of requests served by `ticketscope-api` and `ticketscope-mcp`, one series per service.
- R2 (parent R9): WHEN searches have run in keyword, dense and hybrid mode, the dashboard shall show the p95 retrieval latency of each mode as its own series.
- R3 (parent R9): WHEN MCP tools have been called, the dashboard shall show the rate of tool calls, one series per tool.
- R4 (parent R9): IF a served request or a tool call ends with span status `ERROR`, THEN the dashboard shall count it in an error-rate panel, one series per service.
- R5 (parent R9): WHEN the `platform` release is installed on kind or EKS, Grafana shall hold the dashboard with no manual import.
- R6 (parent R9): The dashboard shall derive every panel from AD-10 spans, with `ticketscope-jobs` spans excluded.
- R7 (parent R9): The `platform` release shall expose neither Prometheus nor Grafana outside the cluster.
- R8 (parent R9; initiative R10): WHEN `env-up` runs with Prometheus included, the environment shall pass its smoke check in under 30 minutes on the existing node group.

## Constraints

- **Pipeline:** the collector's `spanmetrics` connector feeds Prometheus. Its dimensions are the six AD-11 names, and no other attribute becomes a label (AD-11).
- **Apps:** the apps emit traces and JSON logs only; this epic adds no metric to application code (AD-11).
- **Release:** Prometheus and the dashboard ship in the `platform` release, installed by the workflow with Helm (AD-13, AD-23).
- **Values:** their defaults live in `values.yaml`; environment files hold environment facts only (AD-25).
- **Cost:** the node group stays at two `t4g.medium` (epic-eks-environment Notes, 2026-11-12).

## Done when

- The dashboard is provisioned by the platform release, with no manual import (R9).
- On the live environment it shows request rate, latency per retrieval mode, MCP tool calls and errors. Every panel is derived from spans, and job spans are excluded (R9).
- Delivered on the cluster, with an integrated check passing in CI.

## Boundaries

- This is the first epic on the brief's cut list. Only one dashboard is in scope. Tempo and Grafana themselves ship in epic-search-baseline, so a cut keeps trace viewing.
- Out: hand-written application metrics; the apps emit traces only.
- Out: refused sign-ins. The auth check answers before any span opens, so no span-derived panel can count them; they stay in the `mcp` logs.
- Out: alerts, a second dashboard and metrics that outlive the environment.

## References

- parent — _bmad-output/initiative-ticketscope/initiative-ticketscope.md, section Requirements (R9)
- architecture spine — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, AD-1–AD-3, AD-10, AD-11, AD-13, AD-14, AD-23, AD-25

## Notes

- Waits on epic-hybrid-retrieval because: latency by mode needs all three modes.
- Waits on epic-mcp-server because: it needs the MCP tool-call spans.
- Waits on epic-eks-environment because: it needs the live environment and its values file.
- Waits on epic-mcp-oauth because: both edit the EKS values file, and this order follows the cut order, so a cut drops this epic first.
- Decision: Adopted the architecture spine. Metrics come from spanmetrics into Prometheus, and the reason for the wait on epic-mcp-oauth was restated now that ingress is a fixed route table (user, 2026-11-05).
- Decision: latency is shown as p95, the measure the README results table already uses (user, 2026-12-23).
- Decision: "errors" means span status `ERROR`. A request refused as invalid (4xx) is not counted as a server error (user, 2026-12-23).
- Decision: metrics are kept for the environment's life only, with no persistent volume, as Tempo's traces are (user, 2026-12-23).
- Decision: AD-10's span and attribute names stay as they are. The spine asks for the GenAI naming drift to be revisited by this epic; none of the six AD-11 dimensions depends on the drifted `gen_ai.retrieval.top_k`, so a rename is left out (user, 2026-12-23).
- Decision: two stories. The first proves the new pipeline end to end on kind with two panels; the second completes the dashboard and shows it live, with no separate setup, sweep or go-live story (user, 2026-12-23).
- Decision: the wait on epic-mcp-oauth is pinned to story 6.5, the kind check with auth on. It settles the values and gives CI a token for tool calls. The live sign-in (6.7) is not a prerequisite (user, 2026-12-23).
- Decision: story 2's live look shares one EKS window with story 6.7 and the failure drill, before the node loss (user, 2026-12-23).
- Decision: the latency panel must keep 118 ms and 135 ms apart, the recorded overall p95 of dense and hybrid, so the histogram buckets are set explicitly (user, 2026-12-23; epic 7 test design C-1).
- Decision: the collector flushes metrics every 15 s and Prometheus scrapes every 10 s. A scrape slower than the flush can miss a first error (user, 2026-12-23; epic 7 test design C-2).
- Decision: one failure counts as exactly one error. The request and error panels count SERVER spans only (user, 2026-12-23; epic 7 test design C-3).
- Decision: a call to a tool that does not exist shows as its own series, because it is a real failed call. The collector sets a limit on the number of series (user, 2026-12-23; epic 7 test design C-4).
- Decision: every MCP protocol message counts as a `ticketscope-mcp` request, and the panel's description says so. The tool-call panel shows calls alone (user, 2026-12-23; epic 7 test design C-5).
- Decision: the allowed labels are the six AD-11 names plus the five the pipeline adds: `collector_instance_id`, `otel_scope_name`, `exported_job`, `job` and `instance`. The histogram's own `le` is not counted (user, 2026-12-23; epic 7 test design C-6).
- Decision: the connector is configured as `span_metrics`, the new name of `spanmetrics`, with its duration unit set to `ms` (user, 2026-12-23; epic 7 test design C-7).
- Decision: code search (epic 10) adds no panel. Its requests, tool calls and errors appear in the existing panels, and the latency panel stays about the three issue-search modes. Stories 7.1 and 7.2 are worded so that neither fails when story 10.1 lands first (user, 2026-12-24).
