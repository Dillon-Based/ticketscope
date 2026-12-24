---
id: 2
type: story
title: "A reviewer sees the live system answer Claude Desktop"
parent: epic-reviewer-package
covers: [E08-REQ-06, E08-REQ-07, E08-REQ-08, E08-REQ-09, E08-REQ-10, E08-REQ-11, E08-REQ-12, E08-REQ-14, E08-REQ-17]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, docs/runbooks/eks-tracer.md]
after: [1, 4, "4.7", "6.7"]
refined: true
hitl: true
risk: medium
---

# A reviewer sees the live system answer Claude Desktop

## Description

The README from story 8.1 explains ticketscope. This story adds the proof that it runs.

- **What a reader finds:** a short clip of Claude Desktop signing in and answering from ticketscope, a picture of that call as one trace, and a link to the live service.
- **Where it comes from:** the live window of story 6.7. The environment is short-lived, so everything is recorded in that one session, before the failure drill.
- **What a person does:** records the clip and the trace, checks them for private data, fills the claims ledger, and asks someone new to the project to read the README for 5 minutes.

## Requirements

- **E08-REQ-08 — Clip:** The README shall show a clip in which Claude Desktop, signed in to the live server, calls `search_similar_issues` and answers from its results.
- **E08-REQ-09 — Trace:** The README shall show a screenshot of one trace that spans `ticketscope-mcp`, `ticketscope-api` and the database query.
- **E08-REQ-10 — Live link:** The README shall link the live URL and say that it answers only while a demo environment is up.
- **E08-REQ-11 — Nothing private in the media:** The clip and the screenshots shall show no token, account id, email address or person identifier.
- **E08-REQ-06 — Drills:** WHEN the failure drill's record is committed, the README shall give its result.
- **E08-REQ-07 — Drill not run:** IF the failure drill has still not run, THEN the README shall keep saying so.
- **E08-REQ-12 — Claims ledger:** Every claim the README makes shall have a row in the author's claims ledger that names its repo or CI record.
- **E08-REQ-14 — Five minutes:** WHEN a person who has not worked on the project has read the README for 5 minutes, they shall name the three abilities and point to the evidence for each.
- **E08-REQ-17 — Current TLS:** IF a client offers only TLS 1.0 or 1.1, THEN the live URL shall refuse the connection.

## Invariants & Boundaries

- Must not change: application code, the charts and the environment. This story records them.
- Not here: the sign-in itself (6.7), the failure drill itself (5.8), and code search (8.3).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E08-REQ-08, 09 | The README on GitHub, signed out | The clip plays and the screenshot opens | A person |
| E08-REQ-09 | The screenshot | The MCP tool call, the API request and the database query are readable in one trace | A person |
| E08-REQ-10 | The live link, followed during the window | The search page answers over HTTPS | A person, in the window |
| E08-REQ-11 | Every frame of the clip and each image, before the commit | Nothing private is visible | A person, before commit |
| E08-REQ-06, 07 | `docs/drills/failure-drill.md` beside the README | They agree | PR review |
| E08-REQ-12 | A list of the README's claims beside the ledger | A row for each; the PR gives the count, not the ledger's text | The author |
| E08-REQ-14 | A reader new to the project, 5 minutes, README only | Three abilities named, evidence found for each; misses are recorded in the PR | A person |
| E08-REQ-17 | `openssl s_client -tls1_1`, then `-tls1_2`, against the live hostname, from a client that can offer both | The first is refused, the second connects | A person, in the window |

Verify: signed out of GitHub, play the clip, open the trace, and follow the live link.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-reviewer-package/epic-reviewer-package.md, section Requirements
- brief — _bmad-output/initiative-ticketscope/brief-ticketscope/brief-ticketscope.md, section Success Criteria (2, 4, 6)
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-10, AD-11, AD-15, AD-24)
- runbook — docs/runbooks/eks-tracer.md

## Notes

- **To record in the window, in this order, before the failure drill:** the Claude Desktop sign-in, one triage question and its answer; the trace of that same call in Grafana, by port-forward; the search page on the live URL. Traces last only as long as the environment, so a missed screenshot needs another window.
- The sign-in screen shows an email address. Start the clip after it, or crop it out.
- No trace screenshot or clip exists in the repo today. Story 4.2's screenshot was waived.
- The hostname is already public in `docs/drills/recreate-drill.md`.
- During the window, list the network interfaces of the load balancer and record whether they carry the tag `scripts/leftover-check.sh` filters on. This closes an entry in `deferred-work.md`.
- The clip's format and where it is stored are the plan's choice. It has to play for a reader who is not signed in.
