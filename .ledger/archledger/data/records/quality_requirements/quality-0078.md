---
schema_version: 4
id: quality-0078
kind: quality
type: quality_requirement
title: Deterministic machine-readable CLI results
status: accepted
section: quality_requirements
order: 30
version: 12
category: interoperability
source: ContractLedger CLI behavior and deterministic machine-output quality goal.
measure:
  For identical repository state and configuration, repeated JSON commands
  return identical ordered findings and the same exit status.
scenarios:
  - quality-0064
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Produces structured output and command exit behavior.
  - path: contractledger/model.py
    role: implements
    reason: Defines stable result and finding fields.
  - path: tests/test_cli.py
    role: validates
    reason: Covers structured output and CLI outcomes.
links:
  - rel: satisfies
    target: quality-0018
    reason: This quality requirement elaborates the associated accepted quality goal.
  - rel: tested_by
    target: quality-0064
    reason: The linked quality scenario provides an operational test of this requirement.
---

Structured CLI commands shall provide versioned machine-readable results with deterministic finding content and process exit behavior. Human dashboard rendering shall remain a separate presentation surface.
