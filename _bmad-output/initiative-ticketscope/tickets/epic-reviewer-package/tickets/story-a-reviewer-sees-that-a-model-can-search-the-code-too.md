---
id: 3
type: story
title: "A reviewer sees that a model can search the code too"
parent: epic-reviewer-package
covers: [E08-REQ-02, E08-REQ-12, E08-REQ-15, E08-REQ-16]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, docs/decisions/adr-context-map.md]
after: [2, "10.1"]
refined: false
hitl: true
risk: low
---

# A reviewer sees that a model can search the code too

## Description

Story 10.1 lets an AI assistant find and read ticketscope's own source files, not only past issues. This story adds that to the README.

- **What a reader finds:** what code search does, how often it finds the right file, and where it runs.
- **What stays honest:** it runs on the local cluster only, so the live link and the clip do not show it.
- **If time runs out:** when story 10.1 misses the deadline, this story is dropped and the README stays correct without it.

## Requirements

- **E08-REQ-15a — What it does:** The README shall say that a model can search ticketscope's own source and read a file at a pinned commit.
- **E08-REQ-15b — How well:** The README shall give the top-10 count with the control count beside it, and link the CI run they come from.
- **E08-REQ-15c — Where:** The README shall say that code search runs on kind and is off on the live environment.
- **E08-REQ-02 — Diagram:** The diagram shall show the `load-code` job and the source it reads.
- **E08-REQ-12 — Claims ledger:** The code search claims shall have rows in the author's claims ledger.
- **E08-REQ-16 — No claim ahead of the code:** The README shall claim neither log queries nor indexing another team's repositories.

## Invariants & Boundaries

- Must not change: the generated results table. Code search is outside the eval gate and never appears in it.
- Not here: a new clip, and code search on EKS.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E08-REQ-15a, 15c, 16 | The code search section | It matches what story 10.1 delivered | PR review |
| E08-REQ-15b | The two counts beside the linked `integrated-check` run | Equal | PR review |
| E08-REQ-02 | The diagram beside the chart rendered with the kind values | `load-code` is in both | PR review |
| E08-REQ-12 | The ledger | A row for each code search claim | The author |

Verify: follow the README's link to the CI run and find the same two counts there.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-reviewer-package/epic-reviewer-package.md, section Requirements
- epic — _bmad-output/initiative-ticketscope/tickets/epic-code-search/epic-code-search.md, sections Outcome and Boundaries
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-27, AD-28, AD-30)
- decision — docs/decisions/adr-context-map.md, section Why Code is a fifth context

## Notes

- The counts are for ticketscope's own small codebase, with questions written by the project. The README says that beside them.
