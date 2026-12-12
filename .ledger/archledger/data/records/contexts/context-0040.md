---
schema_version: 4
id: context-0040
kind: context
type: context_interface
title: ContractLedger compares and explicitly writes the approved baseline
status: accepted
section: context_and_scope
order: 40
version: 9
context_kind: technical
partner: "`.ledger/contractledger/baseline.json`"
inputs:
  - Current repository contract payload
  - Existing schema_version 1 baseline
outputs:
  - Added, changed, and removed drift lists
  - Atomically replaced baseline on explicit acceptance
channels:
  - Local filesystem reads and writes
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Validates, compares, and atomically replaces baseline files.
---

The baseline component reads and validates the stored contract payload, compares it with a complete repository scan, and writes replacement state only through explicit baseline acceptance.
