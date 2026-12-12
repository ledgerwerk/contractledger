---
schema_version: 4
id: quality-0064
kind: quality
type: quality_scenario
title: Emit deterministic machine-readable findings
status: accepted
section: quality_requirements
order: 30
version: 17
quality: interoperability
source: CI job or coding agent consuming ContractLedger machine output.
stimulus:
  Run the same JSON-producing command repeatedly with unchanged repository
  state and configuration.
environment: same_checkout_and_configuration
artifact: Schema-versioned JSON result and process exit status.
response: The CLI emits structured findings separately from human dashboard presentation.
response_measure:
  Two repeated runs produce identical JSON data and the same exit
  status for unchanged inputs.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Separates JSON output and command result from human presentation.
  - path: contractledger/model.py
    role: implements
    reason: Defines structured result fields.
  - path: tests/test_cli.py
    role: validates
    reason: Covers structured command output and process outcomes.
links:
  - rel: validates
    target: content-0026
    reason: The scenario exercises deterministic machine output behavior.
  - rel: relates_to
    target: strategy-0048
    reason: Machine JSON and the human dashboard remain separate interfaces.
---

A CI job or coding agent repeats the same structured scan against an unchanged checkout and configuration. ContractLedger emits a versioned JSON result whose finding order, values, and exit status are stable for the same inputs, independent of the human dashboard rendering.
