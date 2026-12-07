# ADR 0028 — Operator-authored durable goal orchestration

Status: proposed.

Goals contain objective, success criteria and an immutable sequential plan of 1–10 explicitly assigned agent steps. At most 100 goals per owner. The authenticated local operator creates and starts a goal; the worker reconciles active goals using persisted job state. The next step is atomically queued only after preceding submitted steps succeeded. Repeated start and concurrent reconciliation do not duplicate jobs. Existing runtime policy, profiles, budgets, audit, retry and cancellation govern each job. No provider is invoked by reconciliation and no model output is interpreted as a command.

Success criteria are descriptive operator review material, not automatic predicates. All successful steps lead to review; an explicit operator action marks the goal completed. Failed, interrupted or cancelled steps block progression. Stopping a goal prevents future steps but does not cancel existing jobs; use the runtime cancellation endpoint separately. No automatic replan, retry of blocked goals, output passing, goal-specific inference budget, parallel DAG, automatic agent selection or goal UI in this increment.

Multi-agent assignments are explicit operator-directed plan steps, separate from existing bounded parent-job delegation. Local single-operator trust assumptions remain. Existing manual delegation is unchanged and is not counted in the plan's ten-step limit. Reconciliation scans at most 100 actionable goals per tick. No distributed coordination beyond existing SQLite transactions. Stop older processes before upgrade. Issue #10 and production gates remain open.
