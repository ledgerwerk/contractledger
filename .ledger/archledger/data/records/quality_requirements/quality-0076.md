---
schema_version: 4
id: quality-0076
kind: quality
type: quality_requirement
title: Non-importing, fail-closed source inspection
status: accepted
section: quality_requirements
order: 10
version: 12
category: safety
source:
  ContractLedger source-discovery behavior and the fail-closed source-inspection
  quality goal.
measure:
  Native scan/check parses source without importing target modules and reports
  unreadable, invalid UTF-8, or invalid syntax as nonzero findings.
scenarios:
  - quality-0062
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Reads source as UTF-8 and discovers declarations with the AST.
  - path: contractledger/checks.py
    role: implements
    reason: Validates declarations and reports inspection findings.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers source parsing and inspection failure behavior.
links:
  - rel: satisfies
    target: quality-0017
    reason: This quality requirement elaborates the associated accepted quality goal.
  - rel: tested_by
    target: quality-0062
    reason: The linked quality scenario provides an operational test of this requirement.
---

ContractLedger’s native source path shall inspect Python declarations without executing target modules. Files that cannot be read, decoded as UTF-8, or parsed shall produce findings instead of being silently accepted or skipped.
