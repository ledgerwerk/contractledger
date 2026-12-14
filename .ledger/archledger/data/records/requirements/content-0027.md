---
schema_version: 4
id: content-0027
kind: content
type: requirement
title: Provide a human dashboard with minimal runtime dependencies
status: accepted
section: introduction_and_goals
order: 50
version: 12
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
    reason:
      Declares conditional tomli compatibility support for Python 3.10 and standard-library
      TOML parsing on newer versions.
---

## Requirement

ContractLedger shall provide a readable terminal dashboard for human inspection while keeping runtime dependencies minimal. Python 3.10 uses the conditional `tomli` dependency because `tomllib` is unavailable; Python 3.11 and newer use the standard-library parser.

## Rationale

A small presentation surface helps reviewers inspect status without substituting for machine approval gates. The compatibility dependency is limited to the interpreter versions that need it.
