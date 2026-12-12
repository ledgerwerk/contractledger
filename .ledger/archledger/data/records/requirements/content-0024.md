---
schema_version: 4
id: content-0024
kind: content
type: requirement
title: Validate declaration syntax and configured public contracts
status: accepted
section: introduction_and_goals
order: 20
version: 9
source: ContractLedger source behavior and release-readiness handoff
priority: must
stakeholders:
  - content-0013
  - content-0016
quality_goals:
  - quality-0017
body_format: markdown
source_refs:
  - path: contractledger/checks.py
    role: implements
    reason: Validates expressions, effects, and public coverage.
  - path: contractledger/contracts.py
    role: implements
    reason: Parses declaration clauses from docstrings.
---

## Requirement

ContractLedger shall validate supported clause syntax and apply the configured public-contract requirement to discovered public symbols.

## Rationale

Invalid declarations and missing required public contracts must be visible before a baseline is approved.
