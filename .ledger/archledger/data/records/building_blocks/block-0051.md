---
schema_version: 4
id: block-0051
kind: block
type: interface
title: Command-line and JSON interface
status: accepted
section: building_block_view
parent: block-0050
order: 10
version: 14
providers:
  - ContractLedger CLI
consumers:
  - Python developers
  - Coding agents
  - CI jobs
protocol:
  Console arguments, stdout/stderr, schema-versioned JSON (native v1 and structured
  verification v2), and process exit status 0, 1, 2, or 3 for structured assurance
  results.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Defines parsing, command dispatch, output, and exit behavior.
  - path: tests/test_cli.py
    role: validates
    reason: Covers public command behavior and machine-readable results.
  - path: contractledger/verification.py
    role: implements
    reason: Defines structured report and assurance-policy behavior exposed by the CLI.
  - path: tests/test_verification.py
    role: validates
    reason: Covers structured condition-level report fields and policy outcomes.
  - path: docs/verification-migration.md
    role: documents
    reason: Documents schema and CLI compatibility for structured verification.
links: []
---

## Syntax and semantics

Users invoke the `contractledger` console script or `python -m contractledger` from the intended repository root. Native structured commands emit schema-versioned JSON on stdout; the separate `view` command renders a human dashboard. The legacy `verify PATH` invocation preserves direct CrossHair delegation. Structured verification reports condition-level backend attempts under schema version 2 and supports explicit backend and assurance-policy selection.

## Failure cases

The process exit status distinguishes success, findings, invalid or unavailable command input, and structured assurance that was not established. Verification JSON preserves source locations, counterexamples, engine diagnostics, timeouts, unsupported conditions, and coverage gaps rather than treating missing evidence as confirmation. Dashboard formatting is not a machine interface.
