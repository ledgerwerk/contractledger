---
schema_version: 4
id: content-0023
kind: content
type: requirement
title: Discover declarations without importing targets
status: accepted
section: introduction_and_goals
order: 10
version: 8
source: ContractLedger source behavior and release-readiness handoff
priority: must
stakeholders:
  - content-0013
  - content-0014
  - content-0015
quality_goals:
  - quality-0017
  - quality-0020
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers declarations by AST parsing source files.
---

## Requirement

ContractLedger shall discover Python contract declarations by reading source and parsing its AST without importing target modules during native scan or check.

## Rationale

Non-importing discovery avoids target side effects and allows inspection when runtime dependencies are unavailable.
