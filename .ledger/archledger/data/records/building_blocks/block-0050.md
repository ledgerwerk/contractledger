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
version: 41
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
    reason: Orchestrates commands, repository scope, output, and exit behavior.
    role: implements
  - path: pyproject.toml
    reason: Defines the package, Python support, console entry point, and optional extras.
    role: implements
  - path: README.md
    reason: States the current product purpose, contract-surface model, and safety limits.
    role: documents
  - path: contractledger/format_policy.py
    reason: Defines the repository's contract formatting policy.
    role: implements
  - path: contractledger/formatting.py
    reason: Implements contract formatting and formatting checks in the CLI application.
    role: implements
  - path: tests/test_format_policy.py
    reason: Covers contract formatting policy decisions.
    role: validates
  - path: tests/test_formatting.py
    reason: Covers source formatting behavior and idempotence.
    role: validates
links:
  - rel: relates_to
    target: block-0051
    reason: The public CLI and JSON boundary is the application’s external interface.
  - rel: relates_to
    target: block-0052
    reason: The CLI orchestration and dashboard are part of the application.
  - rel: relates_to
    target: block-0053
    reason: AST discovery and declaration checks are part of the application.
  - rel: relates_to
    target: block-0054
    reason: Configuration and baseline policy are part of the application.
  - rel: relates_to
    target: block-0055
    reason: Optional verification runners are part of the application.
  - rel: implements
    target: content-0023
    reason: The package implements non-importing public contract-surface discovery.
  - rel: implements
    target: content-0024
    reason:
      The package implements declaration validation and configured public-contract
      checks.
  - rel: implements
    target: content-0025
    reason:
      The package implements explicit repository-wide baseline policy and drift
      reporting.
  - rel: implements
    target: content-0026
    reason: The package implements versioned machine output and deterministic exit behavior.
  - rel: implements
    target: content-0027
    reason: The package provides a human dashboard with minimal runtime dependencies.
  - rel: implements
    target: content-0028
    reason: The package delegates optional symbolic and type analysis to external tools.
---

## Purpose and responsibility

ContractLedger is a local Python command-line application for discovering and validating declared contracts in a repository. It reads repository configuration, inspects Python source without importing target modules, resolves public exports, records callable signatures, separates behavior clauses from effects metadata, compares the full repository contract set with the configured baseline, and reports human-readable or versioned JSON results. Manual mode requires explicit acceptance; managed mode is opt-in and provides validated synchronization of generated state. Optional CrossHair symbolic analysis, Hypothesis concrete property testing, and BasedPyright type checking run through separate external tools. Structured contract verification aggregates backend evidence per condition.

## Boundary

ContractLedger validates declarations and reports baseline drift. It does not attempt complete effect inference or prove that implementation behavior satisfies declarations. Conservative AST checks may flag directly evidenced contradictions. Effect metadata does not establish safety, and optional external verifiers are not part of the native runtime.
