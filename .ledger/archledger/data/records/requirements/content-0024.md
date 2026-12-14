---
schema_version: 4
id: content-0024
kind: content
type: requirement
title: Validate declaration syntax and configured public contracts
status: accepted
section: introduction_and_goals
order: 20
version: 11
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
    reason: Validates clause syntax, effects metadata, and configured public coverage.
  - path: contractledger/contracts.py
    role: implements
    reason: Parses behavior clauses and effects declarations from docstrings.
  - path: contractledger/effects.py
    role: implements
    reason: Defines the standard effects vocabulary and conservative AST purity facts.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers clause lint and declaration validation.
  - path: tests/test_effects.py
    role: validates
    reason: Covers effect vocabulary and policy behavior.
  - path: tests/test_purity.py
    role: validates
    reason: Covers conservative purity contradiction findings.
---

## Requirement

ContractLedger shall validate supported behavior-clause syntax and apply configured public-contract requirements to discovered symbols. Behavior clauses include preconditions, postconditions with snapshot syntax, class invariants, and declared exceptions. Effects are separate metadata validated against the standard vocabulary and project extensions. Conservative AST checks may report directly evidenced contradictions, but declarations and effect labels do not establish implementation correctness or safety.

## Rationale

Invalid declarations, unknown effects, and missing required public contracts must be visible before a baseline is approved. Separating behavioral clauses from effects prevents metadata from being mistaken for behavioral proof.
