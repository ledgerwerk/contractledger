---
schema_version: 4
id: block-0074
kind: block
type: white_box
title: Repository workspace and local execution context
status: accepted
section: building_block_view
level: 1
parent: null
order: 50
version: 12
diagram: diagram-0072
quality_characteristics:
  - reproducible local repository scope
  - reviewable configuration and baseline
tags:
  - workspace
  - local-execution
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: documents
    reason: Defines the local Python package and CLI entry points.
  - path: .ledger/contractledger/config.toml
    role: documents
    reason: Stores repository-specific ContractLedger configuration.
  - path: .ledger/contractledger/baseline.json
    role: documents
    reason: Stores the approved repository-wide baseline.
  - path: .github/workflows/tests.yml
    role: validates
    reason: CI invokes the CLI and project verification gates.
links:
  - rel: relates_to
    target: block-0050
    reason: The ContractLedger application runs within this repository workspace context.
---

## Motivation

Place the ContractLedger application in its actual local operating context: a Python repository selected by the current working directory, with reviewable configuration and baseline files and optional CI or verifier processes.

## Contained building blocks

- ContractLedger command-line application (`block-0050`).
- Repository Python source, configuration, and approved baseline under the selected checkout.
- Optional external verification tools and CI jobs that invoke the public CLI.

## Important interfaces

The checkout is the source of inspected code and repository settings. Optional tools are selected explicitly and remain outside the mandatory runtime.
