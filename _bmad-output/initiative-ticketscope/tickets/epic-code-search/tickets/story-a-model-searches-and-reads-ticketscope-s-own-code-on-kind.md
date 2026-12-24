---
tracker_id: ""
id: 1
type: story
title: "A model searches and reads ticketscope's own code on kind"
parent: epic-code-search
covers: [E10-REQ-01, E10-REQ-02, E10-REQ-03, E10-REQ-04, E10-REQ-05, E10-REQ-06, E10-REQ-07, E10-REQ-08, E10-REQ-09, E10-REQ-10, E10-REQ-11, E10-REQ-12, E10-REQ-13, E10-REQ-14]
okrs: []
invariants: [INV-1, INV-2, INV-3]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md, docs/decisions/adr-context-map.md, docs/glossary.md]
after: ["1.11", "4.5"]
assignee: ""
refined: true
hitl: false
risk: medium
---

# A model searches and reads ticketscope's own code on kind

## Description

ticketscope is a search service over public bug-tracker issues, with an HTTP API and an MCP server that a model calls. This story adds search over source code, as one path from end to end on the local Kubernetes cluster (kind).

- **What a model can do.** It asks a plain-words question with `search_code`, gets up to 50 files with a short excerpt each, and reads one with `get_code`.
- **Where the code comes from.** A new `load-code` job fetches ticketscope's own Python files at a pinned commit, checks their digest and indexes them in Postgres.
- **How we know it works.** A check in CI asks at least 20 committed questions and needs the right file in the top 10 for 80% of them.
- **What it prepares.** Every file belongs to a named codebase. This story loads one, `ticketscope`; epic 12 adds many without changing the tools' inputs.
- **What stays apart.** Issue search, its data and its eval baseline do not change. One chart switch turns code search off.

The design is settled in the architecture spine, AD-27 to AD-30, which also fixes the names, tables and response shapes.

## Requirements

