---
schema_version: 4
id: constraint-0033
kind: constraint
type: constraint
title: Inspected Python source is UTF-8
status: accepted
section: architecture_constraints
order: 50
version: 6
category: technical
impact:
  A file that is not valid UTF-8 is not silently skipped or interpreted using
  a platform default encoding.
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Reads source with explicit UTF-8 decoding and reports UnicodeDecodeError.
---

ContractLedger reads inspected Python source as UTF-8 and reports invalidly decoded source as a finding.
