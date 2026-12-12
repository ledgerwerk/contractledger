---
schema_version: 4
id: quality-0062
kind: quality
type: quality_scenario
title: Inspect source without executing target modules
status: accepted
section: quality_requirements
order: 10
version: 16
quality: safety
source: Developer or CI invoking native scan/check on repository Python files.
stimulus:
  Run scan or check when a target module has top-level code that would be
  observable if imported.
environment: normal_scan
artifact: Python source files selected for contract inspection.
response:
  The native path decodes source as UTF-8 and parses the AST without importing
  target modules.
response_measure: Zero target modules are imported or executed during native discovery.
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers declarations by reading and parsing source with the AST.
  - path: contractledger/checks.py
    role: implements
    reason: Validates discovered declarations without executing targets.
links:
  - rel: validates
    target: content-0023
    reason: The scenario exercises non-importing source discovery.
  - rel: relates_to
    target: strategy-0044
    reason: The strategy selects AST discovery rather than target imports.
---

A repository contains Python modules with observable top-level side effects. When a developer runs native source scan or check, ContractLedger reads and parses source rather than importing inspected modules. The scan reports source findings while the target modules remain unexecuted.
