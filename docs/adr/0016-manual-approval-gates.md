# ADR 0016 — Single-use manual approval gates

Status: proposed.

## Decision
Provide authenticated operator endpoints for explicit manual approval requests, review, decision and separate execution. Only REQUIRE_APPROVAL permits creation. Bind the request to agent identity and instructions, original and fully enriched prompt, trusted capability, policy fingerprint and API instance via SHA-256. Review exposes the effective input to the authenticated operator; approval requires the matching digest. Recompute the snapshot on approval and execution; pass the exact verified effective prompt to the raw provider through the governed approval path, without a second context enrichment. Denied or unknown capabilities cannot be authorized.

Persist requests and decisions in SQLite; transitions use a conditional update under BEGIN IMMEDIATE and record approval lifecycle metadata in the same transaction. Consume before calling the provider; one approval cannot be reused even after failure. Audit execution uses approval ID as correlation ID. Approval expires 15 minutes after creation or at API restart (derived status). A consumed approval is not proof of success. Operator selects Request approval in Tasks and reviews/decides/executes in Operations.

## Limits and risks
Single API instance and single operator only. Approval is for provider invocation, not each action inside the provider. No background approval, job suspension/resumption, multi-user separation, automatic retry, cancellation of running work, live policy reload or tamper evidence. Original prompts are persisted in the private approval table; effective context is not persisted, but review exposes it to authenticated operators. No retention policy yet. A failed final write cannot undo effects; consumed approvals cannot be retried. Restart invalidates all pending/approved requests. Expiration is derived, not a separate persisted audit event. Context binding does not snapshot external filesystem or provider-side state. No corporate deployment until #5 release gates.

## Validation
Test authentication, deny, invalid digest, context mutation, rejection, expiry, restart, concurrent consumption, audit correlation and manual execution. CI and browser smoke test required.
