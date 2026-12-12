---
schema_version: 4
id: content-0026
kind: content
type: requirement
title: Provide deterministic JSON and exit behavior for automation
status: accepted
section: introduction_and_goals
order: 40
version: 8
source: ContractLedger source behavior and release-readiness handoff
priority: must
stakeholders:
  - content-0014
  - content-0015
quality_goals:
  - quality-0018
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Emits schema_version 1 JSON and maps command results to exit statuses.
---

## Requirement

ContractLedger shall expose versioned JSON responses and deterministic exit classes suitable for CI and coding agents.

## Rationale

Automation needs a machine interface that is separate from the human terminal dashboard.
