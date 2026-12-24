---
id: 2
type: story
title: "An operator sees tool calls and errors, and the whole dashboard live on EKS"
parent: epic-grafana-dashboard
covers: [R3, R4, R5, R6, R8]
after: [1, "4.7", "5.11"]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md]
refined: false
hitl: true
risk: medium
---

# An operator sees tool calls and errors, and the whole dashboard live on EKS

## Description

The dashboard from story 7.1 is complete and proven on the live environment.

- **What appears:** two more panels, MCP tool calls per tool and errors per service.
- **What counts as an error:** a server failure or a failed tool call. A request refused as invalid (4xx) does not count. A refused sign-in never reaches the dashboard, because it creates no trace.
- **What a person does:** runs `env-up`, sends traffic, opens Grafana by port-forward, takes the screenshot and runs `env-down`. The agent only reads.

## Requirements

- **AC-1 (R3) — Tool calls:** WHEN `search_similar_issues` and `get_issue` have been called, the tool-call panel shall show one series per tool.
- **AC-2 (R4) — Failed tool call:** IF a tool call returns an error result, THEN the error panel shall count it exactly once for `ticketscope-mcp`, including when `ticketscope-api` is unreachable.
- **AC-3 (R4) — Server failure:** IF a request to `ticketscope-api` ends with span status `ERROR`, THEN the error panel shall count it exactly once for `ticketscope-api`.
- **AC-4 (R4) — Invalid request:** IF `ticketscope-api` answers a request with a 4xx, THEN the error panel shall not count it for `ticketscope-api`.
- **AC-5 (R6) — No job traffic:** IF a `ticketscope-jobs` span with status `ERROR` reaches the collector, THEN no dashboard panel shall include it.
- **AC-6 (R8) — Start-up time:** WHEN a person runs `env-up`, the environment shall pass its smoke check in under 30 minutes from the start of the apply.
- **AC-7 (R8) — Fits the nodes:** WHILE the live environment serves traffic, every `platform` and `ticketscope` pod shall stay Ready on the two existing nodes.
- **AC-8 (R5) — Live dashboard:** WHEN traffic has been sent to the live environment, the dashboard shall show data in all four panels with no manual import.
- **AC-9 (R5) — Evidence:** The repo shall hold a screenshot of the live dashboard with no token, account id or person identifier in it.

## Invariants & Boundaries

- Must not change: application code, the AD-10 span tree, story 7.1's two panels, the node type and the node count.
- Not here: a panel for refused sign-ins, alerts, and placing the screenshot in the README (epic-reviewer-package).

## Verification

Panel checks run the query stored in the installed dashboard.

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| AC-1 | Calls to `search_similar_issues` and `get_issue` | One series for each of the two. Series for other tools, such as the code tools of story 10.1, do not fail the check | Kind test |
| AC-2 | `get_issue` with a key that does not exist | The `ticketscope-mcp` error count rises by exactly one | Kind test |
| AC-2 | One tool call while `ticketscope-api` is scaled to zero | The `ticketscope-mcp` error count rises by exactly one | Kind test, run with `tests/mcp/test_unreachable_api.py` |
| AC-3 | A test trace with status `ERROR` on the `ticketscope-api` SERVER span and its `retrieval` child | The `ticketscope-api` error count rises by exactly one | Kind test |
| AC-4 | A request `/v1` answers with a 4xx | The `ticketscope-api` error count does not change | Kind test |
| AC-5 | A `ticketscope-jobs` test span with status `ERROR` | No panel query returns that service | Kind test |
| AC-6 | A person dispatches `env-up` | Recorded time under 1800 s | `scripts/run-summary.sh` on the run |
| AC-7 | Live environment under traffic | All pods Ready; placement and restart counts recorded | Read-only `kubectl` |
| AC-8 | Two rounds of searches in three modes, calls to both tools and one failing call, sent live | Four panels with data | A person, by port-forward |
| AC-9 | The committed image | Nothing sensitive visible | A person, before commit |

Verify: in the live window, open the dashboard by port-forward after sending the traffic in AC-8 and see all four panels with data; after `env-down`, its leftover check is clean.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-grafana-dashboard/epic-grafana-dashboard.md, section Requirements
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-10, AD-11, AD-13, AD-24)
- runbook — docs/runbooks/eks-tracer.md

## Notes

- The live window is shared with story 6.7 and the failure drill. Do this look before the node loss (epic Notes, 2026-12-23).
- With auth on, live tool calls need a signed-in client, so story 6.7's Claude Desktop session is the natural source of them. If 6.7 has not been done, the person signs in for this check.
- When `ticketscope-api` is unreachable or answers 5xx, two `ticketscope-mcp` spans carry `ERROR` for one failed call. An unknown key does not show this, so AC-2 has two cases.
- A call to a tool that does not exist appears as its own series in the tool-call panel.
- Node memory requests were 35% and 25% when recorded in story 5.2, but limits were 105% and 93%, and live peak was never measured.
- If the pods do not fit, stop and bring it back as a scope decision: a larger node changes the monthly cost.
