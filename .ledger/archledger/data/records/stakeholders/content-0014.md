---
schema_version: 4
id: content-0014
kind: content
type: stakeholder
title: Coding agent
status: accepted
section: introduction_and_goals
order: 20
version: 10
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
  - path: skills/contractledger/SKILL.md
    role: documents
    reason:
      Provides agent-facing instructions for the contract discovery and approval
      workflow.
  - path: skills/contractledger/references/pydantic-verification.md
    role: documents
    reason:
      Provides the coding-agent recovery workflow for Pydantic construction and
      testing.
---

Coding agents inspect and modify Python repositories using ContractLedger as a declared-contract review surface. They need machine-readable results and must not silently approve contract drift. Agents follow manual approval when configured and use baseline sync only in explicitly managed repositories after source and contract validation.
