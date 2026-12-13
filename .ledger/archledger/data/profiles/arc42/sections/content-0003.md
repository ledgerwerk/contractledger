---
schema_version: 4
id: content-0003
kind: content
type: section
section: context_and_scope
title: Context and Scope
order: 30
status: accepted
version: 3
body_format: markdown
---

Users invoke the CLI from a repository root. ContractLedger reads Python source and repository configuration, optionally reads or writes a local contract snapshot according to the configured manual or managed baseline policy, and emits human-readable or structured JSON output. It delegates optional checks to external CrossHair and BasedPyright processes. See `contractledger/cli.py` and `contractledger/runners.py`.
