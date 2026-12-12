---
schema_version: 4
id: constraint-0036
kind: constraint
type: constraint
title:
  ContractLedger configuration and baseline live under the repository ledger
  directory
status: accepted
section: architecture_constraints
order: 80
version: 7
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

The repository commits ContractLedger configuration and its approved baseline under `.ledger/contractledger/`.
