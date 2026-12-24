# Glossary

The words ticketscope uses, one meaning each, grouped by the context that owns them (`docs/decisions/adr-context-map.md`). Where code or docs still use a word differently, the last column says so. A word that appears in two contexts is listed in both, with the difference.

## Corpus

| Term | Means | Code | Watch for |
|---|---|---|---|
| **Issue** | One bug-tracker issue from the Mojang project. Identified by `number`. | `SnapshotIssueV2`, `IssueRecord` | Join on `number`, never on `key`. |
| **Number** | The integer Jira id of an issue. The identity. | `number` | |
| **Key** | The display id, such as `MCL-123`. Not an identity. | `key`, `is_issue_key` | Never a join column. |
| **Snapshot** | The frozen, masked, compressed JSONL of every in-scope issue, one version per Release, `snapshot-YYYY.MM.N`. The source of truth. | `snapshot/`, `SnapshotIssueV2` | A published snapshot Release is never overwritten. |
| **Corpus** | What `load` put in Postgres from one snapshot. Read-only for everyone but `load`. | `corpus_meta`, `CorpusStore` | "Snapshot" is the file; "corpus" is the loaded tables. |
| **Resolution** | Jira's own closing label, free text, such as `Won't Fix`. Input only. | `resolution` | Not an outcome. |
| **Outcome** | What became of an issue, one of `fixed`, `duplicate`, `not_planned`, `stale`, `answered`, `unknown`, computed once at load from the resolution. | `Outcome`, `OutcomeStatus`, `derive_outcome` | Never recompute in api, page or eval. |
| **Body shape** | Whether an issue body is mostly prose (`short`) or mostly logs and stack traces (`log_heavy`), computed once at load from a score against a threshold. | `Kind`, `derive_kind`, `kind_score` | **Code and docs call this "kind".** It is not Jira's issue type and not a score kind. See Open items. |
| **Issue type** | Jira's own category of an issue (Bug, Question, Support). | `issue_type` | Input only; never shortened to "kind". |
| **Duplicate link** | A Duplicate-type link between two issues, read from one side as `duplicates` or `duplicated_by`. | `DuplicateLink` | A link is not an outcome. |
| **Duplicate target** | For an issue whose outcome is `duplicate`, the one issue it duplicates: the lowest-numbered `duplicates` link, else the lowest either way. | `duplicate_target` | One rule, in `core` (AD-26). |
| **Duplicate cluster** | A connected component of the in-subset duplicate links, in both directions. A singleton is a cluster of one. | `duplicate_clusters` | The unit of relevance in Evaluation. |
| **Derivation version** | The version of the kind and outcome rules. A change forces a reload and a new baseline. | `derivation_version` | |
| **Preprocessing version** | The derivation version plus how search text and embedding text are built. | `preprocessing_version` | Recorded in `corpus_meta`. |
| **Masking** | Removing person identifiers, mentions, emails and secrets before anything is committed or published. | `jobs/ingest/mask.py` | Masked ids count as person identifiers. |

## Retrieval

| Term | Means | Code | Watch for |
|---|---|---|---|
| **Query** | The text a search starts from. In Evaluation, an issue's title and description. | `query` | In Evaluation "query" also names the issue it came from (`Pair.query`). |
| **Mode** | One way to rank issues against a query: `keyword`, `dense` or `hybrid`. | `Mode`, `REGISTRY`, `ModeName` | Not a "mode" of the service. |
| **Retriever** | The port one mode implements: query, `k` and an exclude set in; ranked hits out. | `Retriever` | |
| **Hit** | One issue returned for a query, with its score and rank. | `Scored` | **The type is named `Scored`; the ADR and API docs say "hit".** Not a cluster member (see Evaluation). |
| **Score** | A hit's number, higher is better, comparable only inside one result list. | `Scored.score` | Never compare across modes. |
| **Score kind** | The scale of a mode's scores: `bm25`, `cosine` or `rrf`. | `ScoreKind` | Not the body shape. |
| **Exclude** | Issue numbers that may not appear in a result, so the query's own issue does not find itself. | `exclude` | Over-fetch by its size so it never costs a slot. |
| **Keyword (BM25)** | Lexical ranking inside Postgres. | `keyword_search` | |
| **Dense** | Cosine ranking over stored embeddings of title and body, cut to a fixed length. | `dense_search`, `embedding_text` | |
| **Hybrid** | Keyword and dense fused by reciprocal rank fusion, equal weights. | `HybridRetriever`, `RRF_K` | |
| **Embedding model** | The model that turns text into vectors. Stays behind a port. | `Embedder`, `embedding_model_id` | A different model is a different corpus load. |

## Code

The context that holds code search. Not built yet; these are the names to build with (spine AD-27 to AD-30).

| Term | Means | Code | Watch for |
|---|---|---|---|
| **Codebase** | A repository, and the folders and file types in it, that code search covers. It has a short name. | `code_meta.codebase` | Not "code corpus": a corpus is loaded issues. |
| **Code version** | The full commit SHA one codebase's loaded files came from. | `code_version`, `code_meta` | Not `corpus_version`, and not the version of ticketscope that is running. |
| **Source file** | One file of the codebase at the code version, identified by its codebase and path. The unit that is ranked. | `SourceFile`, `code_file` | A path means nothing without its codebase and code version. |
| **Excerpt** | A line range of a source file, usually one function, method or class, shown to explain a hit. | `Excerpt`, `code_excerpt` | Not ranked. Not a "chunk" or "snippet". |
| **Code hit** | One source file returned for a query, with its rank, score and best excerpt. | `CodeHit` | Not a Retrieval hit, which is an issue. |
| **Terms** | The words of a text after identifiers are split on camelCase and snake_case. The same rule for files and queries. | `code_terms` | |
| **Code index version** | The version of the term and excerpt rules. A change forces `load-code` to reload. | `code_index_version` | Separate from the preprocessing version; never moves the baseline. |
| **Top-10 check** | The CI test that the right file is among the first ten code hits for enough of its queries. | `tests/integrated` | Not Recall@10 and not part of the gate or the baseline. |

## Evaluation

| Term | Means | Code | Watch for |
|---|---|---|---|
| **Pair** | One labelled query: a duplicate issue, the issue it duplicates, its body shape, and its relevant set. | `Pair`, `derive_pairs` | |
| **Relevant set** | The query's duplicate cluster minus the query. | `Pair.relevant` | |
| **Hit at k** | A query where any relevant member is in the top `k`. | `score.py` | **A different sense of "hit" from Retrieval's.** Say "hit at k" here. |
| **Recall@k** | The share of queries that are a hit at `k`, for `k` of 1, 5, 10. | `recall@1/5/10` | |
| **MRR@10** | Mean reciprocal rank of the first relevant member, 0 past rank 10. | `mrr@10` | |
| **Baseline** | The committed results of a CI run, the reference the gate compares to. Never hand-written. | `eval/baseline.json` | CI output only. |
| **Floor** | A per-body-shape minimum the gate enforces, with a dated reason on record. | `kind_floor_decision` | |
| **Gate** | The check that fails a PR whose eval results regress against the baseline. | `jobs/eval/gate.py` | |

## Access

| Term | Means | Code | Watch for |
|---|---|---|---|
| **`/v1`** | The one wire contract, additive within the version. | `contract/search.py` | |
| **MCP tool** | A `/v1` search or read, offered to a model. A resource server only. | `mcp/` | |
| **Audience** | The resource a bearer token is minted for, and the one the MCP server accepts. | `AuthConfig`, `metadata_url` | |
| **Bearer token** | The credential a caller presents; verified against the issuer's keys. | `TokenVerifier` | |

## How to talk about the project

- "A personal project, deployed and operated on Kubernetes." Not "production".
- A **Release** is a published snapshot or embeddings asset on GitHub. Each publish is the next `snapshot-YYYY.MM.N`.

## Open items

Decisions this glossary needs and does not make.

1. **Rename `Kind`.** "Kind" is the body shape in code, the README results table and the baseline JSON, and it collides with issue type and score kind. Renaming the Python type is cheap; renaming the baseline key or the table column changes `eval/baseline.json`, which is CI output, so it needs a new baseline PR. Decide whether to rename only the type.
2. **Rename `Scored` to `Hit`,** and name Evaluation's sense "hit at k" everywhere.
3. **`Pair.query` is an issue number,** while "query" elsewhere is text. Candidate: `Pair.query_issue`.
4. **Check the definitions against the architecture spine** (AD-n). They come from reading the code and one ADR, and the load job, Postgres adapter and MCP server were not read in full.
