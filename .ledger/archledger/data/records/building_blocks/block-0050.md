---
schema_version: 4
id: block-0050
kind: block
type: black_box
title: ContractLedger command-line application
status: accepted
section: building_block_view
level: 1
parent: block-0074
order: 10
version: 36
interfaces:
  - block-0051
location:
  - Local repository root selected by the current working directory
  - Installed Python console entry point
fulfilled_requirements:
  - content-0023
  - content-0024
  - content-0025
  - content-0026
  - content-0027
  - content-0028
risks:
  - risk-0065
  - risk-0066
tags:
  - python
  - cli
  - contract-analysis
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Orchestrates commands, repository scope, output, and exit behavior.
  - path: pyproject.toml
    role: implements
    reason: Defines the package, Python support, console entry point, and optional extras.
  - path: README.md
    role: documents
    reason: States the product purpose and v0.1 boundaries.
links:
  - rel: relates_to
    target: block-0051
    reason: The public CLI and JSON boundary is the application’s external interface.
  - rel: relates_to
    target: block-0052
    reason: The component is part of the ContractLedger package decomposition.
  - rel: relates_to
    target: block-0053
    reason: The component is part of the ContractLedger package decomposition.
  - rel: relates_to
    target: block-0054
    reason: The component is part of the ContractLedger package decomposition.
  - rel: relates_to
    target: block-0055
    reason: The component is part of the ContractLedger package decomposition.
  - rel: implements
    target: content-0023
    reason: The package implements the stated ContractLedger v0.1 behavior.
  - rel: implements
    target: content-0024
    reason: The package implements the stated ContractLedger v0.1 behavior.
  - rel: implements
    target: content-0025
    reason: The package implements the stated ContractLedger v0.1 behavior.
  - rel: implements
    target: content-0026
    reason: The package implements the stated ContractLedger v0.1 behavior.
  - rel: implements
    target: content-0027
    reason: The package implements the stated ContractLedger v0.1 behavior.
  - rel: implements
    target: content-0028
    reason: The package implements the stated ContractLedger v0.1 behavior.
---

## Purpose and responsibility

ContractLedger is a local Python command-line application for discovering and validating declared contracts in a repository. It reads repository configuration, inspects Python source without importing target modules, compares the full repository contract set with the configured baseline snapshot, and reports human-readable or versioned JSON results. Manual mode is the default and requires explicit acceptance; managed mode is opt-in and provides validated synchronization of generated state. Optional symbolic and type analysis runs through separate external tools.

## Boundary

ContractLedger validates declarations and reports baseline drift. It does not infer effects, prove implementation correctness, or make external verifiers part of its mandatory runtime.
