# ADR 0043 — Policy-aware tasks and inline manual approval

Status: accepted.

## Context
A user previously saw both Run task and Request approval regardless of effective policy and had to switch to Operations to review and execute an approval.

## Decision
Read the effective agent/provider policy before presenting one primary task action. Unknown and mismatched snapshots disable submission; the API remains authoritative. Keep the current draft when policy blocks submission. For approval-required tasks, use existing distinct create, review, decision and execute endpoints, verify that the review matches the approval, present exact instructions and effective prompt, and require explicit separate approval and execution. A missing review can be retrieved again without creating another request. Unconfirmed mutations are not automatically retried and lead to Operations and task-history reconciliation. Preserve the workspace-wide Operations approval queue and all server-side digest, policy, budget, audit and expiration controls.

## Consequences
No backend authorization or new provider capability. UI snapshots are advisory and can become stale; policy and context are rechecked at the server. Inline state is not persisted in the browser; leaving the view does not cancel an approval, and users may recover existing requests from Operations. Full browser acceptance and real provider validation remain outstanding.
