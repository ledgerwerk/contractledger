---
schema_version: 4
id: block-0055
kind: block
type: white_box
title: Optional verification runners
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 40
version: 13
diagram: null
quality_characteristics:
  - minimal compatibility dependency footprint
  - explicit external execution boundary
tags:
  - optional-tools
  - subprocess
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes CrossHair and BasedPyright as external processes.
  - path: pyproject.toml
    role: implements
    reason: Declares verifier packages in the optional verification extra.
  - path: tests/test_cli.py
    role: validates
    reason: Covers verifier command and missing-tool behavior.
links:
  - rel: implements
    target: content-0028
    reason: External optional verifier execution implements this requirement.
---

## Motivation

Offer deeper symbolic and type analysis without expanding the native runtime or importing verifier libraries into ContractLedger.

## Contained building blocks

`contractledger.runners` locates and invokes CrossHair and BasedPyright as external processes only when the corresponding command is selected. Packaging declares them in an optional verification extra.

## Important interfaces

The runner delegates subprocess output and exit status. Symbolic execution can execute analyzed target code, so the caller must trust the target or provide an appropriate external sandbox.
