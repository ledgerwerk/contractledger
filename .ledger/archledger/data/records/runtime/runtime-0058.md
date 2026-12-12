---
schema_version: 4
id: runtime-0058
kind: runtime
type: runtime_scenario
title: Run an explicitly selected external verifier
status: accepted
section: runtime_view
order: 30
version: 12
participants:
  - Developer
  - ContractLedger CLI
  - CrossHair or BasedPyright process
  - Selected target source
trigger:
  A user explicitly invokes verify or typecheck and the corresponding optional
  tool is installed.
result:
  The external verifier output and exit status are returned; CrossHair may execute
  target code.
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes verifier executables as external processes.
  - path: contractledger/cli.py
    role: implements
    reason: Exposes explicit verify and typecheck commands.
  - path: tests/test_cli.py
    role: validates
    reason: Covers optional tool invocation and missing-tool behavior.
links:
  - rel: validates
    target: content-0028
    reason: The scenario exercises optional external verification.
---

A user explicitly selects `contractledger verify` or `contractledger typecheck`. ContractLedger locates the corresponding optional executable and launches it as an external process with the requested target. For CrossHair, the selected timeout is passed to the subprocess. The runner delegates external stdout, stderr, and exit status; it does not turn optional verification into native source discovery.
