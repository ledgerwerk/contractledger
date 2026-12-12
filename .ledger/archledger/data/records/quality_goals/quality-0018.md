---
schema_version: 4
id: quality-0018
kind: quality
type: quality_goal
title: Deterministic machine output
status: accepted
section: introduction_and_goals
order: 20
version: 7
priority: 1
scenario:
  Repeated identical JSON commands emit schema_version 1 with sorted keys
  and the same success or failure exit class.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Serializes JSON responses and maps command results to exit codes.
  - path: tests/test_cli.py
    role: validates
    reason: Checks representative JSON envelopes and exit statuses.
---

Automation receives versioned JSON with deterministic serialization and a small, explicit exit-code model.
