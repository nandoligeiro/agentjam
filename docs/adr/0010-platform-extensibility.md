# ADR 0010 — Generic core and optional specializations

Status: proposed.

## Context
AgentJam needs reusable execution infrastructure while supporting concrete use cases such as predictive AIOps. A domain-specific core would constrain future agents and create vendor coupling.

## Decision
- Core defines generic public contracts for lifecycle, jobs, schedules, tools, context, memory, policy and platform telemetry. It must not import vendor adapters or extension packages.
- Integrations implement contracts for external providers and systems. Composition roots explicitly wire enabled integrations; disabled integrations require no credentials or network access.
- Extensions depend on public contracts and compose integrations, skills, workflows and optional views. AIOps owns external telemetry semantics, forecasting, risk correlation and backtesting; these are not mandatory core features.
- Distributions select approved capabilities and configuration. Configuration cannot grant execution authority or bypass policy.
- The generic Operations workspace reports AgentJam execution health. Extension-specific monitoring views must be optional and clearly distinguish external system health from platform health.
- Preserve the modular monolith and existing API compatibility. Do not introduce dynamic untrusted plugin loading or a new service solely to enforce this conceptual boundary.

## Migration
The existing experimental AWS alarm collector and alarm-shaped observation contract are transitional. Generalize the tool result envelope and separate AWS semantics into an integration incrementally, retaining compatibility for the existing observations API until a documented migration. No code relocation is implied by this ADR. Introduce extension registration only when a concrete use case requires it.

## Acceptance for future delivery
Core runs with mock tools and no external integration enabled. Dependency tests reject core imports of vendor or extension packages. AIOps can be disabled without affecting generic agent workflows. Extension actions obey the same authorization, isolation, audit and budget controls as core actions. No real external integration before approved permissions and security gates. Add tests for contract compatibility, disabled capabilities and failure isolation.

## Trade-offs
Additional contracts and mapping cost; avoid speculative abstractions. Start with explicit registration and fixture-based tests. Versioned extension SDK, packaging and UI contribution API remain future decisions.
