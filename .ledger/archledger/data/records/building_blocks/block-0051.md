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
version: 15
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
    reason: Defines parsing, command dispatch, output, and exit behavior.
    role: implements
  - path: tests/test_cli.py
    reason: Covers public command behavior and machine-readable results.
    role: validates
  - path: contractledger/verification.py
    reason: Defines structured report and assurance-policy behavior exposed by the CLI.
    role: implements
  - path: tests/test_verification.py
    reason: Covers structured condition-level report fields and policy outcomes.
    role: validates
  - path: docs/verification-migration.md
    reason: Documents schema and CLI compatibility for structured verification.
    role: documents
  - path: contractledger/format_policy.py
    reason: Defines formatting policy used by the public format command.
    role: implements
  - path: contractledger/formatting.py
    reason: Implements the format command and its check mode.
    role: implements
  - path: tests/test_formatting_cli.py
    reason: Covers formatting command parsing, output, and exit status.
    role: validates
links: []
---

## Syntax and semantics

Users invoke the `contractledger` console script or `python -m contractledger` from the intended repository root. Native structured commands emit schema-versioned JSON on stdout; the separate `view` command renders a human dashboard. The legacy `verify PATH` invocation preserves direct CrossHair delegation. Structured verification reports condition-level backend attempts under schema version 2 and supports explicit backend and assurance-policy selection.

## Failure cases

The process exit status distinguishes success, findings, invalid or unavailable command input, and structured assurance that was not established. Verification JSON preserves source locations, counterexamples, engine diagnostics, timeouts, unsupported conditions, and coverage gaps rather than treating missing evidence as confirmation. Dashboard formatting is not a machine interface.
