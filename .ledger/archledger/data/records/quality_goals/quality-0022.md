---
schema_version: 4
id: quality-0022
kind: quality
type: quality_goal
title: Repository-scale simplicity
status: accepted
section: introduction_and_goals
order: 60
version: 7
priority: 2
scenario:
  A path-scoped check validates its target and still compares the complete
  repository contract set with the approved baseline.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason:
      Uses the current working directory as project root and scans repository
      baseline scope.
  - path: tests/test_cli.py
    role: validates
    reason: Covers path-scoped checks against the full repository baseline.
---

The product keeps repository scope explicit and predictable rather than introducing hidden project discovery or incremental dependency state.
