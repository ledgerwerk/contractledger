---
schema_version: 4
id: constraint-0036
kind: constraint
type: constraint
title: ContractLedger baseline configuration and snapshot live under the ledger directory
status: accepted
section: architecture_constraints
order: 80
version: 9
category: organizational
impact:
  The approved contract set and its configuration are reviewable repository
  state and must remain aligned with implementation and CI.
body_format: markdown
source_refs:
  - path: .ledger/contractledger/config.toml
    role: implements
    reason: Stores the repository self-check scope and public-contract policy.
  - path: .ledger/contractledger/baseline.json
    role: implements
    reason: Stores the approved repository-wide contract payload.
---

The repository keeps ContractLedger configuration and its repository-wide contract snapshot under `.ledger/contractledger/`. Manual mode treats the snapshot as an explicitly approved baseline. Managed mode treats it as generated state that can be synchronized only after source and contract validation succeeds. Both configuration and snapshot remain reviewable repository data aligned with implementation and CI.
