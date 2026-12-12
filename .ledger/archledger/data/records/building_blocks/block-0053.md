---
schema_version: 4
id: block-0053
kind: block
type: white_box
title: Source discovery and declaration checks
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 20
version: 15
diagram: diagram-0073
quality_characteristics:
  - no target imports during native discovery
  - fail-closed source inspection
tags:
  - ast
  - source-analysis
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Reads source with UTF-8 decoding and discovers declarations with the AST.
  - path: contractledger/checks.py
    role: implements
    reason: Validates declaration syntax and configured public contracts.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers source parsing and contract discovery behavior.
links:
  - rel: implements
    target: content-0023
    reason: Source discovery and declaration checks implement this requirement.
  - rel: implements
    target: content-0024
    reason: Source discovery and declaration checks implement this requirement.
---

## Motivation

Discover declaration structure and validate configured contract syntax without importing inspected modules.

## Contained building blocks

- `contractledger.contracts` reads Python source as UTF-8 and parses its abstract syntax tree to discover declarations.
- `contractledger.checks` validates declarations and configured public-contract requirements.

## Important interfaces

Produces structured contract data and findings for the CLI and baseline comparison. Syntax or decoding failures remain visible as findings.
