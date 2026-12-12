---
schema_version: 4
id: quality-0019
kind: quality
type: quality_goal
title: Explicit approval semantics
status: accepted
section: introduction_and_goals
order: 30
version: 7
priority: 1
scenario:
  Added, changed, or removed declarations make baseline diff non-clean; baseline
  acceptance refuses to write when validation errors are present.
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Stores and compares explicitly accepted contract payloads.
  - path: tests/test_cli.py
    role: validates
    reason: Checks drift behavior and refusal to accept invalid contracts.
---

Contract changes are policy decisions. Verification must expose drift and must not replace the approved baseline automatically.
