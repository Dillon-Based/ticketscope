---
type: epic
title: "The code's module boundaries match the context map, and the linter enforces them"
parent: initiative-ticketscope
covers: []
okrs: []
invariants: [INV-1, INV-2, INV-3]
sources: []
companions: []
after: []
refined: true
risk: high
---

# The code's module boundaries match the context map, and the linter enforces them

## Description

`docs/decisions/adr-context-map.md` names four contexts (Corpus, Retrieval, Evaluation, Access) and lists where the code disagrees with them. `docs/glossary.md` fixes one meaning per word. This epic moves the code to match, with no change in behaviour: the same results, the same snapshot, the same wire. It ends with import-linter contracts so the boundaries cannot drift back. It is cleanup that serves the Core Domain: the derivation and retrieval code a reader must understand to judge ticketscope.

## Outcome

A maintainer reading the code finds each word and each module in one context, and `lint-imports` fails when a change crosses a boundary; no score, loaded row, snapshot byte or wire name changes.

## Invariants

- **INV-1 — Results do not move:** The change shall leave `eval/baseline.json`, the pairs file under `eval/pairs/` and `snapshot/schema-v2.json` byte-identical to the PR base revision.
- **INV-2 — No reload:** The change shall leave `derivation_version`, `preprocessing_version` and every loaded `kind` and `outcome` row unchanged.
- **INV-3 — The wire keeps its names:** The change shall leave the `/v1` contract, the MCP tool shapes, the baseline keys and the README table columns unchanged.

## Requirements

- **E09-REQ-01 — Glossary names:** The code shall name the body-shape type `BodyShape`, a retrieval result `Hit`, and the issue a pair was made from `query_issue`.
- **E09-REQ-02 — Evaluation owns pairs:** The code shall hold `Pair`, the pairs file and its readers and writers in an Evaluation module, and `duplicate_clusters` in a Corpus module.
- **E09-REQ-03 — One Jira vocabulary:** The code shall hold the Jira resolution table, the browse URL, the issue-key pattern and `SnapshotIssueV2` in one module, and other `core` modules shall reach them only through it.
- **E09-REQ-04 — Boundaries enforced:** IF a module imports another context's internals, THEN `lint-imports` shall fail.
- **E09-REQ-05 — Behaviour proven unchanged:** WHEN the epic closes, the integrated check on kind shall pass with `eval/baseline.json` byte-identical to the epic's base revision.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **9.1** | The three renames, every call site | E09-REQ-01 | INV-1, INV-2, INV-3 | none |
| **9.2** | Split `core/pairs.py` between Corpus and Evaluation | E09-REQ-02 | INV-1, INV-2 | none |
| **9.3** | The Jira translation module | E09-REQ-03 | INV-1, INV-2, INV-3 | none |
| **9.4** | Linter contracts, refactor sweep, integrated check | E09-REQ-04, E09-REQ-05 | INV-1, INV-2, INV-3 | none |

## Done when

- `uv run lint-imports` passes with a contract for each of the four contexts, and a deliberate cross-context import makes it fail.
- `eval/baseline.json`, `eval/pairs/*.jsonl` and `snapshot/schema-v2.json` are byte-identical to the base revision (INV-1).
- `load` on snapshot `2026.11.1` writes the same `kind` and `outcome` for every issue as before (INV-2).
- `scripts/check.sh` passes, and the integrated check on kind passes.

## Boundaries

- Non-goal: any change to how `kind` or `outcome` is derived, to the duplicate-cluster rule, or to a retrieval mode. Those need a reload and a new baseline (AGENTS.md).
- Non-goal: renaming `Kind`'s values (`short`, `log_heavy`), the baseline's `kind` keys, or the README table's Kind column.
- Non-goal: moving `Mode.available`. It stays in Retrieval, because the API and eval both call it (ADR, Consequences).
- Touch point: `ticketscope.mcp` and the chart — epic-mcp-oauth edits them; this epic does not.

## References

- decision — docs/decisions/adr-context-map.md, sections The contexts and Where the map and the code disagree
- glossary — docs/glossary.md
- decision — docs/decisions/adr-hit-is-the-whole-duplicate-cluster.md
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-1, AD-8, AD-26)
- parent — _bmad-output/initiative-ticketscope/initiative-ticketscope.md

## Notes

- Decision 2026-12-23: four stories under a new epic placed after epic 6 and before epic 7, because the reviewer package should describe the final layout; the move work does not touch epic 6's files.
- Assumption: `BodyShape` is the new name for the `Kind` type, from the glossary's candidate list; the user has not yet confirmed it.
- Assumption: the context map ADR (PR #107) is accepted before story 9.1 starts. The ADR is still a proposal.
- Open question: whether epic 8 (reviewer package) should gain an `after` on this epic. It would keep the README's architecture diagram in step with the code; the user decides.
