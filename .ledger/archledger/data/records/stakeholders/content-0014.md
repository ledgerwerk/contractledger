---
schema_version: 4
id: content-0014
kind: content
type: stakeholder
title: Coding agent
status: accepted
section: introduction_and_goals
order: 20
version: 6
contact: Agent harness operating in a source repository
expectations:
  - Consume versioned JSON and deterministic exit codes
  - Inspect target declarations before and after edits
  - Keep baseline acceptance as a human decision
body_format: markdown
source_refs:
  - path: docs/agent-workflow.md
    role: documents
    reason: Documents the normative agent workflow rationale.
---

Coding agents inspect and modify Python repositories using ContractLedger as a declared-contract review surface. They need machine-readable results and must not silently approve contract drift.
