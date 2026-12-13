---
schema_version: 4
id: content-0025
kind: content
type: requirement
title: Protect repository-wide baseline integrity under explicit policy
status: accepted
section: introduction_and_goals
order: 30
version: 11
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
    reason: Creates, validates, and compares baseline payloads.
  - path: contractledger/cli.py
    role: implements
    reason: Keeps baseline acceptance and diff as explicit repository-wide commands.
---

## Requirement

ContractLedger shall compare the complete repository declaration set with a repository baseline governed by explicit configuration. Manual mode writes only through human-reviewed baseline acceptance. Opted-in managed mode writes only through validated baseline synchronization. Added, changed, and removed declarations shall be reported as drift in both modes.

## Rationale

Repositories may choose whether the baseline is itself a human approval boundary or deterministic generated state. Verification must expose drift and must never implicitly replace the baseline.
