---
schema_version: 4
id: content-0023
kind: content
type: requirement
title: Discover declarations without importing targets
status: accepted
section: introduction_and_goals
order: 10
version: 10
source: ContractLedger source behavior and release-readiness handoff
priority: must
stakeholders:
  - content-0013
  - content-0014
  - content-0015
quality_goals:
  - quality-0017
  - quality-0020
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason:
      Parses declarations and docstring contract clauses without importing source
      modules.
  - path: contractledger/exports.py
    role: implements
    reason: Resolves statically declared exports and their origins from AST data.
  - path: contractledger/signatures.py
    role: implements
    reason: Builds canonical callable signatures from syntax trees.
  - path: contractledger/model.py
    role: implements
    reason: Represents exports, signatures, behavior clauses, and effects separately.
  - path: contractledger/scan_cache.py
    role: implements
    reason: Caches checksummed per-file scan data using source and analysis keys.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers source parsing and contract declaration discovery.
  - path: tests/test_exports.py
    role: validates
    reason: Covers static export resolution, origins, unresolved targets, and cycles.
  - path: tests/test_signatures.py
    role: validates
    reason: Covers canonical callable signature extraction.
  - path: tests/test_scan_cache.py
    role: validates
    reason: Covers cache invalidation, pruning, and corruption recovery.
---

## Requirement

ContractLedger shall inspect Python source with AST parsing without importing targets. It shall discover callable and class declarations, resolve literal `__all__` values and import aliases into public exports, report unresolved export targets and cycles, and record canonical callable signatures. Behavior clauses and effect declarations shall remain distinct parts of the declared contract surface.

## Rationale

Non-importing discovery avoids target side effects and runtime import requirements. Explicit export and signature data makes the protected public surface visible without executing application code.
