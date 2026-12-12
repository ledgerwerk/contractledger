---
schema_version: 4
id: context-0042
kind: context
type: context_interface
title: ContractLedger delegates type checking to BasedPyright
status: accepted
section: context_and_scope
order: 60
version: 9
context_kind: technical
partner: BasedPyright executable
inputs:
  - Target path
outputs:
  - External process stdout/stderr and exit status
channels:
  - Subprocess invocation
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes the BasedPyright executable as an external process.
---

The BasedPyright runner locates the optional executable and invokes it with the target path. Output and exit status are delegated.
