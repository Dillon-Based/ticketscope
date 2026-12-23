---
tracker_id: ""
id: 1
type: story
title: "The code uses the glossary's words"
parent: epic-context-boundaries
covers: [E09-REQ-01]
okrs: []
invariants: [INV-1, INV-2, INV-3]
context: [docs/glossary.md, docs/decisions/adr-context-map.md]
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# The code uses the glossary's words

## Description

Three names change so the code says what the glossary says. The Python type `Kind` becomes `BodyShape`, the retrieval result `Scored` becomes `Hit`, and `Pair.query` becomes `Pair.query_issue`. It touches many files (about 24 references to `Kind`, 21 files using `Scored`, and about 38 uses of `.query`) but no behaviour. Wire values (`short`, `log_heavy`), the baseline's `kind` keys, the README Kind column and the `/v1` field names keep their names. The `contract` module's own `IssueKind` keeps its name too, because `contract` may import only pydantic.

## Requirements

- **E09-REQ-01a — Body shape:** The code shall declare the type of `short` and `log_heavy` as `BodyShape` and shall declare no type named `Kind`.
- **E09-REQ-01b — Hit:** The code shall name the one-result type of a retriever `Hit` and shall declare no type named `Scored`.
- **E09-REQ-01c — Query issue:** The code shall name the field of `Pair` that holds the issue the pair was made from `query_issue`.
- **E09-REQ-01d — Pairs file keys:** The pairs file shall keep its `query` key.
- **E09-REQ-01e — Failure path:** IF a rename changes a byte of `eval/baseline.json` or the pairs file, THEN the story's verification shall fail.

## Invariants & Boundaries

- Binding invariants: `INV-1` (results do not move), `INV-2` (no reload), `INV-3` (the wire keeps its names)
- Must not change: any string written to Postgres, JSON, the pairs file or the README table.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E09-REQ-01a | `rg "\bKind\b" src` | No type named `Kind`; `BodyShape` declared once | Static grep in a test |
| E09-REQ-01b | `rg "\bScored\b" src tests scripts` | No match | Static grep in a test |
| E09-REQ-01c | Construct `Pair(query_issue=..., ...)` | Works; `Pair.query` absent | Unit test |
| E09-REQ-01d | `uv run python scripts/derive_pairs.py --check` | Exit 0, the committed pairs file unchanged | Script |
| E09-REQ-01e | `git diff base -- eval/baseline.json` | Empty | Diff |

Verify: run `scripts/check.sh`, then `uv run python scripts/derive_pairs.py --check` and `git diff --exit-code <base> -- eval/baseline.json eval/pairs`; all exit 0.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-context-boundaries/epic-context-boundaries.md, section Requirements
- glossary — docs/glossary.md, section Open items

## Notes

- Assumption: `BodyShape` is the name; confirm with the user before the build.
- Assumption: `Pair.query_issue` is the name, from the glossary's open item 3; confirm.
