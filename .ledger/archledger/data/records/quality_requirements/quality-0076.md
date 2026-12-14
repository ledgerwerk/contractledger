---
schema_version: 4
id: quality-0076
kind: quality
type: quality_requirement
title: Non-importing, fail-closed source inspection
status: accepted
section: quality_requirements
order: 10
version: 15
category: safety
source:
  ContractLedger source-discovery behavior and the fail-closed source-inspection
  quality goal.
measure:
  Native scan and check parse source without importing target modules, resolve
  static public exports, derive canonical signatures, and report unreadable, invalid
  UTF-8, or invalid syntax as nonzero findings.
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
  - path: contractledger/exports.py
    role: implements
    reason: Resolves exports from parsed syntax without importing targets.
  - path: contractledger/signatures.py
    role: implements
    reason: Extracts canonical callable signatures from syntax trees.
  - path: contractledger/scan_cache.py
    role: implements
    reason: Stores disposable checksummed scan data without changing discovery semantics.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers source parsing and inspection failure behavior.
  - path: tests/test_exports.py
    role: validates
    reason: Covers non-importing public export resolution.
  - path: tests/test_signatures.py
    role: validates
    reason: Covers syntax-derived signature extraction.
  - path: tests/test_scan_cache.py
    role: validates
    reason: Covers cache validation and recovery.
links:
  - rel: satisfies
    target: quality-0017
    reason: This quality requirement elaborates the associated accepted quality goal.
  - rel: tested_by
    target: quality-0062
    reason: The linked quality scenario provides an operational test of this requirement.
---

ContractLedger native source inspection shall parse Python declarations without executing target modules. Static public-export resolution and canonical signature discovery shall use parsed syntax only. Files that cannot be read, decoded as UTF-8, or parsed shall produce findings instead of being silently accepted or skipped.
