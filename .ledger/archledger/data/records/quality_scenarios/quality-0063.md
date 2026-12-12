---
schema_version: 4
id: quality-0063
kind: quality
type: quality_scenario
title: Detect contract drift without changing the approved baseline
status: accepted
section: quality_requirements
order: 20
version: 17
quality: integrity
source: Maintainer or CI checking a repository with an approved contract baseline.
stimulus:
  Change an approved contract declaration and run check without invoking baseline
  acceptance.
environment: repository_check
artifact: Repository-wide contract set and approved baseline payload.
response: Check reports baseline drift and leaves the stored approved payload unchanged.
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

A maintainer changes a declared contract in the repository after baseline approval. A normal repository or path-scoped check reports the resulting added, changed, or removed contract while preserving the approved baseline file. The maintainer must separately review and explicitly accept a new baseline.
