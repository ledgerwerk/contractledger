---
schema_version: 4
id: block-0054
kind: block
type: white_box
title: Configuration and policy-controlled baseline
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 30
version: 19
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
    reason: Loads and validates baseline, effects, cache, and signature-protection settings.
  - path: contractledger/baseline.py
    role: implements
    reason:
      Compares configured baseline payloads and writes only through explicit policy
      operations.
  - path: .ledger/contractledger/config.toml
    role: documents
    reason: Stores this repository’s ContractLedger analysis and verification settings.
  - path: .ledger/contractledger/baseline.json
    role: documents
    reason: Stores the approved repository-wide contract payload.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline policy, compatibility, and drift behavior.
  - path: tests/test_config.py
    role: validates
    reason: Covers validation of project configuration and policy settings.
links:
  - rel: implements
    target: content-0025
    reason: Baseline comparison and explicit acceptance implement this requirement.
---

## Motivation

Keep repository settings and contract snapshot policy explicit, reviewable, and separate from ordinary verification.

## Contained building blocks

- `contractledger.config` loads and validates project configuration, including baseline mode, effect vocabulary extensions, cache settings, and signature-protection policy.
- `contractledger.baseline` validates the stored payload, compares repository-wide contracts, and atomically writes state through explicit acceptance in manual mode or validated synchronization in managed mode. Schema 2 records export, signature, behavior, and effects drift separately while reading schema-1 baselines.

## Important interfaces

A normal check reports drift without updating the baseline. Implementation-body hashes do not block changes. Manual acceptance remains a separate user action. Managed synchronization is available only when the repository opts in and discovery and contract validation pass.
