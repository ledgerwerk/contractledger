---
schema_version: 4
id: runtime-0056
kind: runtime
type: runtime_scenario
title: Scan and check repository contracts
status: accepted
section: runtime_view
order: 10
version: 17
participants:
  - Developer or CI job
  - ContractLedger CLI
  - Repository Python source
  - Repository configuration
  - Approved baseline
trigger: A user or CI job invokes contractledger check in the intended repository.
result:
  Declaration findings and repository-wide baseline drift are reported; ordinary
  check does not write the baseline.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Coordinates check execution and output.
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers Python declarations without importing targets.
  - path: contractledger/baseline.py
    role: implements
    reason: Compares the full repository contract payload with the approved baseline.
  - path: tests/test_cli.py
    role: validates
    reason: Covers check behavior and baseline scope for targeted paths.
links:
  - rel: validates
    target: content-0023
    reason: The scenario exercises this repository check requirement.
  - rel: validates
    target: content-0024
    reason: The scenario exercises this repository check requirement.
  - rel: validates
    target: content-0025
    reason: The scenario exercises this repository check requirement.
---

A developer or CI job runs `contractledger check` from the repository root. ContractLedger loads the repository configuration, inspects the requested source and the complete repository contract set, validates declarations, and compares the full set with the approved baseline. The CLI reports findings and drift without changing the baseline. JSON mode preserves the machine interface; the process exit status communicates the result.
