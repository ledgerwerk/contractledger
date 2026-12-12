---
schema_version: 4
id: context-0037
kind: context
type: context_interface
title: User or coding agent invokes the ContractLedger CLI
status: accepted
section: context_and_scope
order: 10
version: 9
context_kind: business
partner: ContractLedger CLI
inputs:
  - CLI command and arguments
  - Optional target path
outputs:
  - Human-readable output or schema_version 1 JSON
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
    reason: Defines command parsing, output, and exit behavior.
---

Users and coding agents provide a command, arguments, and optional source path. The CLI returns human-readable output or versioned JSON on standard output and reports a command result through its process exit status.
