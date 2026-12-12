---
schema_version: 4
id: runtime-0057
kind: runtime
type: runtime_scenario
title: Explicitly accept the repository baseline
status: accepted
section: runtime_view
order: 20
version: 12
participants:
  - Contract approver
  - ContractLedger CLI
  - Repository Python source
  - Approved baseline file
trigger:
  A maintainer explicitly requests baseline acceptance after reviewing the
  complete contract set.
result:
  The reviewed repository-wide contract payload atomically replaces the baseline;
  no ordinary check performs this write.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Provides the explicit baseline accept command.
  - path: contractledger/baseline.py
    role: implements
    reason: Writes the accepted payload atomically.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline storage and comparison behavior.
links:
  - rel: validates
    target: content-0025
    reason: The scenario demonstrates explicit baseline approval.
---

A maintainer reviews the complete proposed contract set and runs `contractledger baseline accept` from the repository root. ContractLedger performs the configured scan and atomically replaces the local approved baseline only through this explicit acceptance command. Subsequent checks compare against the newly approved payload.
