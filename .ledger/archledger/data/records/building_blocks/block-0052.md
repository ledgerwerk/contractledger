---
schema_version: 4
id: block-0052
kind: block
type: white_box
title: CLI orchestration and human dashboard
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 10
version: 19
diagram: diagram-0072
quality_characteristics:
  - separate machine and human output
  - deterministic command behavior
tags:
  - cli
  - presentation
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Coordinates CLI commands and output.
  - path: contractledger/model.py
    role: implements
    reason: Defines structured result and finding models.
  - path: contractledger/view.py
    role: implements
    reason: Renders human-readable dashboard output.
  - path: tests/test_cli.py
    role: validates
    reason: Exercises command parsing, output, and exit status.
links:
  - rel: implements
    target: block-0051
    reason: The CLI component provides the public command-line interface.
  - rel: implements
    target: content-0026
    reason: Structured CLI results and exit behavior implement this requirement.
  - rel: implements
    target: content-0027
    reason: The separate dashboard implements this requirement.
---

## Motivation

Place command dispatch and presentation at the application boundary so native analysis, baseline handling, and optional subprocesses share predictable CLI behavior.

## Contained building blocks

- `contractledger.cli` parses commands, resolves the working-directory project root, and coordinates operations.
- `contractledger.model` carries structured findings, export identities, signatures, declaration categories, and results.
- `contractledger.view` renders the human dashboard separately from JSON.

## Important interfaces

The CLI offers aggregate scan summaries, symbol details, public and declaration-focused filters, focused export and signature inspection, and non-executing verifier preflight. Machine clients consume structured output and exit status rather than dashboard text. Pure-only verification is opt-in and selects declarations marked pure; that metadata is not a safety guarantee.
