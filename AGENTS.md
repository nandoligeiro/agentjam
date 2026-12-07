# Engineering rules
Keep modules independent and expose public contracts. Domain code must not import infrastructure. Add tests for every behavioral change. Never include company-specific data, credentials, policies or branding in upstream. Default to mock providers; real providers require explicit configuration and enforceable permissions. Do not treat prompt instructions as sandboxing. Document trade-offs in ADRs. Use Discovery, Delivery and Postmortem for substantial changes.

## Product boundaries
Follow [PRODUCT_VISION.md](PRODUCT_VISION.md) and [ADR 0010](docs/adr/0010-platform-extensibility.md). Core contracts must remain domain- and vendor-neutral. Integrations and specializations are optional and explicitly wired; do not add mandatory AIOps dependencies or UI to the generic workspace. Preserve compatibility and document migrations. Distinguish platform observability from external service monitoring.

## Release gates
Follow [enterprise release gates](docs/enterprise/RELEASE_GATES.md). Every substantial PR must identify affected gates, evidence and residual risks. Passing CI does not authorize production deployment. Keep real corporate credentials, configuration and evidence out of public upstream.
