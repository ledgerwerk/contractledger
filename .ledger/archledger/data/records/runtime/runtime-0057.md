---
schema_version: 4
id: runtime-0057
kind: runtime
type: runtime_scenario
title: Write repository baseline according to configured policy
status: accepted
section: runtime_view
order: 20
version: 16
participants:
  - Contract approver
  - ContractLedger CLI
  - Repository Python source
  - Approved baseline file
trigger:
  A repository baseline update is requested under its configured manual or
  managed mode.
result:
  Manual mode requires reviewed acceptance; managed mode synchronizes only after
  validation; ordinary check and diff never write the baseline.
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

A repository uses `manual` baseline mode by default. In that mode, a maintainer reviews the complete proposed contract set and runs `contractledger baseline accept`; ContractLedger performs the configured scan and atomically replaces the local approved baseline. A repository that explicitly opts into `managed` mode instead runs `contractledger baseline sync` after intentional contract changes. Sync validates source, contracts, and the existing baseline before writing, then requires a clean diff. Ordinary checks remain read-only in both modes.
