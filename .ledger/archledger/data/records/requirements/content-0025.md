---
schema_version: 4
id: content-0025
kind: content
type: requirement
title: Protect an explicitly approved repository-wide baseline
status: accepted
section: introduction_and_goals
order: 30
version: 9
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

ContractLedger shall compare the complete repository declaration set with a baseline that is written only through explicit baseline acceptance. Added, changed, and removed declarations shall be reported as drift.

## Rationale

Contract changes require review and must not be approved implicitly by a verification command.
