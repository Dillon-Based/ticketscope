---
id: 1
type: story
title: "A reviewer understands the project and its results from the README"
parent: epic-reviewer-package
covers: [E08-REQ-01, E08-REQ-02, E08-REQ-03, E08-REQ-04, E08-REQ-05, E08-REQ-06, E08-REQ-07, E08-REQ-13, E08-REQ-16]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, docs/decisions/adr-eval-runs-when-it-can-matter.md]
after: ["3.8", "5.11"]
refined: false
hitl: false
risk: low
---

# A reviewer understands the project and its results from the README

## Description

ticketscope is a portfolio project: a search service that finds similar past issues, for people and for AI assistants. Its README is what a hiring manager reads first. Today it holds only the data attribution and a results table. This story makes it explain the project.

- **What a reader finds:** what the project is, a diagram, what the measurements show, the decisions behind it, and how the database drills went.
- **What it does not need:** a running environment. Everything here is already in the repo.
- **What comes next:** story 8.2 adds the recorded clip, the trace and the live link.

## Requirements

- **E08-REQ-01 — What it is:** The README shall open with what ticketscope does, who it is for, and the three abilities it proves, before any other section.
- **E08-REQ-02 — Diagram:** The README shall show an architecture diagram that GitHub renders and whose components are the ones the charts and Terraform deploy.
- **E08-REQ-03a — What was measured:** The README shall say, next to the results table, what a pair is, what a hit is, and what `short` and `log_heavy` mean.
- **E08-REQ-03b — What it shows:** The README shall say which mode scores highest and what it costs in latency, and name a row where dense scores below keyword.
- **E08-REQ-04 — Gate as it runs:** The README shall say that a score drop blocks a merge, and that the eval runs on pull requests that can move a score and weekly on `main`.
- **E08-REQ-05 — Decision records:** The README shall link two or three records from `docs/decisions/`, each with one sentence on what was decided.
- **E08-REQ-06 — Drills:** The README shall link the restore, recreate and failure drill records, each with its result.
- **E08-REQ-07 — Drill not run:** IF a drill record says it has not been run, THEN the README shall say so and claim nothing from it.
- **E08-REQ-13 — Wording:** IF the README contains "production" or "vector database" in any letter case, THEN a check in `ci.yml` shall fail.
- **E08-REQ-16 — No claim ahead of the code:** The README shall claim no feature that is not on `main`.

## Invariants & Boundaries

- Must not change: the generated results table and its markers, the attribution and takedown text, and the search page's footer.
- Not here: the clip, the trace, the live link and the claims ledger (8.2); code search (8.3). No empty placeholders for them.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E08-REQ-01, 02 | The README on the branch's GitHub page | The opening comes first; the diagram renders | A reader, on GitHub |
| E08-REQ-02 | The diagram beside both charts and `infra/` | No component that is not deployed, and no deployed service missing | PR review |
| E08-REQ-03a, 03b | The text beside the table | Every number quoted in the text is in the table | PR review |
| E08-REQ-04 | The gate sentence beside the decision record | They agree | PR review |
| E08-REQ-05, 06 | Every relative link in the README | Its target exists | Unit test |
| E08-REQ-07 | `docs/drills/failure-drill.md` still says "not yet run" | The README says the failure drill has not run | PR review |
| E08-REQ-13 | A README text with each phrase, in mixed case | The check fails; the committed README passes | Unit test |
| E08-REQ-16 | The README's feature list | Each one is on `main` | PR review |

Verify: open the README on GitHub, and answer from it alone what ticketscope does, which search mode scores best, and which drill has not run yet.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-reviewer-package/epic-reviewer-package.md, section Requirements
- brief — _bmad-output/initiative-ticketscope/brief-ticketscope/brief-ticketscope.md, section Success Criteria (4, 6)
- claim rules — _bmad-output/initiative-ticketscope/brief-ticketscope/addendum.md, section Claim discipline
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, section Structural Seed (AD-2, AD-12, AD-18)

## Notes

- `tests/unit/test_page.py` reads the attribution from the seventh line of the README, and the page footer must match it. Moving that line breaks the test, so the test has to find the line by its text.
- The architecture document already has two diagrams that can seed this one. They show Prometheus, which epic 7 has not built, and leave it out until it is on `main`.
- Recorded results to be exact about: hybrid is highest overall at Recall@10 0.817 with a p95 of 135 ms; keyword reaches 0.771 at 18 ms; on `log_heavy`, dense is below keyword on every score.
- The initiative says the eval runs on every pull request (R7). The decision record narrowed that, and the README follows the record.
