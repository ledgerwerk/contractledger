---
schema_version: 4
id: constraint-0030
kind: constraint
type: constraint
title: Keep runtime dependencies minimal
status: accepted
section: architecture_constraints
order: 20
version: 13
category: technical
impact:
  Additional runtime dependencies beyond the conditional TOML parser compatibility
  requirement increase installation and maintenance cost; verifier and development
  tooling remain optional.
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason:
      Keeps runtime dependencies empty while placing verifier and development
      tools in optional groups.
    role: implements
  - path: contractledger/config.py
    reason: Uses standard-library tomllib without a conditional parser dependency.
    role: implements
  - path: tests/test_config.py
    reason: Validates configuration parsing with the standard-library TOML implementation.
    role: validates
  - path: tests/test_packaging.py
    reason:
      Checks that built metadata has no tomli requirement and retains optional
      extras.
    role: validates
---

The runtime dependency footprint remains minimal. Python 3.11 and newer use standard-library `tomllib` for configuration parsing, so no compatibility dependency is required. Optional verifier and development tools remain separate dependency groups.
