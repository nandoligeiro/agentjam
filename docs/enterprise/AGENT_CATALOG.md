# Agent catalog

AgentJam includes five generic instruction drafts: Research assistant, Architecture reviewer, Operations analyst, Quality reviewer and Documentation assistant. Select a model in Create agent, edit the populated name and instructions, and explicitly create the agent. The mock example remains available in mock mode. If the catalog is unavailable, manual creation remains available.

Templates are not agents, skills, executable tools, schedules, provider registrations or policy grants. They only populate the existing agent creation payload. Once created, the persisted agent is independent of subsequent template changes. Execution policy, approved providers, skill selection, audit, budget and manual approvals remain separate. The built-in examples assume evidence supplied in the task; they do not imply access to external systems or the presence of monitoring integrations.

## Private distribution

Add an optional `agent_templates` section under `spec` in a trusted local distribution YAML manifest. Example fragment:

```yaml
spec:
  agent_templates:
    - id: technical-review
      name: Technical reviewer
      description: Review supplied requirements and design evidence.
      instructions: |
        Identify risks, assumptions and trade-offs from the supplied evidence.
        Recommend validation steps without making external changes.
```

Preserve the existing required manifest metadata and branding. Omit `agent_templates` to use the community list; explicitly set `agent_templates: []` to disable templates. A supplied list replaces the community catalog rather than merging, so private distributions control exactly what is exposed to their operators. A maximum of 32 templates is supported, with unique IDs and bounded fields; unknown fields (including tools, credentials and permissions) fail validation. The existing 64 KiB manifest limit still applies. Restart the API with the trusted distribution manifest to load changes. Do not put secrets or real corporate data in the public upstream.

The operator-only GET /agent-templates returns the effective catalog. The public distribution metadata response remains unchanged; there is no catalog mutation or file upload endpoint. The UI uses the existing POST /agents endpoint only after explicit user submission. This is not an import marketplace or policy manager.
