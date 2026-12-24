---
id: 1
type: spike
title: "Spike: search holds up over dozens of large Java repositories"
parent: epic-code-handover
covers: [E12-REQ-11, E12-REQ-12]
after: ["10.1"]
assignee: ""
refined: true
hitl: true
risk: high
---

# Spike: search holds up over dozens of large Java repositories

## Description

Does epic 10's design still find the right file when the index holds dozens of large Java repositories? If it does not, what has to change?

Why this is open:

- **Size.** Epic 10 indexes about 200 files. One Java codebase in the earlier spike had about 4,000, so 30 like it are about 120,000.
- **Quality.** Results already dropped with 209 files when questions used no words from the code (epic 10 test design). Test files took many of the top places.
- **No access.** The author cannot measure on the team's code, so public code has to stand in for it.

**Person's steps (hitl):** the author approves the repository list and its licences, writes the questions, and signs the decision.

## Approach

1. **Choose the set.** At least 30 public Java repositories under licences that allow this use, with at least 100,000 Java files in total. Mix services, libraries and build tools. Commit only names, licences and commits.
2. **Write the questions first.** At least 40, over at least 15 of the repositories, each with one right file. Use no identifiers or file names from the answer. Never edit one after its rank is seen.
3. **Load.** Record the time to clone and index, peak memory, and database size for tables and for the BM25 index.
4. **Measure four ways,** each with its control count: all files or without test files, and with or without the codebase named.
5. **Time the search.** Median and p95 with one client and with ten, with and without the codebase named. Check that a search that names a small codebase still returns 10 results, because the filter may apply after the index has picked its top results.
6. **Try dense search on the same questions,** only if keyword search misses the decision rule. Record embedding time on CPU, because the team may have no GPU.
7. **Compare Java parsers.** Check line ranges on 20 files by hand, the licence, image size, speed, and what each does with a file that does not parse.

**Time box:** three days.

**Decision rule:** keyword search alone is enough if, with the codebase named, at least 80% of the questions have the right file in the top 10, and p95 is under 2 s with ten clients. Both numbers are proposals for the author to accept before step 4. If either is missed, the findings recommend one change and show its numbers.

## Acceptance Criteria

1. **The set and the questions were fixed before any result** (E12-REQ-11)
   Verify: the commit that adds them is older than the first recorded run, and no question changed after it.
2. **Quality is known at size** (E12-REQ-11)
   Verify: the findings note has the real and control counts for each of the four ways, and says how often a test file took a top-10 place.
3. **Cost is known at size** (E12-REQ-12)
   Verify: the note has load time, peak memory, database size and search times, and proposes the volume and memory settings for 12.7.
4. **The decisions are recorded where the next stories read them** (E12-REQ-11, E12-REQ-12)
   Verify: the epic's Notes has dated Decision lines for the top-10 floor, the time limit, test files, dense search and the Java parser.

## Boundaries

- Must not change: anything under `src/`, `eval/` or the chart. Scripts stay out of the product code.
- Never commit, publish or upload the cloned code or an index of it.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-code-handover/epic-code-handover.md
- prior spike — `docs/code-corpus-feasibility.md` on branch `worktree-spike-code-corpus-feasibility` (PR #69)
