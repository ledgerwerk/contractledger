---
schema_version: 4
id: quality-0017
kind: quality
type: quality_goal
title: Fail-closed source inspection
status: accepted
section: introduction_and_goals
order: 10
version: 7
priority: 1
scenario:
  Given an outside-root, unreadable, invalid UTF-8, or syntactically invalid
  target, scan/check returns an error finding and a nonzero status.
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Implements fail-closed AST source discovery.
  - path: tests/test_contracts.py
    role: validates
    reason: Exercises source discovery and failure findings.
---

Source inspection must not silently omit targets that cannot be read, decoded, or parsed, and must reject targets outside the selected repository root.
