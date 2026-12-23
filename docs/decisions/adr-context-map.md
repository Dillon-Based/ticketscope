# ticketscope has five bounded contexts, and Corpus is the only one that speaks Jira

The layers in AD-1 (`core`, `contract`, `adapters`, `http`, `jobs`) are technical, so they say where code may import from but not which model a name belongs to. We decided to name five contexts (four in the code today, and Code, which holds code search and is not built yet), each with its own model and vocabulary, and to treat the layers as how a context is built, not as what it is. The reason is that one word already means different things in different places: "kind" is the body shape of an issue, the issue type from Jira, and the score kind of a mode; "duplicate" is an outcome, a link and a cluster; "hit" is a ranked issue in the API and a cluster member in eval. This is a map of the system as it stands, with the moves that follow from it listed under Consequences. It changes no behavior and no baseline.

## The contexts

| Context | It answers | Its model | Where it lives today |
|---|---|---|---|
| **Corpus** | What is in the snapshot, and what do we derive from each issue? | `SnapshotIssueV2`, `DuplicateLink`, `Outcome`, body shape (`Kind`), duplicate target, duplicate cluster, `derivation_version` | `core/snapshot`, `core/derive`, `core/pairs` (cluster part), `jobs/ingest`, `jobs/load`, `jobs/migrate`, `adapters/jira_dump`, `adapters/release` |
| **Retrieval** | Which issues are most similar to this text? | `Retriever`, `Mode`, `Scored` (a hit), `ScoreKind`, RRF, `exclude` | `core/modes`, `core/ports`, `core/model`, `adapters/postgres`, `adapters/embedder`, `adapters/embedding_asset` |
| **Evaluation** | How well does Retrieval find duplicates, and may this change merge? | `Pair`, relevant set, Recall@k, MRR@10, baseline, floor | `core/pairs` (pair part), `jobs/eval` |
| **Code** | Which files of this codebase is this text about, and what do they say? | codebase, code version, source file, excerpt, code hit, term splitting | Not built. Planned: `core/code`, `adapters/code_postgres`, `jobs/load_code` |
| **Access** | Who may ask, and in what wire shape? | `/v1` contract, bearer token, audience, MCP tool | `contract`, `http`, `mcp`, `apiclient` |

## Relationships

- **Corpus to Retrieval: Published Language, Retrieval conforms.** The snapshot schema (`snapshot/schema-v2.json`) is the published language and `load` is the only writer (AD-7). Retrieval reads the loaded tables and never recomputes `kind` or `outcome` (AD-8).
- **Corpus to Evaluation: Customer/Supplier.** Evaluation needs the duplicate cluster, which exists only in the snapshot (see `adr-hit-is-the-whole-duplicate-cluster.md`), so Corpus supplies it through the pairs file. A change to the cluster rule is a Corpus change that forces a reload and a new baseline.
- **Evaluation to Retrieval: Conformist.** Eval runs Retrieval's registry through the same `Retriever` port the API uses, and takes the modes as they are. It has no model of its own for retrieval.
- **Access to Retrieval and Corpus: Open Host Service.** `/v1` is the one wire contract (AD-20) and MCP mirrors it (AD-5). Access translates the Corpus names it exposes (`IssueKind`, `OutcomeStatus`) at the edge.
- **Access to Code: Open Host Service.** The same `/v1`, with its own endpoints and version field; two more MCP tools mirror them.
- **Git to Code: Anti-Corruption Layer.** `jobs/load_code` turns a pinned commit into source files and excerpts. Nothing past it knows about archives or repositories, beyond the code version it reports.
- **Code to Corpus, Retrieval and Evaluation: Separate Ways.** They share no type, table or version. Both rank text with BM25 in the same Postgres, which is shared infrastructure and not a shared model.
- **Jira to Corpus: Anti-Corruption Layer.** `adapters/jira_dump` and `jobs/ingest` turn the Public Jira Dataset into the identity-free snapshot. Nothing past this point may hold a person identifier.
- **Postgres, the embedding model and OAuth** are Generic or Supporting: each stays behind a port or a thin adapter and carries no domain rule.