- **E10-REQ-01a — Ranked files:** WHEN a client posts a question to `/v1/code/search`, the API shall return at most `k` files (default 10) in the AD-29 response shape, best first.
- **E10-REQ-01b — One term rule:** `core.code` shall split files and questions into terms with the same function.
- **E10-REQ-02a — Excerpt order:** The API shall pick each excerpt by AD-29's order: 60 lines or fewer, most distinct question terms, shortest, lowest start line. For a decorated function, method or class, the excerpt starts on the line of its first decorator.
- **E10-REQ-01c — Codebase in a search:** Each hit shall carry its codebase name. WHEN a search names a codebase, the API shall return files of that codebase only.
- **E10-REQ-02b — Excerpt limit:** IF the picked excerpt is longer than 60 lines, THEN the API shall return its first 60 with `truncated` true.
- **E10-REQ-02c — Unparsed file:** IF a file does not parse as Python, THEN `load-code` shall index it with its whole-file excerpt only.
- **E10-REQ-03a — File read:** WHEN a client gets `/v1/code/file`, the API shall return the requested 1-based, inclusive lines at the pinned commit, subject to E10-REQ-03b. If start is omitted, use line 1. If end is omitted or beyond the last line, use the last line.
- **E10-REQ-03c — Codebase in a read:** A file read shall name its codebase, in `/v1/code/file` and in `get_code`.
- **E10-REQ-03b — Read limit:** IF a read covers more than 400 lines, THEN the API shall return the first 400 with `truncated` true.
- **E10-REQ-04a — Unknown path:** IF a code index is loaded and the requested path is absent, THEN the API shall return 404. This includes a path excluded because the file is empty.
- **E10-REQ-04b — Bad input:** IF start is below 1, past the last line or after the resolved end, or if `k` is outside 1 to 50, THEN the API shall return 422.
- **E10-REQ-04c — Unknown codebase:** IF a code index is loaded and a request names a codebase that is not in it, THEN the API shall return 404.
- **E10-REQ-05 — No index:** IF no code index is loaded, THEN both code endpoints shall return 503.
- **E10-REQ-06a — Pinned load:** WHEN the release installs with code search on, `load-code` shall replace the files, excerpts and code version in one transaction. Pin a commit on `main` in ticketscope’s own public repository. Select Python files under `src/`, `tests/`, `scripts/` and `images/`. Exclude empty files from both the digest and the index.
- **E10-REQ-06b — No repeat work:** WHEN the commit, digest and `code_index_version` are unchanged, `load-code` shall write nothing.
- **E10-REQ-06c — Other codebases:** WHEN `load-code` replaces a codebase, it shall leave every other codebase's rows unchanged.
- **E10-REQ-06d — Selection:** `load-code` shall take the folders and file types to index from the chart values.
- **E10-REQ-06e — Pin script:** WHEN a person runs `scripts/code_pin.py` with a repository and a commit, it shall print the commit and the digest that `load-code` accepts.
- **E10-REQ-07 — Wrong content refused:** IF the fetched files do not match the pinned digest, THEN `load-code` shall exit non-zero with the previous index intact.
- **E10-REQ-08a — Four tools:** WHILE code search is on, the MCP server shall list `search_similar_issues`, `get_issue`, `search_code` and `get_code`.
- **E10-REQ-08b — Same bodies:** WHEN a client calls a code tool, the MCP server shall return the matching `/v1` body as structured output.
- **E10-REQ-08c — Tool errors:** IF the API refuses a code call, THEN the MCP server shall return a tool error with the API's detail.
- **E10-REQ-08d — Honest description:** The `search_code` description shall tell the model to read several results and to search again in other words.
- **E10-REQ-09a — Off, no Job:** WHILE `code.enabled` is false, the chart shall render no `load-code` Job.
- **E10-REQ-09b — Off, two tools:** WHILE `code.enabled` is false, the MCP server shall list exactly `search_similar_issues` and `get_issue`.
- **E10-REQ-09c — Defaults:** The chart shall default `code.enabled` to false, with only the kind values turning it on.
- **E10-REQ-10 — Eval deploys:** WHEN `kind-up.sh` runs with `EVAL_ENABLED=1`, it shall set `code.enabled=false`. The chart render in `scripts/eval_chart_changed.py` shall use the same override.
- **E10-REQ-11a — Pass rule:** WHEN the top-10 check runs, it shall fail if fewer than 80% of its questions have the right file in the top 10. If it falls below 80%, first try excluding `tests/` in a separate experiment. Keep the questions fixed and record the real count, control count and corpus size for both runs in the PR. An approved update to this story and AD-28 is required before the experimental corpus can replace the CI corpus.
- **E10-REQ-11b — Question file:** The repository shall hold at least 20 plain-words questions, each with exactly one expected path, in a file committed after the pinned commit and before the first ranking run. Drop questions during authoring if two files answer them equally well. Keep each question unchanged after its rank is seen.
- **E10-REQ-12 — Control count:** WHEN the top-10 check reports its count, it shall also report the count with each question scored against another question's file.
- **E10-REQ-13a — Span:** WHEN a code search runs, the API shall emit a `retrieval code` span with the AD-10 code attributes.
- **E10-REQ-13b — No source text:** The API shall record no source text on any span.
- **E10-REQ-14 — Linter:** `.importlinter` shall hold the two AD-27 contracts that separate `core.code` from the rest of `core`.

## Invariants & Boundaries

