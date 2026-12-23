---
runScope: 'story'
runKey: 'story-ticketscope--e6-s4'
testMode: 'expand'
testEntry: 'bmad-tea-automate'
workflowStatus: 'completed'
lastStep: 'step-04-validate-and-summarize'
storyId: '6.4'
storyKey: 'ticketscope--e6-s4'
---
# Automation summary, story 6.4 (expand, autonomous)

- Existing tests/unit/test_chart_auth.py (15 tests) already covers the render criteria: auth off by default, env reaching mcp, refusals, no Secret, no stub on EKS/default, fixed route table.
- Added tests/unit/test_chart_stub_issuer_runs.py (3 tests, AC-1): the rendered ConfigMap script equals files/stub-issuer.py; the script runs as a subprocess and the real TokenVerifier/KeyCache accept its minted token and refuse a wrong-audience one; the running stub serves public key material only, discovery matching the issuer, and 404s the rest.
- Result: 18 passed in the two chart-auth files, stable over 3 runs; ruff and pyright clean.
- This test expansion changed only the test suite.
- Not covered: kind cluster and charts CI job (need cluster; story 5).
