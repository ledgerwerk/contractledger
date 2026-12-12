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
version: 9
providers:
  - ContractLedger CLI
consumers:
  - Python developers
  - Coding agents
  - CI jobs
protocol:
  Console arguments, stdout/stderr, schema-versioned JSON where requested,
  and process exit status 0, 1, or 2.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Defines parsing, command dispatch, output, and exit behavior.
  - path: tests/test_cli.py
    role: validates
    reason: Covers public command behavior and machine-readable results.
links: []
---

## Syntax and semantics

Users invoke the `contractledger` console script or `python -m contractledger` from the intended repository root. Commands accept their documented arguments and optional source path. Structured commands can emit schema-versioned JSON on stdout; the separate `view` command renders a human dashboard.

## Failure cases

The process exit status distinguishes success, findings, and invalid or unavailable command input. Configuration and source inspection failures are reported rather than silently treated as valid results. JSON output is a machine interface; dashboard formatting is not.
