# Configuration

ContractLedger reads `.ledger/contractledger/config.toml` relative to the current working directory, which is treated as the project root. `contractledger init` creates this default file when it is absent:

```toml
schema_version = 1

[analysis]
include = []
exclude = [
  ".git",
  ".ledger",
  ".venv",
  "__pycache__",
  "build",
  "dist",
  "tests",
]

[contracts]
require_public = false

[verification]
crosshair_timeout = 10
```

## `analysis.include`

A list of repository-relative path prefixes. An empty list means no include restriction. Matching is path-prefix matching, not glob matching. A prefix matches the named path and descendants separated by `/`.

## `analysis.exclude`

A list of path component names. A path is excluded if any relative path component equals an item in the list. This is not glob syntax.

## `contracts.require_public`

A boolean. When true, each discovered public symbol must contain at least one contract clause or effect declaration. See [Contract language](contracts.md#public-symbols) for the current public-symbol definition.

## `verification.crosshair_timeout`

A positive integer, defaulting to 10 seconds. `verify` uses this value unless `--timeout` overrides it.

## Errors

Malformed TOML, an unsupported schema version, wrong section types, wrong field types, and non-positive timeouts are configuration errors. The CLI reports them with exit code 2.
