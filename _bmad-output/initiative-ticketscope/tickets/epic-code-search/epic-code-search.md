---
type: epic
title: "A model finds and reads the right source file over MCP"
parent: initiative-ticketscope
covers: [R14]
okrs: []
invariants: [INV-1, INV-2, INV-3]
sources:
  - _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md
  - docs/decisions/adr-context-map.md
companions: []
after: []
refined: true
risk: medium
---

# A model finds and reads the right source file over MCP

## Description

ticketscope finds similar issues today. This epic lets it also find code: a model connected over MCP asks a plain-words question, gets the source files that best match it, and reads the one it needs. The first slice is keyword search over one small codebase, ticketscope's own Python source at a pinned commit. Code search is its own context, separate from issues in its tables, version and measure (`docs/decisions/adr-context-map.md`). It runs on kind only.

## Outcome

A model using ticketscope over MCP finds the right source file in the top 10 for at least 80% of at least 20 plain-words questions, and reads it at a known commit.

## Invariants

- **INV-1 — Eval does not move:** Code search shall leave `eval/baseline.json` and `preprocessing_version` unchanged.
- **INV-2 — Issues stand alone:** Ticket search and `/readyz` shall give the same responses whether or not a code index is loaded.
- **INV-3 — Distributable code only:** The repository, CI, the images and every published artifact shall hold no Minecraft code and no index built from it.

## Requirements

- **E10-REQ-01 — Search:** WHEN a client posts a question to `/v1/code/search`, the API shall return the best-matching source files in rank order, each with its codebase and one excerpt, and the code versions searched.
- **E10-REQ-02 — Shortest best excerpt:** The API shall choose each hit's excerpt by the order in AD-29, so that a match inside a function is not shown as its enclosing class.
- **E10-REQ-03 — Read:** WHEN a client gets `/v1/code/file` with a codebase, a path and an optional line range, the API shall return those lines as they are at the pinned commit.
- **E10-REQ-04 — Refused requests:** IF a request names an unknown codebase, an unknown path, a bad line range or a `k` outside 1 to 50, THEN the API shall refuse it with the status AD-29 gives.
- **E10-REQ-05 — No index:** IF no code index is loaded, THEN the code endpoints shall return 503.
- **E10-REQ-06 — Pinned load:** WHEN the release installs with code search on, `load-code` shall index the codebase at the pinned commit.
- **E10-REQ-07 — Wrong content refused:** IF the fetched files do not match the pinned digest, THEN `load-code` shall fail and keep the previous index.
- **E10-REQ-08 — MCP tools:** WHILE code search is on, the MCP server shall offer `search_code` and `get_code`, which return the `/v1` bodies.
- **E10-REQ-09 — Off switch:** WHILE code search is off, the release shall run no `load-code` Job and the MCP server shall list exactly two tools.
- **E10-REQ-10 — Off in eval deploys:** WHEN `kind-up.sh` runs with `EVAL_ENABLED=1`, it shall turn code search off.
- **E10-REQ-11 — Top-10 check:** WHEN the integrated check runs on kind, it shall fail if fewer than 80% of at least 20 committed questions have the right file in the top 10.
- **E10-REQ-12 — Control count:** WHEN the top-10 check reports its count, it shall report the control count beside it.
- **E10-REQ-13 — Trace:** WHEN a code search runs, the API shall emit the `retrieval code` span of AD-10, without source text.
- **E10-REQ-14 — Boundary enforced:** IF `core.code` imports another `core` module, or another `core` module imports `core.code`, THEN `lint-imports` shall fail.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **10.1** | Pinned source to index, API, MCP tools and top-10 check, on kind | E10-REQ-01 to E10-REQ-14 | INV-1, INV-2, INV-3 | none |

## Done when

- On kind, an MCP client lists four tools, finds a file with `search_code` and reads it with `get_code` (R14).
- The top-10 check passes in the `integrated-check` job, with the control count in its report (R14).
- With code search off, no `load-code` Job exists and the MCP server lists exactly two tools.
- With no code index, ticket search and `/readyz` still work (INV-2).
- `eval/baseline.json` is byte-identical to the PR base revision (INV-1).

## Boundaries

- Non-goal: dense search over code, re-indexing on change, loading more than one codebase, languages other than Python, and linking tickets to their fixes. All but the last belong to epic-code-handover (epic 12).
- Non-goal: code search on EKS. It stays off there; turning it on later is one value (AD-27).
- Non-goal: the prototype's `find_text`, `code_from_log` and `investigate_ticket`. They start the log-queries epic, provisionally epic 11.
- Non-goal: code search on the search page, and a server-side LLM.
- Touch point: ticketscope's public GitHub repository — the source of the code index, read only at a pinned commit; owner: epic-code-search
- Touch point: the eval gate — runs on this epic's PR, and code search is not scored by it; owner: epic-eval-gate

## References

- parent — _bmad-output/initiative-ticketscope/initiative-ticketscope.md, section Requirements (R14)
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-27 to AD-30; AD-4, AD-5, AD-7, AD-10, AD-22, AD-25 for what they add)
- decision — docs/decisions/adr-context-map.md, sections Core Domain and Why Code is a fifth context
- glossary — docs/glossary.md, section Code

## Notes

- Decision: the codebase name is in the table keys, the hits and `get_code` from this slice, although it loads one codebase. The service will be handed over to people with dozens of large private repositories, and changing the tool's inputs then would break them (user, 2026-12-24).
- Decision: one story, because the slice is one path and no half of it can be checked from outside (handoff from the architect review, 2026-12-23).
- Decision: built before epic 9 (context boundaries, PR #111), because the slice adds modules that epic does not rename. Both edit `.importlinter`; epic 9's contracts then cover five contexts, not four (architect review, 2026-12-23).
