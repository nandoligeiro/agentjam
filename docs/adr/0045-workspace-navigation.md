# ADR 0045 — Intent-based workspace navigation

Status: accepted.

## Discovery

Workspace-wide governance and per-agent actions shared one flat row of tabs. Users had to understand runtime terminology before finding relevant actions. Keep all existing capabilities, default landing behavior, and provider restrictions while reducing top-level choices.

## Delivery

Introduce four workspace areas: Agents, Operations, Connections, Administration. Only the Agents area shows per-agent views: Tasks, Automation (runtime), Skills & memory (context), Goals and Team. Empty workspaces still open guided creation; populated workspaces still open Operations. Selecting an agent normally opens its task view or retains its active per-agent view. Connections intentionally retains selection for policy inspection; its Open agent tasks action and the Agents area return to work. Creating an agent still routes explicitly to Tasks. The manual HTTPS pilot keeps background views disabled. Existing mutation busy and loading/error guards are retained.

Use native buttons and separate named navigation landmarks; keep existing responsive horizontal scrolling and theme. No new dependency, endpoint, persisted state, permissions, or Docker change.

## Postmortem / evidence

Navigation rules have focused regression tests for empty/populated workspaces, selection, scope, provider restrictions, and returning to tasks. Full frontend CI and visual/keyboard acceptance remain required; no production gate is satisfied. Governance and runtime gates are affected only by presentation: approval paths, worker behavior and underlying enforcement are untouched. Residual risks include discoverability of renamed views and manual validation of narrow screens. Rollback is a frontend-only revert.
