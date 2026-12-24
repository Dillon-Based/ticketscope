---
type: epic
title: "Another team indexes its own private repositories without the author"
parent: initiative-ticketscope
covers: [R15]
okrs: []
invariants: [INV-1, INV-2, INV-3]
sources:
  - _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md
  - docs/decisions/adr-context-map.md
companions: []
after: []
refined: false
risk: high
---

# Another team indexes its own private repositories without the author

## Description

The author will hand ticketscope's code search to another team. That team has dozens of large repositories, mainly Java. They are private, and the author has no access to them. So the team must install the service, add its repositories, keep them current and judge the results alone, and the author must prove all of that beforehand on public code.

Epic 10 gives the search, the two tools and a codebase name on every file. It loads one public Python codebase from a pin set by hand. This epic replaces each part of that which does not survive the handover.

## Outcome

A person who is not the author installs the service, adds a private Java repository and gets a right answer from it through an MCP client, using only the runbook.

## Invariants

- **INV-1 — Their code stays with them:** Source text, repository names, file paths and access tokens shall never leave the team's installation, except in answers to an admitted MCP or API client.
- **INV-2 — Issues and eval do not move:** This epic shall leave issue search and `eval/baseline.json` unchanged.
- **INV-3 — Public code only in this project:** The author's repository, CI and published images shall hold no code from the team and no index of it. Tests use public repositories whose licences allow it.

## Requirements

- **E12-REQ-01 — Repository list:** The service shall read the repositories to index from one configuration list. Each entry has a name, a git URL, a branch, folders and file types.
- **E12-REQ-02 — Any git host:** `load-code` shall fetch over plain `git` and call no API of a particular host.
- **E12-REQ-03 — Private access:** `load-code` shall read its token from a Kubernetes Secret that the team creates, and needs read access only.
- **E12-REQ-04 — Token stays secret:** The token shall appear in no log line, span, error message, database row or process argument.
- **E12-REQ-05 — Refresh:** WHEN the scheduled job runs, it shall bring each repository to its branch's latest commit and re-index only the files that changed.
- **E12-REQ-06 — One failure is one failure:** IF one repository cannot be fetched or indexed, THEN the job shall keep that repository's previous index, load the others, and report the failure by name.
- **E12-REQ-07 — Removal:** WHEN a repository leaves the list, the next run shall delete its files, excerpts and version.
- **E12-REQ-08 — Java excerpts:** `load-code` shall give a Java file one excerpt for each method, constructor and type, with correct line ranges.
- **E12-REQ-09 — Other languages:** `load-code` shall give a file it cannot parse excerpts of fixed line windows, so that a match is never shown as the file's first lines.
- **E12-REQ-10 — Find the repository:** The MCP server shall offer a tool that lists the codebases with their commit and the time they were loaded.
- **E12-REQ-11 — Quality at size:** On the public test set, search shall meet the top-10 floor that the spike proposes and the author accepts.
- **E12-REQ-12 — Speed at size:** On the public test set, a code search shall answer within the MCP server's API timeout (10 s today) with room that the spike sets.
- **E12-REQ-13 — Self-check:** WHEN the team runs the self-check with its own question file, it shall print the top-10 count, the control count, timings and error counts, and no source text, path, question or repository name.
- **E12-REQ-14 — Code search alone:** The service shall install and become Ready with code search only, with no issue corpus.
- **E12-REQ-15 — Nothing of the author's:** The installation shall need no account, domain, registry, bucket or sign-in provider that belongs to the author.
- **E12-REQ-16 — Runbook:** The runbook shall cover install, adding and removing a repository, token rotation, a failed load, sizing, backups, upgrade and uninstall.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **12.1** | Spike: dozens of large public Java repositories, measured | E12-REQ-11, E12-REQ-12 | INV-3 | none |
| **12.2** | Tracer: two listed repositories, one private, searched together | E12-REQ-01 to E12-REQ-04, E12-REQ-10 | INV-1, INV-2 | none |
| **12.3** | Java excerpts, and line windows for the rest | E12-REQ-08, E12-REQ-09 | INV-2 | none |
| **12.4** | Scheduled refresh, failure isolation, removal | E12-REQ-05 to E12-REQ-07 | INV-1 | none |
| **12.5** | Quality and speed at size | E12-REQ-11, E12-REQ-12 | INV-2, INV-3 | none |
| **12.6** | The self-check the team runs | E12-REQ-13 | INV-1 | none |
| **12.7** | The package: code only, nothing of the author's, runbook | E12-REQ-14 to E12-REQ-16 | INV-1 | none |
| **12.8** | Rehearsal by someone else, and the epic closes | all | INV-1, INV-2, INV-3 | none |

