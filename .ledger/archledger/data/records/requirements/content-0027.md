---
schema_version: 4
id: content-0027
kind: content
type: requirement
title: Provide a human dashboard without mandatory runtime dependencies
status: accepted
section: introduction_and_goals
order: 50
version: 9
source: ContractLedger source behavior and release-readiness handoff
priority: should
stakeholders:
  - content-0013
  - content-0016
quality_goals:
  - quality-0020
  - quality-0022
body_format: markdown
source_refs:
  - path: contractledger/view.py
    role: implements
    reason: Renders the human terminal dashboard.
  - path: pyproject.toml
    role: implements
    reason: Declares no mandatory runtime dependencies.
---

## Requirement

ContractLedger shall provide a readable terminal dashboard for human inspection while keeping the mandatory runtime dependency set empty.

## Rationale

A small, dependency-free presentation surface helps reviewers inspect status without substituting for machine approval gates.
