---
schema_version: 4
id: content-0027
kind: content
type: requirement
title: Provide a human dashboard with minimal runtime dependencies
status: accepted
section: introduction_and_goals
order: 50
version: 14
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
    reason: Renders the human terminal dashboard.
    role: implements
  - path: contractledger/config.py
    reason: Loads repository TOML with the standard library.
    role: implements
  - path: pyproject.toml
    reason: Declares Python >=3.11 and keeps runtime dependencies minimal.
    role: implements
  - path: tests/test_config.py
    reason: Validates configuration parsing on the supported runtime.
    role: validates
---

## Requirement

ContractLedger shall provide a readable terminal dashboard for human inspection while keeping runtime dependencies minimal. Python 3.11 and newer use the standard-library `tomllib` for configuration parsing, so the package does not need a TOML compatibility dependency.

## Rationale

A small presentation surface helps reviewers inspect status without substituting for machine approval gates. The supported runtime floor and built-in parser keep configuration loading consistent without an extra dependency.
