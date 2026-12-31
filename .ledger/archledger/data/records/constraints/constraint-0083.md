---
schema_version: 4
id: constraint-0083
kind: constraint
type: constraint
title: Keep machine-readable CLI output isolated
status: accepted
section: architecture_constraints
order: 90
version: 4
category: technical
impact:
  JSON stdout remains parseable while diagnostics and delegated pytest output
  use stderr.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Keeps JSON reports separate from diagnostic and pytest output.
  - path: tests/test_cli.py
    role: validates
    reason: Covers JSON stdout and stderr routing for effect verification.
  - path: docs/machine-interface.md
    role: documents
    reason: Documents JSON envelopes and output streams.
  - path: docs/cli.md
    role: documents
    reason: Documents CLI output and exit behavior.
---

Native JSON commands must emit one parseable structured document on stdout. Progress, diagnostics, and delegated pytest output are routed to stderr when JSON is requested. Text-only human commands may use stdout for their presentation. This keeps machine clients independent from human-readable output and makes subprocess status and report data separately consumable.
