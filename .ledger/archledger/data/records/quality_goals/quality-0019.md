---
schema_version: 4
id: quality-0019
kind: quality
type: quality_goal
title: Explicit baseline policy semantics
status: accepted
section: introduction_and_goals
order: 30
version: 10
priority: 1
scenario:
  Added, changed, or removed declarations make diff non-clean; acceptance
  and managed sync refuse to write when source or contract validation fails.
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Stores and compares explicitly accepted contract payloads.
  - path: tests/test_cli.py
    role: validates
    reason: Checks drift behavior and refusal to accept invalid contracts.
---

Contract changes are governed by an explicit repository policy. Manual mode retains human approval, while managed mode permits validated synchronization of generated state. Verification must expose drift and never replace the baseline implicitly.
