---
schema_version: 4
id: quality-0063
kind: quality
type: quality_scenario
title: Detect contract drift without changing baseline snapshots
status: accepted
section: quality_requirements
order: 20
version: 22
quality: integrity
source: Maintainer or CI checking a repository with an approved contract baseline.
stimulus:
  Change a contract declaration and run check without invoking baseline accept
  or sync.
environment: repository_check
artifact: Repository-wide contract set and approved baseline payload.
response:
  Check reports baseline drift and leaves the stored snapshot unchanged in
  both modes.
response_measure:
  At least one drift entry is reported and baseline bytes are identical
  before and after the check.
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Compares payloads and writes only through explicit acceptance.
  - path: tests/test_baseline.py
    role: validates
    reason: Covers baseline comparison and write behavior.
  - path: tests/test_cli.py
    role: validates
    reason: Covers repository-wide comparison for targeted checks.
links:
  - rel: validates
    target: content-0025
    reason: The scenario checks explicit baseline approval and drift reporting.
  - rel: relates_to
    target: strategy-0047
    reason: Targeted checks still compare the complete repository baseline.
---

A maintainer changes a declared contract in the repository and runs a normal repository or path-scoped check. ContractLedger reports the resulting added, changed, or removed contract while preserving the stored baseline snapshot. The check remains read-only in both manual and managed modes; only the separate command permitted by the configured policy may update the snapshot.
