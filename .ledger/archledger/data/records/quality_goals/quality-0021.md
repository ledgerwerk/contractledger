---
schema_version: 4
id: quality-0021
kind: quality
type: quality_goal
title: Typed package surface
status: accepted
section: introduction_and_goals
order: 50
version: 7
priority: 1
scenario:
  The built wheel contains contractledger/py.typed and basedpyright contractledger
  passes in the release-quality job.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason: Includes py.typed as package data and configures strict BasedPyright.
  - path: .github/workflows/tests.yml
    role: validates
    reason: Runs strict BasedPyright in release-quality CI.
---

The distributed package exposes its typing marker and maintains strict type-checking coverage for the ContractLedger package.
