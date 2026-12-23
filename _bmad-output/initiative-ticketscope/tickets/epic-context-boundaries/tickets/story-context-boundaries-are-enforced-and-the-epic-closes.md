---
tracker_id: ""
id: 4
type: story
title: "Context boundaries are enforced and the epic closes"
parent: epic-context-boundaries
covers: [E09-REQ-04, E09-REQ-05]
okrs: []
invariants: [INV-1, INV-2, INV-3]
context: [.importlinter, docs/decisions/adr-context-map.md]
after: [1, 2, 3]
assignee: ""
refined: false
hitl: false
risk: medium
---

# Context boundaries are enforced and the epic closes

## Description

With the names and modules in place, the linter locks them in. This story adds one import-linter contract per context (Corpus, Retrieval, Evaluation, Access) on top of AD-1's layer contracts, then closes the epic the way the earlier epics closed: a refactor sweep and an integrated check on kind. The sweep is scoped from this epic's plans, review findings and the deferred-work ledger. The contracts follow the relationships in the ADR: Evaluation may import Retrieval and Corpus, Retrieval may import Corpus, and neither imports Access.

## Requirements

- **E09-REQ-04a — Contract per context:** The repository shall hold an import-linter contract for each of the four contexts, alongside the AD-1 contracts.
- **E09-REQ-04b — Direction:** The contracts shall forbid Corpus importing Retrieval, Evaluation or Access, Retrieval importing Evaluation or Access, and Evaluation importing Access.
- **E09-REQ-04c — Failure path:** IF a module imports a forbidden context, THEN `uv run lint-imports` shall exit non-zero and name the import.
- **E09-REQ-04d — Existing contracts:** The AD-1 contracts shall keep passing unchanged.
- **E09-REQ-05a — Sweep:** WHEN the sweep runs, the plan shall link each considered finding to an include, defer or reject decision with a reason.
- **E09-REQ-05b — Integrated check:** WHEN the epic closes, the integrated check on kind shall pass.
- **E09-REQ-05c — Same baseline:** The closing PR shall leave `eval/baseline.json` byte-identical to the epic's base revision.

## Invariants & Boundaries

- Binding invariants: `INV-1` (results do not move), `INV-2` (no reload), `INV-3` (the wire keeps its names)
- Must not change: AD-1's contracts and their `ignore_imports` entries, except to delete one a move has made unnecessary.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E09-REQ-04a/b | `uv run lint-imports` on the branch | Every contract kept | CI job |
| E09-REQ-04c | A test adds a Corpus-to-Retrieval import on a scratch copy | The linter fails and names it | Negative test |
| E09-REQ-04d | The AD-1 contracts | Pass, text unchanged | Diff of `.importlinter` |
| E09-REQ-05a | The sweep plan | One decision line per finding | Review |
| E09-REQ-05b | The kind integrated workflow | Passes | CI |
| E09-REQ-05c | `git diff --exit-code <base> -- eval/baseline.json` | Empty | Diff |

Verify: `uv run lint-imports` passes; a deliberate `core` Corpus module importing a Retrieval module makes it fail; `scripts/check.sh` and the kind integrated check pass.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-context-boundaries/epic-context-boundaries.md, section Requirements
- decision — docs/decisions/adr-context-map.md, section Relationships
- ledger — _bmad-output/initiative-ticketscope/deferred-work.md

## Notes

- Open question: the sweep's scope is set when it starts, from this epic's plans and the ledger, as in the earlier epics.
