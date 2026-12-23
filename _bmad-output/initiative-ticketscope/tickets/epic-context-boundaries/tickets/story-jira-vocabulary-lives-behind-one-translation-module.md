---
tracker_id: ""
id: 3
type: story
title: "Jira vocabulary lives behind one translation module"
parent: epic-context-boundaries
covers: [E09-REQ-03]
okrs: []
invariants: [INV-1, INV-2, INV-3]
context: [docs/decisions/adr-context-map.md, snapshot/schema-v2.json]
after: [2]
assignee: ""
refined: false
hitl: false
risk: high
---

# Jira vocabulary lives behind one translation module

## Description

The Mojang Jira vocabulary is spread through `core`: the resolution table (`RESOLUTION_OUTCOME`, with entries such as `resolved at apache`), the browse URL, the issue-key pattern and helpers, and the snapshot model `SnapshotIssueV2` that `snapshot/schema-v2.json` is generated from. This story moves them into one module so the rest of `core` holds only neutral types and rules. Callers are `core/derive`, `core/fakes`, `adapters/postgres`, `http/app`, `jobs/ingest` and `jobs/load`. It is the riskiest story: a slip in the table changes `outcome` and forces a reload and a new baseline (AGENTS.md).

## Requirements

- **E09-REQ-03a — One module:** The code shall define `RESOLUTION_OUTCOME`, `MOJANG_BROWSE_URL`, `KEY_PATTERN`, `is_issue_key`, `key_from_url`, `SnapshotIssueV2`, `DuplicateLink` and `JiraComment` in one module.
- **E09-REQ-03b — No other home:** The code shall define none of those names anywhere else.
- **E09-REQ-03c — Same outcomes:** WHEN `load` reads snapshot `2026.11.1`, it shall write the same `outcome_status`, `outcome_summary`, `outcome_source`, `outcome_ref` and `kind` for every issue as before the move.
- **E09-REQ-03d — Same schema:** WHEN the schema generator runs, it shall write `snapshot/schema-v2.json` byte-identical to the committed file.
- **E09-REQ-03e — Same version:** The code shall leave `derivation_version()` and `preprocessing_version()` returning the same strings as before.
- **E09-REQ-03f — Failure path:** IF a resolution maps to a different outcome than before, THEN the table's characterisation test shall fail.

## Invariants & Boundaries

- Binding invariants: `INV-1` (results do not move), `INV-2` (no reload), `INV-3` (the wire keeps its names)
- Must not change: any entry of `RESOLUTION_OUTCOME`; the answered rule; the duplicate-target rule; `get_issue_by_key`'s behaviour.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E09-REQ-03a/b | Search the tree for each name's definition | Exactly one definition each | Static test |
| E09-REQ-03c | Load the fixture snapshot before and after | Row-for-row identical `issue` table | Diff of a dump, taken on the base revision and on the branch |
| E09-REQ-03d | Run the schema generator | Byte-identical file | Diff |
| E09-REQ-03e | Call both version functions | Same strings as on the base revision | Unit test |
| E09-REQ-03f | Every key of `RESOLUTION_OUTCOME` | Same value as a pinned copy taken before the move | Characterisation test |

Verify: load `snapshots/2026.11.1.jsonl.gz` into a throwaway Postgres on the base revision and on the branch, dump the `issue` table both times, and `diff` them: empty. Then run `scripts/check.sh` and the key-oracle tests.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-context-boundaries/epic-context-boundaries.md, section Requirements
- decision — docs/decisions/adr-context-map.md, section Where the map and the code disagree
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-8, AD-26)

## Notes

- Check beyond the criteria (high risk): the row-for-row dump diff above, run on the real snapshot and not only the fixture.
- Sizing: the move touches six source modules and many tests; if it would pass about 800 lines, flag it for the independent review.
- Open question: where the module lives (a `core` module, or a `jira` package). It may import only stdlib and pydantic, so AD-1's `core` contract still holds.
