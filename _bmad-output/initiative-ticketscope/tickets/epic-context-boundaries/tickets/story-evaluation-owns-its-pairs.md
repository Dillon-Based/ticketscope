---
tracker_id: ""
id: 2
type: story
title: "Evaluation owns its pairs"
parent: epic-context-boundaries
covers: [E09-REQ-02]
okrs: []
invariants: [INV-1, INV-2]
context: [docs/decisions/adr-context-map.md, docs/decisions/adr-hit-is-the-whole-duplicate-cluster.md]
after: [1]
assignee: ""
refined: false
hitl: false
risk: low
---

# Evaluation owns its pairs

## Description

`core/pairs.py` serves two contexts. `duplicate_clusters` is a Corpus rule (a duplicate cluster is a fact about the snapshot); `Pair`, `derive_pairs`, the pairs file's writer and reader, and `count_by_kind` are Evaluation's. This story splits them into two modules and repoints callers (`scripts/derive_pairs.py`, `jobs/eval`, and the tests). The cluster rule, pair derivation and pairs-file bytes stay exactly as they are.

## Requirements

- **E09-REQ-02a — Cluster in Corpus:** The code shall define `duplicate_clusters` in a Corpus module that imports nothing from the Evaluation module.
- **E09-REQ-02b — Pairs in Evaluation:** The code shall define `Pair`, `derive_pairs`, `pairs_jsonl`, `as_pair`, `read_pairs` and `count_by_kind` in an Evaluation module.
- **E09-REQ-02c — No old home:** The code shall keep no module named `core/pairs.py` that re-exports the moved names.
- **E09-REQ-02d — Same bytes:** WHEN `scripts/derive_pairs.py` runs on the pinned snapshot, it shall write a pairs file byte-identical to the committed one.
- **E09-REQ-02e — Failure path:** IF the pair set, a pair's `relevant` list, or the file's bytes differ from before, THEN `derive_pairs.py --check` shall exit 1.

## Invariants & Boundaries

- Binding invariants: `INV-1` (results do not move), `INV-2` (no reload)
- Must not change: the duplicate-cluster rule, the pairs-file key order, `adr-hit-is-the-whole-duplicate-cluster.md`'s definition of a hit.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E09-REQ-02a | Import `duplicate_clusters` | Resolves from the Corpus module; the module has no Evaluation import | Unit test plus import-linter |
| E09-REQ-02b | Import each moved name | Resolves from the Evaluation module | Unit test |
| E09-REQ-02c | `import ticketscope.core.pairs` | `ModuleNotFoundError` | Unit test |
| E09-REQ-02d | `uv run python scripts/derive_pairs.py --check` | Exit 0 | Script |
| E09-REQ-02e | A pair altered in a test fixture | `--check` exits 1 | Negative test |

Verify: `uv run python scripts/derive_pairs.py --check` exits 0, `scripts/check.sh` passes, and `git diff --exit-code <base> -- eval/` is empty.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-context-boundaries/epic-context-boundaries.md, section Requirements
- decision — docs/decisions/adr-hit-is-the-whole-duplicate-cluster.md

## Notes

- Open question: module names and homes (for example `core/corpus` and `core/evaluation`, or top-level packages). Settle at plan time with the ADR's section The contexts; AD-1's layer contracts must keep passing.
