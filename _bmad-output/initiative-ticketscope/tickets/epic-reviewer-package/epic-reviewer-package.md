---
type: epic
title: "A reviewer gets ticketscope in 5 minutes"
parent: initiative-ticketscope
covers: [R12, R13]
sources:
  - _bmad-output/initiative-ticketscope/brief-ticketscope/brief-ticketscope.md
  - _bmad-output/initiative-ticketscope/brief-ticketscope/addendum.md
companions: []
after: []
refined: true
risk: low
---

# A reviewer gets ticketscope in 5 minutes

## Description

The README has:

- an architecture diagram
- epic 2's CI eval table, with epic 3's final numbers
- a recorded clip of Claude Desktop using ticketscope, from epic 6
- a trace screenshot, from epic 4
- epic 5's live URL and recorded CloudNativePG drills
- two or three decision records

Every supported claim has a backed row in the claims ledger, and the wording follows the claim discipline.

## Outcome

A hiring manager verifies the project's three claims from the README within 5 minutes (initiative R12, R13; brief Success Criteria 4, 6).

## Requirements

- **E08-REQ-01 — What it is:** The README shall open with what ticketscope does, who it is for, and the three abilities it proves, before any other section.
- **E08-REQ-02 — Diagram:** The README shall show an architecture diagram whose components are the ones the charts and Terraform deploy.
- **E08-REQ-03 — Results explained:** The README shall say, next to the generated results table, what was measured and what the numbers show for each mode, including where a mode does not win.
- **E08-REQ-04 — Gate as it runs:** The README shall describe when the eval gate runs as `docs/decisions/adr-eval-runs-when-it-can-matter.md` records it.
- **E08-REQ-05 — Decision records:** The README shall link two or three decision records, each with one sentence on what was decided.
- **E08-REQ-06 — Drills:** The README shall link each CloudNativePG drill record with its result.
- **E08-REQ-07 — Drill not run:** IF a drill record says it has not been run, THEN the README shall say so and claim nothing from it.
- **E08-REQ-08 — Clip:** The README shall show a recorded clip in which Claude Desktop, signed in to the live server, calls `search_similar_issues` and answers from its results.
- **E08-REQ-09 — Trace:** The README shall show a screenshot of one trace that spans `ticketscope-mcp`, `ticketscope-api` and the database query.
- **E08-REQ-10 — Live link:** The README shall link the live URL and say that it answers only while a demo environment is up.
- **E08-REQ-11 — Nothing private in the media:** The clip and the screenshots shall show no token, account id, email address or person identifier.
- **E08-REQ-12 — Claims ledger:** Every claim the README makes shall have a row in the author's claims ledger that names its repo or CI record.
- **E08-REQ-13 — Wording:** IF the README contains "production" or "vector database", THEN a check in `ci.yml` shall fail.
- **E08-REQ-14 — Five minutes:** WHEN a person who has not worked on the project has read the README for 5 minutes, they shall name the three abilities and point to the evidence for each.
- **E08-REQ-15 — Code search:** The README shall say what code search does, give its top-10 count with the control count beside it, and say that it runs on kind only.
- **E08-REQ-16 — No claim ahead of the code:** The README shall claim no feature that is not on `main`; today that covers log queries and indexing another team's repositories.
- **E08-REQ-17 — Current TLS:** IF a client offers only TLS 1.0 or 1.1, THEN the live URL shall refuse the connection.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered |
| --- | --- | --- |
| **8.1** | Everything the README can show without a live environment | E08-REQ-01 to E08-REQ-07, E08-REQ-13, E08-REQ-16 |
| **8.4** | The live link refuses outdated TLS | E08-REQ-17 |
| **8.2** | The live evidence, the claims ledger and the 5-minute check | E08-REQ-06 to E08-REQ-12, E08-REQ-14, E08-REQ-17 |
| **8.3** | Code search, once it exists | E08-REQ-02, E08-REQ-12, E08-REQ-15, E08-REQ-16 |

## Done when

- The README holds the architecture diagram, the CI eval table, the clip, the trace screenshot and two or three decision records (R12).
- Every claim the README makes has a claims-ledger row backed by a repo or CI record (R13).
- The README passes the claim-discipline check: "a personal project, deployed and operated on Kubernetes", never production, and no "vector database" without a ledger row (initiative Constraints).
- Delivered on the cluster, with an integrated check passing in CI.

## Boundaries

- Generating the eval table belongs to epic-eval-gate; this epic places it.
- If epic-eks-environment is cut, this epic records the CloudNativePG restore and failure drills on kind, and the README links the kind deployment through the tunnel.
- Out: the handover runbook and licence (epic-code-handover).
- Out: turning code search on for EKS; it stays off there (epic-code-search Boundaries).
- Out: taking part in the live window beyond recording it. The sign-in is story 6.7 and the failure drill is story 5.8.
- Touch point: the author's claims ledger — rows added outside this repo; owner: epic-reviewer-package

## References

- parent — _bmad-output/initiative-ticketscope/initiative-ticketscope.md, section Requirements (R12, R13)
- architecture spine — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, AD-1, AD-2, AD-11, AD-12, AD-15, AD-18, AD-24; the spine's diagrams seed the README's architecture diagram

## Notes

- Waits on epic-hybrid-retrieval because: the CI table needs the final keyword, dense and hybrid numbers.
- Waits on epic-mcp-server because: it needs the end-to-end trace to screenshot, and the named tunnel the README links if epic 5 is cut.
- Waits on epic-eks-environment because: it needs the live URL and the recorded CloudNativePG drills. If epic 5 is cut, this edge is dropped and this epic records the drills on kind.
- Waits on epic-mcp-oauth because: the clip records an authenticated Claude Desktop session. If epic 6 is cut, this edge is dropped and the clip is unauthenticated.
- Decision: Adopted the architecture spine. If epic 5 is cut, this epic records the CloudNativePG drills on kind and links the tunnel deployment; it now waits on epic-mcp-server for the trace (user, 2026-11-05).
- Waits on epic-code-search because: story 8.3 describes it. If epic 10 slips past the deadline, story 8.3 is dropped and nothing else changes.
- Decision: code search gets its own last story, so that the rest does not wait for it; it stays off on EKS, so the clip and the live link do not show it (user, 2026-12-24).
- Decision: stories 8.1, 8.2 and 8.3 form one lane, because all three edit the README. 8.1 and 8.4 need no live environment and can run in parallel (user, 2026-12-24).
- Decision: the wording check is an exact match on two phrases in `README.md`. The author removes "vector database" from it when the claims ledger has a row for it (user, 2026-12-24).
- Decision: the Grafana dashboard is not a README requirement, because R12 does not list it and epic 7 is cut first. If its screenshot is committed when story 8.2 is built, the README links it (user, 2026-12-24).
- Decision: the load balancer refuses TLS 1.0 and 1.1 before the live link is published, as story 8.4, built before the live window. The ENI tags are observed in the window. The deploy role stays in deferred-work.md, because it needs a bootstrap re-apply and the link does not expose it. This settles action 3 of the epic 5 retrospective (user, 2026-12-24).
- Open question: who is the reader for the 5-minute check (E08-REQ-14)? Owner: the author. It blocks closing story 8.2, not starting it.
