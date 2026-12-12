---
schema_version: 4
id: context-0041
kind: context
type: context_interface
title: ContractLedger delegates symbolic verification to CrossHair
status: accepted
section: context_and_scope
order: 50
version: 9
context_kind: technical
partner: CrossHair executable
inputs:
  - Target path
  - Positive per-condition timeout
outputs:
  - External process stdout/stderr and exit status
channels:
  - Subprocess invocation
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes the CrossHair executable as an external process.
---

The CrossHair runner locates the optional executable and invokes it with the target path and configured or command-line timeout. Output and exit status are delegated.
