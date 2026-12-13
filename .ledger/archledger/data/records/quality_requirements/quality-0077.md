---
schema_version: 4
id: quality-0077
kind: quality
type: quality_requirement
title: Explicit repository-wide baseline integrity
status: accepted
section: quality_requirements
order: 20
version: 14
category: integrity
source: ContractLedger baseline behavior and the explicit approval quality goal.
measure:
  Ordinary checks report drift without changing baseline bytes; accept is manual-only
  and sync requires explicit managed mode plus successful validation.
scenarios:
  - quality-0063
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Compares full contract payloads and atomically writes only on acceptance.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline comparison and write behavior.
  - path: tests/test_cli.py
    role: validates
    reason: Covers repository-wide comparison for targeted checks.
links:
  - rel: satisfies
    target: quality-0019
    reason: This quality requirement elaborates the associated accepted quality goal.
  - rel: tested_by
    target: quality-0063
    reason: The linked quality scenario provides an operational test of this requirement.
---

The complete repository contract set shall be compared with the configured repository baseline. Ordinary scan, check, and diff operations shall report drift without writing the baseline. Manual mode permits replacement only through reviewed baseline acceptance; managed mode permits replacement only through validated synchronization after explicit repository opt-in.
