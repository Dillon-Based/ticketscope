---
id: 1
type: story
title: "An operator sees request rate and latency by mode on kind"
parent: epic-grafana-dashboard
covers: [R1, R2, R5, R6, R7]
after: ["3.8", "6.5"]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md]
refined: false
hitl: false
risk: medium
---

# An operator sees request rate and latency by mode on kind

## Description

An operator can open one Grafana dashboard and see how busy ticketscope is and how fast each search mode is.

- **What appears:** a request-rate panel, one line per service, and a p95 latency panel, one line each for keyword, dense and hybrid search.
- **Where the numbers come from:** the traces the services already send. The collector turns them into metrics, and a new in-cluster Prometheus stores them. The services themselves do not change.
- **How it arrives:** the `platform` Helm release installs all of it. Nobody imports a dashboard by hand.
- **What comes next:** story 7.2 adds the tool-call and error panels and shows the dashboard on EKS.

## Requirements

- **AC-1 (R1) — Request rate:** WHEN `ticketscope-api` and `ticketscope-mcp` have served requests, the request-rate panel shall show one series per service.
- **AC-2 (R1) — No double count:** WHEN one search is made through MCP, the request-rate panel shall count one request for `ticketscope-api`.
- **AC-3 (R2) — Latency by mode:** WHEN searches have run in keyword, dense and hybrid mode, the latency panel shall show one p95 series per mode and no other series.
- **AC-4 (R2) — Modes stay apart:** WHEN one mode's retrievals take 20 ms and another's take 100 ms, the latency panel shall show a lower p95 for the faster mode. The same shall hold for 118 ms and 135 ms, the recorded p95 of dense and hybrid.
- **AC-5 (R5) — No import:** WHEN the `platform` release is installed, Grafana shall list the dashboard with no further step.
- **AC-6 (R6) — No job traffic:** IF a `ticketscope-jobs` span reaches the collector, THEN no dashboard panel shall include it.
- **AC-7 (R6) — Labels:** The span-derived metrics shall carry no span attribute as a label beyond the AD-11 dimensions. The only other labels are `collector_instance_id`, `otel_scope_name`, `exported_job`, `job` and `instance`, which the pipeline adds.
- **AC-8 (R7) — Prometheus stays private:** The `platform` release shall give Prometheus no `HTTPRoute`, `Ingress`, `LoadBalancer` or `NodePort`.
- **AC-9 (R7) — Grafana stays private:** The `platform` release shall give Grafana no `HTTPRoute`, `Ingress`, `LoadBalancer` or `NodePort`.

## Invariants & Boundaries

- Must not change: application code, the AD-10 span tree, the trace path to Tempo, and the public route table.
- Not here: the tool-call and error panels, and any EKS run (story 7.2).

## Verification

Panel checks run the query stored in the installed dashboard, so a panel with a broken query fails.

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| AC-1 | Searches over `/v1` and tool calls over `/mcp` | A non-zero series for each of the two services | Kind test |
| AC-2 | A known number of MCP searches, no other traffic | The `ticketscope-api` request count rises by that number | Kind test |
| AC-3 | Two rounds of searches in all three modes, at least two scrapes apart, plus test spans named `retrieval code` that carry no mode | Exactly three series, each with a finite value | Kind test |
| AC-4 | Test spans of 20 ms and 100 ms, then of 118 ms and 135 ms, sent to the collector | In each pair, the faster mode has the lower p95 | Kind test |
| AC-5 | Fresh `platform` install | The dashboard is returned by Grafana's API | Kind test |
| AC-6 | A `ticketscope-jobs` test span sent to the collector | No panel query returns that service | Kind test |
| AC-7 | Metrics after the searches above | Every label is on the fixed list of eleven: the six AD-11 names and the five in AC-7. The histogram's own `le` is ignored | Kind test |
| AC-8, AC-9 | Default, kind and EKS renders | No public route or Service type | Chart render test |

Verify: on a kind cluster from `scripts/kind-up.sh`, run two rounds of searches in all three modes, a minute apart, port-forward Grafana, open the dashboard and see both panels with data.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/epic-grafana-dashboard.md, section Requirements
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-10, AD-11, AD-13, AD-14, AD-25)

## Notes

- The telemetry chart's unit test asserts today that `spanmetrics` and Prometheus are absent; this story replaces that assertion.
- Recorded p95 values run from about 17 ms (keyword) to 213 ms (hybrid, log-heavy), so the histogram buckets have to separate that range. The connector's default buckets do not: 105 ms and 195 ms both read 195 ms.
- One batch of searches never gives a p95, however long the check waits: a new series has no earlier sample. Send traffic in two rounds, then wait for data rather than sleep a fixed time.
- Code search (story 10.1) emits a `retrieval code` span with no `ticketscope.retrieval.mode` (AD-10). A panel query that matches every retrieval span would add a fourth series, so it selects spans that carry a mode.
- Flush every 15 s, scrape every 10 s, and set both explicitly.
- Configure the connector as `span_metrics` with its duration unit set to `ms`, and set its `aggregation_cardinality_limit`. The plan picks the number.
- The request-rate panel counts every MCP protocol message, not only tool calls. Its description says so.
- Install the Prometheus server only: no Alertmanager, kube-state-metrics, node-exporter or Pushgateway, no volume, and a memory request and limit. `env-down` deletes volume claims in the app namespace only.
- A new chart repository has to be added everywhere the platform chart's dependencies are resolved: kind, EKS and CI.
