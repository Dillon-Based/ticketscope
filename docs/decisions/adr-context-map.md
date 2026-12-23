# ticketscope has four bounded contexts, and Corpus is the only one that speaks Jira

The layers in AD-1 (`core`, `contract`, `adapters`, `http`, `jobs`) are technical, so they say where code may import from but not which model a name belongs to. We decided to name four contexts, each with its own model and vocabulary, and to treat the layers as how a context is built, not as what it is. The reason is that one word already means different things in different places: "kind" is the body shape of an issue, the issue type from Jira, and the score kind of a mode; "duplicate" is an outcome, a link and a cluster; "hit" is a ranked issue in the API and a cluster member in eval. This is a map of the system as it stands, with the moves that follow from it listed under Consequences. It changes no behavior and no baseline.

## The contexts

| Context | It answers | Its model | Where it lives today |
|---|---|---|---|
| **Corpus** | What is in the snapshot, and what do we derive from each issue? | `SnapshotIssueV2`, `DuplicateLink`, `Outcome`, body shape (`Kind`), duplicate target, duplicate cluster, `derivation_version` | `core/snapshot`, `core/derive`, `core/pairs` (cluster part), `jobs/ingest`, `jobs/load`, `jobs/migrate`, `adapters/jira_dump`, `adapters/release` |
| **Retrieval** | Which issues are most similar to this text? | `Retriever`, `Mode`, `Scored` (a hit), `ScoreKind`, RRF, `exclude` | `core/modes`, `core/ports`, `core/model`, `adapters/postgres`, `adapters/embedder`, `adapters/embedding_asset` |
| **Evaluation** | How well does Retrieval find duplicates, and may this change merge? | `Pair`, relevant set, Recall@k, MRR@10, baseline, floor | `core/pairs` (pair part), `jobs/eval` |
| **Access** | Who may ask, and in what wire shape? | `/v1` contract, bearer token, audience, MCP tool | `contract`, `http`, `mcp`, `apiclient` |

## Relationships

- **Corpus to Retrieval: Published Language, Retrieval conforms.** The snapshot schema (`snapshot/schema-v2.json`) is the published language and `load` is the only writer (AD-7). Retrieval reads the loaded tables and never recomputes `kind` or `outcome` (AD-8).
- **Corpus to Evaluation: Customer/Supplier.** Evaluation needs the duplicate cluster, which exists only in the snapshot (see `adr-hit-is-the-whole-duplicate-cluster.md`), so Corpus supplies it through the pairs file. A change to the cluster rule is a Corpus change that forces a reload and a new baseline.
- **Evaluation to Retrieval: Conformist.** Eval runs Retrieval's registry through the same `Retriever` port the API uses, and takes the modes as they are. It has no model of its own for retrieval.
- **Access to Retrieval and Corpus: Open Host Service.** `/v1` is the one wire contract (AD-20) and MCP mirrors it (AD-5). Access translates the Corpus names it exposes (`IssueKind`, `OutcomeStatus`) at the edge.
- **Jira to Corpus: Anti-Corruption Layer.** `adapters/jira_dump` and `jobs/ingest` turn the Public Jira Dataset into the identity-free snapshot. Nothing past this point may hold a person identifier.
- **Postgres, the embedding model and OAuth** are Generic or Supporting: each stays behind a port or a thin adapter and carries no domain rule.

## Core Domain

Retrieval quality for finding a duplicate is the Core Domain, with Corpus derivation (`kind`, `outcome`, the duplicate cluster) as its input and Evaluation as how we know. Access, deployment and telemetry are Supporting or Generic.

## Where the map and the code disagree

These are the gaps the map exposes. They are listed, not fixed here.

1. **Jira vocabulary is inside `core`.** `RESOLUTION_OUTCOME` (including entries such as `resolved at apache`), `MOJANG_BROWSE_URL`, `KEY_PATTERN` and `SnapshotIssueV2` are Corpus, and they sit beside the neutral model that Retrieval imports.
2. **`core/pairs.py` serves two contexts.** `duplicate_clusters` is Corpus; `Pair`, `derive_pairs` and the pairs file are Evaluation.
3. **The same name is spelled in several places.** `Kind`, `OutcomeStatus` and `OutcomeSource` are declared in `core/model.py` and again in `contract/search.py` (which may import only pydantic, so it cannot share them), and `ScoreKind` likewise.
4. **Ubiquitous language has collisions** (the three meanings of "kind", "duplicate" and "hit" above).

## Consequences

`Mode.available` stays in Retrieval: the API calls it to decide which modes it serves (`http/app.py`) as well as eval, so it is a Retrieval question that two contexts ask.

- New code states its context. A module that needs a name from two contexts goes through the owner's public type, not its internals.
- The follow-ups, each its own story: move the Jira-specific constants and `SnapshotIssueV2` under a `core` Corpus package or a `jira` translation module; split `core/pairs.py`; rename `Kind` (candidates: `BodyShape`) and `Scored` (to `Hit`); add a glossary. Renaming `Kind`'s values or the derivation changes `derivation_version` and so needs a reload and a new baseline; renaming the Python type alone does not.
- Import-linter contracts for the four contexts are possible only after the moves above, so we do not add them yet. AD-1's layer contracts stay as they are.
- This ADR is a proposal until the person who owns the architecture spine accepts it; on acceptance, AD-1 gets a pointer to it.
