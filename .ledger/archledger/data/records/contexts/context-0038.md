---
schema_version: 4
id: context-0038
kind: context
type: context_interface
title: ContractLedger reads local Python source
status: accepted
section: context_and_scope
order: 20
version: 9
context_kind: technical
partner: Repository Python source
inputs:
  - Repository-relative Python source files
outputs:
  - Discovered symbols
  - Source and syntax findings
channels:
  - Local filesystem reads
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Reads and parses Python source with the AST.
---

The discovery component reads `.py` files under the selected repository root, decodes them as UTF-8, parses their ASTs, and returns discovered symbols and findings without importing target modules.
