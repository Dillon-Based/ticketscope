---
runScope: 'epic'
runKey: 'epic-7'
workflowStatus: 'completed'
totalSteps: 5
stepsCompleted: ['step-01-detect-mode', 'step-02-load-context', 'step-03-risk-and-testability', 'step-04-coverage-plan', 'step-05-generate-output']
lastStep: 'step-05-generate-output'
nextStep: ''
lastSaved: '2026-12-23'
---

# Test design progress: epic 7

## Step 1: Mode

Epic-level, because the run named epic 7 (`epic-grafana-dashboard`). No earlier checkpoint existed. The refined epic and its two stories were read from `worktree-epic-7-slice` (`96e56b0`), which was not on `main`.

## Step 2: Context

- Stack: backend (Python, Helm). No browser exploration: no dashboard exists yet.
- Contract-testing fragments not loaded: the repository has no Pact artifacts.
- Input documents are listed in the plan's frontmatter.
- Gaps in existing coverage: nothing tests metrics; the teardown deletes volume claims in the app namespace only; the chart-repository test does not cover `scripts/eks-crds.sh`.
- A local probe of the pinned collector with Prometheus settled the metric behaviour. Its results are in the plan's Appendix.

## Step 3: Risks

Eight risks. Three score 6: R-003 (buckets merge dense and hybrid), R-004 (first events invisible), R-007 (Prometheus on nodes whose memory limits are near or over 100%). Three score 4: R-002, R-006, R-008. Two score 2: R-001, R-005. Seven clarifications, C-1 to C-7, all decided by the PO on 2026-12-23.

## Step 4: Coverage

55 scenarios: P0 7, P1 37, P2 11, P3 0. About 28 to 54 hours, plus one live window.

## Step 5: Output

- Execution mode: sequential, one document.
- Written: `test-design-epic-7.md`. The run changed no epic or story file. After the PO's decisions on 2026-12-23, the epic Notes and both stories were updated.
- Table checks passed: unique risk IDs, score equals probability times impact, one coverage row per risk, scenario counts equal to their totals.
