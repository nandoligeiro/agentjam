# ADR 0023 — Cooperative execution control

Status: proposed.

Background runtime uses an optional controlled provider contract, a monotonic deadline derived from the existing fixed lease, and a repository check for persisted cancellation or lost ownership. Context and governance wrappers forward the same control while retaining authorization, audit and budget behavior. Existing synchronous providers receive checks before and after invocation; they cannot be forcibly interrupted by this contract. Control lookup errors stop controlled execution conservatively. No external replay is authorized.

ACP polls control during its asynchronous turn and awaits cancellation and existing local subprocess cleanup; Docker inherits the controlled path and its existing daemon cleanup. Cancellation during subprocess creation, descendant processes, daemon races and remote effects remain residual risks. Cleanup errors propagate, not successful termination. A local interruption is recorded as interrupted with unknown external outcome using the current fence. No new per-job timeout configuration; existing ACP timeout and fixed lease remain. SQLite control reads may block and delay polling; this is not a hard realtime deadline.

Tests use synthetic providers and asynchronous fixtures, not a real ACP executable or Docker daemon. Operator must verify real cleanup before deployment. Stop older processes before upgrading. #5 and #6 remain open.
