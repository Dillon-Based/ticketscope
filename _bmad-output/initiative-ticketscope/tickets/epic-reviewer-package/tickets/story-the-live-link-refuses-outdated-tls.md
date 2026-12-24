---
id: 4
type: story
title: "The live link refuses outdated TLS"
parent: epic-reviewer-package
covers: [E08-REQ-17]
context: [_bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md]
after: ["5.11"]
refined: true
hitl: false
risk: low
---

# The live link refuses outdated TLS

## Description

ticketscope's live site sits behind an AWS load balancer that ends the HTTPS connection. The load balancer uses AWS's old default policy, which still accepts TLS 1.0 and 1.1. This story makes it accept only TLS 1.2 and 1.3.

- **Why now:** the README is about to link the live site, and a reviewer may scan it.
- **What changes:** one setting on the load balancer, in the `platform` chart.
- **When it is proven:** the chart render shows the setting now; story 8.2 tries an old connection in the live window.

## Requirements

- **E08-REQ-17a — Policy set:** WHEN the `platform` chart renders for EKS, the HTTPS listener shall name a TLS policy that allows TLS 1.2 and 1.3 only.
- **E08-REQ-17b — Kind unchanged:** The kind render shall stay the same.

## Invariants & Boundaries

- Must not change: the certificate, the listeners, the route table, and the teardown order.
- Not here: the live check (story 8.2), and any AWS run.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E08-REQ-17a | The chart rendered with the EKS values | The HTTPS listener names the policy, and AWS's documentation lists only TLS 1.2 and 1.3 for it | Chart test and PR review |
| E08-REQ-17a | The rendered object | The installed controller's schema accepts it | `eks-gateway` job in `ci.yml` |
| E08-REQ-17b | The chart rendered with the kind values, before and after | No difference | Diff in the PR |

Verify: render the `platform` chart with the EKS values and find the TLS policy on the HTTPS listener.

## References

- parent — _bmad-output/initiative-ticketscope/tickets/epic-reviewer-package/epic-reviewer-package.md, section Requirements
- architecture — _bmad-output/initiative-ticketscope/architecture-ticketscope/architecture-ticketscope.md (AD-14, AD-25)
- finding — _bmad-output/initiative-ticketscope/deferred-work.md, the entry on `ELBSecurityPolicy-2016-08`

## Notes

- Merge it before the live window of story 6.7, so one window proves both.
- When it is done, add a resolution line to the entry in `deferred-work.md`.
