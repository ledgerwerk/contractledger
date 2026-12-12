---
schema_version: 4
id: context-0043
kind: context
type: context_interface
title: CI consumes the JSON and exit-code interface
status: accepted
section: context_and_scope
order: 70
version: 10
context_kind: technical
partner: GitHub Actions CI
inputs:
  - CLI invocations and repository checkout
outputs:
  - schema_version 1 JSON
  - Exit status 0, 1, or 2
channels:
  - Process arguments
  - stdout
  - stderr
  - Process exit status
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Defines the machine interface.
  - path: .github/workflows/tests.yml
    role: implements
    reason: Runs ContractLedger JSON and baseline gates in CI.
---

CI invokes the same ContractLedger CLI as developers and agents, parses versioned JSON where requested, and uses the process exit status as a deterministic gate.
