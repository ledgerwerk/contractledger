---
schema_version: 4
id: constraint-0030
kind: constraint
type: constraint
title: Keep runtime dependencies minimal and compatibility-specific
status: accepted
section: architecture_constraints
order: 20
version: 10
category: technical
impact:
  Additional runtime dependencies beyond the conditional TOML parser compatibility
  requirement increase installation and maintenance cost; verifier and development
  tooling remain optional.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason:
      Declares conditional tomli for Python 3.10 and keeps verifier and development
      tools in optional groups.
---

The runtime dependency footprint must remain minimal. Python 3.10 requires the conditional `tomli` compatibility dependency for TOML parsing; Python 3.11 and newer use the standard-library `tomllib`. Optional verifier and development tools remain separate dependency groups.
