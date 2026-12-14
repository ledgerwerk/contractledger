---
schema_version: 4
id: content-0025
kind: content
type: requirement
title: Protect repository-wide baseline integrity under explicit policy
status: accepted
section: introduction_and_goals
order: 30
version: 13
source: ContractLedger source behavior and release-readiness handoff
priority: must
stakeholders:
  - content-0013
  - content-0014
  - content-0016
quality_goals:
  - quality-0019
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason:
      Reads schema-1 and schema-2 payloads and compares separate contract-surface
      drift categories.
  - path: contractledger/cli.py
    role: implements
    reason: Exposes repository-wide check, diff, accept, and synchronization operations.
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers declaration data used to create baseline payloads.
  - path: contractledger/signatures.py
    role: implements
    reason: Produces canonical callable signatures compared by the baseline.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline compatibility, migration, and drift categories.
  - path: tests/test_cli.py
    role: validates
    reason: Covers repository-wide drift checks and explicit baseline commands.
  - path: tests/test_exports.py
    role: validates
    reason: Covers public export identity and origin behavior.
  - path: tests/test_signatures.py
    role: validates
    reason: Covers signature changes represented in the contract surface.
---

## Requirement

ContractLedger shall compare the complete repository contract surface with a configured baseline. Schema-2 baselines distinguish public export and origin drift, callable signature drift, behavior-clause drift, and effects-metadata drift while retaining schema-1 readability and deterministic migration. Implementation-body hashes are informational and shall not be blocking contracts. Signature protection is configurable. Added, changed, and removed contract data shall be reported without implicit baseline writes.

## Rationale

Repositories need reviewable compatibility boundaries without treating implementation text changes as API changes. Schema compatibility preserves existing approvals while the separate drift categories show what changed.
