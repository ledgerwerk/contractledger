---
schema_version: 4
id: runtime-0058
kind: runtime
type: runtime_scenario
title: Run an explicitly selected external verifier
status: accepted
section: runtime_view
order: 30
version: 17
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
  - path: contractledger/verification.py
    role: implements
    reason: Selects and aggregates the backends for each required condition.
  - path: contractledger/hypothesis_backend.py
    role: implements
    reason: Launches optional concrete verification in an isolated worker.
  - path: contractledger/hypothesis_worker.py
    role: implements
    reason: Generates candidates and evaluates the selected contracts.
  - path: tests/test_verification.py
    role: validates
    reason: Validates successful and failed verification runtime scenarios.
links:
  - rel: validates
    target: content-0028
    reason: The scenario exercises optional external verification.
---

## Trigger

A user or coding agent explicitly invokes `verify` or `typecheck` for a selected repository path.

## Flow

The CLI keeps a plain `verify PATH` call on the legacy direct CrossHair path. When structured options are selected, ContractLedger inventories behavior conditions, applies the requested backend selection and assurance policy, launches isolated target workers, and aggregates each backend attempt per condition. CrossHair symbolic evidence and Hypothesis concrete examples remain distinct. `typecheck PATH` delegates to BasedPyright.

## Failure cases

Missing optional backends, invalid target or contract source, backend crashes, timeouts, unsupported semantics, and insufficient concrete examples are reported without being inferred as a counterexample. A contract counterexample is preserved and cannot be masked by a later backend attempt. Worker processes are not security sandboxes.
