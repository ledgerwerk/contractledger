---
schema_version: 4
id: block-0054
kind: block
type: white_box
title: Configuration and approved baseline
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 30
version: 15
diagram: diagram-0073
quality_characteristics:
  - explicit approval semantics
  - repository-wide drift detection
tags:
  - configuration
  - baseline
body_format: markdown
source_refs:
  - path: contractledger/config.py
    role: implements
    reason: Loads and validates repository configuration.
  - path: contractledger/baseline.py
    role: implements
    reason: Compares approved contracts and writes only on explicit acceptance.
  - path: .ledger/contractledger/config.toml
    role: documents
    reason: Stores this repository’s ContractLedger analysis and verification settings.
  - path: .ledger/contractledger/baseline.json
    role: documents
    reason: Stores the approved repository-wide contract payload.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline validation and comparison behavior.
links:
  - rel: implements
    target: content-0025
    reason: Baseline comparison and explicit acceptance implement this requirement.
---

## Motivation

Keep repository settings and approved contract state explicit, reviewable, and separate from ordinary verification.

## Contained building blocks

- `contractledger.config` loads and validates project configuration.
- `contractledger.baseline` validates the stored payload, compares repository-wide contracts, and atomically writes state only through explicit acceptance.

## Important interfaces

A normal check reports added, changed, or removed contracts without updating the baseline. Baseline acceptance is a separate user action.
