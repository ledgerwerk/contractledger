---
schema_version: 4
id: context-0039
kind: context
type: context_interface
title: ContractLedger reads repository configuration
status: accepted
section: context_and_scope
order: 30
version: 10
context_kind: technical
partner: "`.ledger/contractledger/config.toml`"
inputs:
  - TOML configuration file or built-in defaults
outputs:
  - Validated include/exclude, public-contract, and timeout settings
  - Configuration error findings
channels:
  - Local filesystem reads
body_format: markdown
source_refs:
  - path: contractledger/config.py
    role: implements
    reason: Loads and validates configuration.
  - path: .ledger/contractledger/config.toml
    role: documents
    reason: Contains the repository's self-check configuration.
---

The CLI loads `.ledger/contractledger/config.toml` relative to the current working directory and uses validated analysis, contract, and verification settings.