## Done when

- A person who is not the author completes the rehearsal from the runbook alone, on a clean cluster, with a private Java repository.
- The public test set meets the accepted top-10 floor and time limit, with the control count beside it.
- A search of logs, spans, the database and the self-check output finds no token, and the self-check output holds no source, path, question or repository name.
- `eval/baseline.json` is byte-identical to the PR base revision (INV-2).

## Boundaries

- Non-goal: the author operating, seeing or debugging the team's installation directly.
- Non-goal: an API or tool that adds a repository. The list is configuration; a service that fetches any URL it is given needs its own access control.
- Non-goal: a different set of visible repositories for each user (see Open questions).
- Non-goal: linking to the team's ticket tracker or log store.
- Non-goal: running in the 2026-12-31 version. The initiative's deadline work comes first.
- Touch point: the team's git host — read only, through the team's own token; owner: the team
- Touch point: public Java repositories — cloned to the author's machine for tests, never republished; owner: epic-code-handover

## References

- parent — _bmad-output/initiative-ticketscope/initiative-ticketscope.md, section Requirements (R15)
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-27 to AD-30)
- prior epic — _bmad-output/initiative-ticketscope/tickets/epic-code-search/epic-code-search.md
- evidence — `docs/code-corpus-feasibility.md` on branch `worktree-spike-code-corpus-feasibility` (PR #69): Java, one codebase

## Notes

- Decision: the handover is its own epic, and story 10.1 names the codebase in its keys and tools first (user, 2026-12-24).
- Fact: dozens of repositories, large, mainly Java, private, and the author has no access (user, 2026-12-24).
- Fact: the only Java evidence is one codebase of 3,300 to 4,100 files. A changed file was in the top 10 for 53% of issues, where a version changed 40 files or fewer (PR #69).
- Fact: 14 plain-words questions over 209 Python files put the right file in the top 10 for 8, and for 12 without the test files (epic 10 test design, ranking probe). More files can only make the top 10 harder to reach, so search quality is this epic's largest risk.
- Constraint found in the code (2026-12-24): `/readyz` returns 503 with no issue corpus; the app image has no `git`; the database volume is 1Gi and Jobs are limited to 512Mi; database backups will hold the team's source.
- Design left open: AD-28 pins a commit and digest by hand and AD-1 lets `core` import only the standard library and pydantic, so a Java parser needs a place outside `core`. An architecture pass after 12.1 settles both, before 12.2 is planned.
- Assumption: the team runs Kubernetes and can create Secrets. If not, 12.7 changes.
- Open question: may source code be stored in this database and its backups, under the team's rules? Owner: the team. It blocks the handover, not the build.
- Open question: may everyone who can sign in see every indexed repository? This epic assumes yes. If not, access by repository is a separate epic. Owner: the team.
- Open question: which git host, does it use a private certificate authority, and can the cluster reach it? Can the cluster pull images from outside? Owner: the team.
- Open question: which sign-in provider will protect the MCP server? It must work as an external authorisation server (AD-5). Owner: the team.
- Open question: the repository has no licence file, so another team has no stated right to use it. Which licence? Owner: the author. It blocks the handover.