## Core Domain

The Core Domain has two parts: finding the issues a problem duplicates, and finding the code it is about. For issues, that is Retrieval quality, with Corpus derivation (`kind`, `outcome`, the duplicate cluster) as its input and Evaluation as how we know. For code, it is the Code context's ranking, terms and excerpts, with the top-10 check as how we know. Access, deployment and telemetry are Supporting or Generic.

Code is Core by the author's decision (2026-12-23), not because the first slice is already strong: it is keyword search over one small codebase. Being Core means its rules live in `core/code` and get the same care as Retrieval's, and that its measure should grow past a top-10 check. Fetching the pinned commit and storing the files stay Supporting. The two parts stay separate contexts; linking a ticket to the code that fixed it is what would join them.

## Why Code is a fifth context (decided 2026-12-23)

Retrieval sounds general, but its model is about issues: a hit holds an `IssueRecord`, and `exclude` is a set of issue numbers. Code differs in each thing that defines a context:

| | Issues | Code |
|---|---|---|
| Identity | `number` | path, within one commit |
| Lifecycle | a frozen snapshot | a new version with each push |
| Relevance | the duplicate cluster | the file that answers the question, in the top 10 |

- **Rejected: a `code` mode in Retrieval's registry.** Every hit would become "an issue or a file", and eval, which runs every mode in the registry, would score it against duplicate issues.
- **Rejected: two contexts, as Corpus and Retrieval are two.** Code has five concepts and one way to rank. Reconsider with dense search or several codebases.
- **Not decided: log queries.** Mapping a pasted log to files and lines depends on Code but may need its own vocabulary.

It is a model boundary, not a service: it runs in the existing `api` and `mcp` processes, plus one job. The design is in the architecture spine, AD-27 to AD-30; its details are still proposed.

## Where the map and the code disagree

These are the gaps the map exposes. They are listed, not fixed here.

1. **Jira vocabulary is inside `core`.** `RESOLUTION_OUTCOME` (including entries such as `resolved at apache`), `MOJANG_BROWSE_URL`, `KEY_PATTERN` and `SnapshotIssueV2` are Corpus, and they sit beside the neutral model that Retrieval imports.
2. **`core/pairs.py` serves two contexts.** `duplicate_clusters` is Corpus; `Pair`, `derive_pairs` and the pairs file are Evaluation.
3. **`core/modes.py` holds an Evaluation concern.** `Mode.available` exists so eval can skip a mode; that is Evaluation's question, not Retrieval's.
4. **The same name is spelled in several places.** `Kind`, `OutcomeStatus` and `OutcomeSource` are declared in `core/model.py` and again in `contract/search.py` (which may import only pydantic, so it cannot share them), and `ScoreKind` likewise.
5. **Ubiquitous language has collisions** (the three meanings of "kind", "duplicate" and "hit" above).

## Consequences

- New code states its context. A module that needs a name from two contexts goes through the owner's public type, not its internals.
- The follow-ups, each its own story: move the Jira-specific constants and `SnapshotIssueV2` under a `core` Corpus package or a `jira` translation module; split `core/pairs.py`; rename `Kind` (candidates: `BodyShape`) and `Scored` (to `Hit`); add a glossary. Renaming `Kind`'s values or the derivation changes `derivation_version` and so needs a reload and a new baseline; renaming the Python type alone does not.
- Import-linter contracts for the four contexts are possible only after the moves above, so we do not add them yet. AD-1's layer contracts stay as they are.
- This ADR is a proposal until the person who owns the architecture spine accepts it; on acceptance, AD-1 gets a pointer to it.
- Code's package starts out separate, so it does not wait for the moves above. The linter contract for it can ship with the first slice, and the later contracts then cover five contexts, not four.
