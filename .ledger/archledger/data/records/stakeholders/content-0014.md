---
schema_version: 4
id: content-0014
kind: content
type: stakeholder
title: Coding agent
status: accepted
section: introduction_and_goals
order: 20
version: 8
contact: Agent harness operating in a source repository
expectations:
  - Consume versioned JSON and deterministic exit codes
  - Inspect target declarations before and after edits
  - Respect manual approval and use sync only when managed mode is explicitly configured
body_format: markdown
source_refs:
  - path: docs/agent-workflow.md
    role: documents
    reason: Documents the normative agent workflow rationale.
---

Coding agents inspect and modify Python repositories using ContractLedger as a declared-contract review surface. They need machine-readable results and must not silently approve contract drift. Agents follow manual approval when configured and use baseline sync only in explicitly managed repositories after source and contract validation.
