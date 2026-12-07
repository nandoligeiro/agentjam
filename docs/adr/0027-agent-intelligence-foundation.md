# ADR 0027 — Typed memory and deterministic context selection

Status: proposed.

Memory remains operator-authored and agent-scoped, with types note, fact, preference, decision and lesson. Types are labels, not verified truth or authority. Existing rows migrate as note. Search uses normalized lexical token overlap with deterministic tie breaks; bounded by existing 100 memories per agent and 20 returned matches. No embeddings, automatic extraction or cross-agent sharing.

Context preserves explicitly selected skills in full or fails closed if their serialized JSON exceeds the existing 48,000-character budget. Rank memory by prompt overlap then recency, adding up to ten complete entries that fit. Zero-overlap entries remain eligible as recency fallback for compatibility. This is a reference-material character budget, not a token budget or full prompt limit. Approval digest continues to bind effective prompt. Skill recommendations rank catalog names only, return up to ten matches, and never automatically select or execute skills. Existing filesystem trust assumptions remain.

Authenticated endpoints and UI expose memory search, kinds and recommendations. The UI requires explicit save of selected skills. No semantic retrieval, autonomous memory writes, provenance verification, vector index or retention changes. Stop older processes before additive migration. Tests use local fixtures; browser and CI validation pending. Issue #7 remains open.
