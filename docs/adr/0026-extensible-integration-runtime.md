# ADR 0026 — Numeric observation envelope and fixed MCP fixture transport

Status: proposed.

Observations carry a schema version, kind and up to 32 uniquely named bounded finite numeric measurements with units. Existing alarm-count output remains compatible and legacy rows are projected into the new envelope. No arbitrary text, resource payload or credentials in measurements. Stop all processes before additive SQLite migration; schema version is currently fixed at 1.

Configured tool worker uses an explicit allowlist (default registered opt-in tools), restrictive profile and expected external identity. Separate audit records correlate start, block and outcome with observation ID, without raw tool output. Initial audit failure blocks collection. Terminal audit and observation storage are separate transactions; a failure can leave incomplete audit history. Audit retention and tamper evidence remain pending. Direct registry injection without an audit is supported for trusted tests/internal composition only.

Experimental MCP stdio adapter is opt-in and limited to a trusted local synthetic executable, fixed protocol revision 2025-06-18, fixed fixture_measurement call with empty arguments, bounded numeric structured output and local subprocess cleanup. No dynamic discovery, remote MCP, arbitrary tool names, OAuth, credential injection or agent invocation. The executable is trusted and unsandboxed; the mock label is not a network or filesystem isolation guarantee. Do not use untrusted servers. Local process startup/cleanup and descendants remain residual risks. This is not a general MCP client. Production gates remain open.

Synthetic tests cover legacy migration, generic persistence, audit and allowlist, numeric validation and a POSIX stdio fixture. Real MCP server compatibility and cloud identity validation remain outstanding.
