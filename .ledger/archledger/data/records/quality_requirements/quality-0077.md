---
schema_version: 4
id: quality-0077
kind: quality
type: quality_requirement
title: Explicit repository-wide baseline integrity
status: accepted
section: quality_requirements
order: 20
version: 17
category: integrity
source: ContractLedger baseline behavior and the explicit approval quality goal.
measure:
  Ordinary checks report export, signature, behavior, and effects drift without
  changing baseline bytes; implementation-body hashes are non-blocking; accept is
  manual-only and sync requires explicit managed mode plus successful validation.
scenarios:
  - quality-0063
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason:
      Compares export, signature, behavior, and effects payloads while retaining
      schema-1 readability.
  - path: contractledger/cli.py
    role: implements
    reason:
      Exposes explicit repository-wide baseline operations and structured drift
      output.
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers declarations included in baseline payloads.
  - path: contractledger/signatures.py
    role: implements
    reason: Produces canonical signatures used for signature drift comparison.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers schema compatibility, migration, and distinct drift categories.
  - path: tests/test_cli.py
    role: validates
    reason: Covers repository-wide comparison and explicit write commands.
  - path: tests/test_exports.py
    role: validates
    reason: Covers export identities and origin drift inputs.
  - path: tests/test_signatures.py
    role: validates
    reason: Covers callable signature drift inputs.
  - path: tests/test_effects.py
    role: validates
    reason: Covers effects metadata represented in declarations.
links:
  - rel: satisfies
    target: quality-0019
    reason: This quality requirement elaborates the associated accepted quality goal.
  - rel: tested_by
    target: quality-0063
    reason: The linked quality scenario provides an operational test of this requirement.
---

The complete repository contract surface shall be compared with the configured repository baseline. Schema-2 comparison shall distinguish export and origin, signature, behavior-clause, and effects-metadata drift while retaining schema-1 readability. Implementation-body hashes are informational and do not block. Ordinary scan, check, and diff operations report drift without writing the baseline. Manual mode permits replacement only through reviewed baseline acceptance; managed mode permits replacement only through validated synchronization after explicit repository opt-in.
