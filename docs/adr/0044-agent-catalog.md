# ADR 0044 — Provider-neutral agent template catalog

Status: accepted.

## Context
Creating agents from a blank instruction field raises first-use friction. A generic platform must support private downstream templates without embedding domain-specific assumptions into its runtime.

## Decision
Expose five community templates through an authenticated read-only catalog endpoint. An optional, bounded, validated list in the trusted distribution manifest replaces (or disables) the community catalog. Templates contain ID, name, description and instructions only. Unknown fields and duplicate IDs are rejected. The frontend copies name/instructions into an editable draft, protects edited drafts against accidental replacement, and uses the existing explicit agent creation endpoint. No tool, skill, provider, permission or scheduling mutation is implied.

## Consequences
No database migration, dependency or runtime behavior change. Existing distributions remain compatible, and catalog changes do not alter persisted agents. Private catalog instructions are available to authorized operators; they must not contain secrets. Distribution load/restart remains operator managed. Manifest size limits and the UI search bound catalog scale; no dynamic upload, marketplace or versioned linkage to created agents. Browser acceptance remains to be validated.
