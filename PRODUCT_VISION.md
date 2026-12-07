# AgentJam — Open Infrastructure for Persistent AI Agents

**Build. Run. Observe. Govern.**

## Mission
Provide a local-first, modular platform for building, running, observing and governing persistent AI agents across domains and model providers. Agents can perform authorized work independently of interactive sessions, using durable state, deterministic tools and model inference when needed.

## Product boundaries
The Core owns agent lifecycle, task execution, scheduling, context, memory, skill and tool contracts, governance, orchestration and platform observability. Integrations adapt external systems to those contracts. Optional extensions compose capabilities into domain-specific workflows. Distributions configure branding, skills, policies and enabled capabilities without granting permissions by themselves.

Predictive AIOps is one optional specialization, alongside software engineering, architecture, security, research and business-domain agents. It is not the product definition. Dynatrace, CloudWatch, Elasticsearch and ingress telemetry are optional integrations. External service monitoring is distinct from observability of AgentJam itself.

## Principles
- Provider-neutral contracts; no mandatory model or telemetry vendor.
- Deterministic-first execution; inference only where useful.
- Durable, recoverable execution and explicit state.
- Least privilege, enforceable isolation, explicit approvals and auditable actions.
- Evidence, provenance and measurable outcomes over unsupported model claims.
- Generic upstream; private downstream configuration and data.
- Operations-first workspace with optional extension views, no mandatory domain-specific UI.

## Non-goals
Replacing existing monitoring systems, requiring a particular cloud, embedding company-specific workflows, unrestricted autonomous execution, or claiming production-grade security before validation.

## Delivery
The current local MVP remains experimental. Prioritize security (#5), runtime reliability (#6), governed tools (#14) and reusable extension contracts before activating real integrations. Predictive AIOps (#18) is a reference use case in shadow/read-only mode. Measure core reliability independently from extension outcomes. See ADR 0010 for dependency rules.


## Enterprise adoption
Enterprise release eligibility is evidence-driven, not feature-driven. Follow [enterprise release gates](docs/enterprise/RELEASE_GATES.md). The local developer preview, controlled pilot and enterprise production tracks have distinct acceptance criteria. The optional AIOps extension does not waive core release gates.