- Binding invariants: `INV-1` (eval does not move), `INV-2` (issues stand alone), `INV-3` (distributable code only)
- Must not change: the `/v1/search` and `/v1/issues` shapes, the two existing tools, `core.modes.REGISTRY`, and the corpus tables, which `load-code` never writes.
- Not in this story: everything under Boundaries in the epic.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E10-REQ-01a, 03a | On kind, fetch the pin with `git fetch --depth=1 origin <commit>` before the comparison. Ask a question, then read the top file. | Ranked files. The read reports the pin and its lines match the corresponding lines from `git show <commit>:<path>`. | `tests/integrated` |
| E10-REQ-03a | Omit start, omit end, or give an end beyond the file | Start defaults to 1. An omitted or oversized end resolves to the last line. | API test |
| E10-REQ-01b | `loadCorpus` and `load_corpus`, in a file and in a question | The same terms | Unit test |
| E10-REQ-02a | A match inside a decorated method of a long class | Select the method excerpt. Its start line is the line of the first decorator. | Unit and Postgres test |
| E10-REQ-02b, 03b | A match longer than 60 lines; a read of 500 lines | 60 and 400 lines, `truncated` true | API test |
| E10-REQ-02c | A file with a syntax error | Found by search, `symbol` null | Load test |
| E10-REQ-04a | An unknown path or an empty Python file excluded from the index | 404 | API test |
| E10-REQ-04b | Start below 1, past the last line or after the resolved end. Search with `k` of 0 or 51. | 422 for each request | API test |
| E10-REQ-05, INV-2 | A database with no code index | 503 on both code endpoints; `/v1/search` and `/readyz` answer 200 | Postgres-backed API test |
| E10-REQ-06a, 06b | Load a pin containing an eligible Python file and an empty Python file. Run `load-code` again with the same pin. | Only the eligible file contributes to the digest and index. The second run performs no writes and leaves `loaded_at` unchanged. | Postgres test |
| E10-REQ-01c, 03c, 04c | Two codebases that hold the same path, with different text | A search that names one returns only its file; a read returns the text of the one named; an unknown codebase is 404; a read with no codebase is 422 | Postgres-backed API test |
| E10-REQ-06c | A reload of one of two codebases | The other codebase's rows and `loaded_at` are unchanged | Postgres test |
| E10-REQ-06d, 06e | Other folders and file types in the values; the script's output used as the pin | Only matching files are indexed; the load succeeds | Unit and Postgres test |
| E10-REQ-07 | One wrong digest after a good load | Non-zero exit; the old index still answers | Postgres test |
| E10-REQ-08a to 08d | List and call the tools through the Gateway, including an unknown path | Four tools; bodies equal `/v1`; a tool error with the API's detail | `tests/mcp` in `mcp-e2e`, auth off and on |
| E10-REQ-09a, 09c | Render the chart with default, kind and EKS values | A `load-code` Job for kind only | Chart test |
| E10-REQ-09b | The MCP server with the switch off, then on | Two tools, then four | Unit test |
| E10-REQ-10 | Run `kind-up.sh` with `EVAL_ENABLED=1`. Render the chart with `scripts/eval_chart_changed.py`. | `code.enabled=false` reaches Helm in both paths. The render contains no `load-code` Job. | Script tests |
| E10-REQ-11a, 11b, 12 | On kind, use at least 20 committed questions, each with one expected path. Verify that the pin predates the question file. | At least 80% of the expected paths appear in the top 10. Report the real and control counts together. | `integrated-check` job and PR review of the question-file history |
| E10-REQ-13a, 13b | One code search on kind | The span in Tempo, with no source text | Trace test |
| E10-REQ-14 | A scratch import across the `core.code` boundary, each way | `lint-imports` fails | Negative test |
| INV-1 | The PR against its base | No diff in `eval/baseline.json`; the eval gate passes | Diff and `eval` job |
| INV-3 | The pin in `values.yaml` | It names ticketscope's own public repository | Review |

Verify: after `scripts/kind-up.sh`, an MCP client lists four tools, asks `search_code` "where are mentions and emails masked before publishing", and reads the masking module it returns with `get_code`.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-code-search/epic-code-search.md, sections Requirements and Boundaries
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-27, AD-28, AD-29, AD-30), and the two "Code search" sections after AD-30
- decision — docs/decisions/adr-context-map.md, section Why Code is a fifth context
- glossary — docs/glossary.md, section Code

## Notes

- Three tests assert exactly two tools today and change here: `tests/mcp/test_search_tool.py`, `tests/mcp/test_claude_desktop_replay.py` and `tests/unit/test_mcp_server.py` (AD-30).
- `tests/unit/test_import_linter_enforcement.py` asserts 10 contracts and also changes; the two new ones make 12.
- The slice changes `core`, `adapters` and `migrations`, so its PR runs the full eval, about 45 minutes.
- For this story, use the `E10-REQ-*` requirement ID as the last segment of each pytest criterion tag. For example, use `@pytest.mark.criterion("ticketscope--e10-s1--E10-REQ-01a")`. This is the story 10.1 exception to the repository’s `AC-<n>` suffix.
- The prototype in PR #69 is a design reference only; nothing is imported from it.
