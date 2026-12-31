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
public_mode = "names"
public_modules = []
protect_signatures = false

[effects]
mode = "warn"
vocabulary = "standard"
allow = []
require_declarations = false

[formatting]
line_length = "auto"
strict = false

[verification]
crosshair_timeout = 10
```

## `analysis.include`

A list of repository-relative path prefixes. An empty list means no include restriction. Matching is path-prefix matching, not glob matching. A prefix matches the named path and descendants separated by `/`.

## `analysis.exclude`

A list of path component names. A path is excluded if any relative path component equals an item in the list. This is not glob syntax.

## `contracts.require_public`

A boolean. When true, each public symbol in the configured surface must contain at least one behavior clause or effects declaration. Public symbols use `public_mode`, described below.

## `contracts.public_mode`

`names` is the compatibility default and treats non-underscore declarations as public. `exports` uses the resolved export surface of configured modules and makes signature protection default to enabled.

## `contracts.public_modules`

A list of module patterns used only when `public_mode = "exports"`. Patterns are matched against repository module names, for example `pkg.api` or `pkg.api.*`. ContractLedger reads static `__all__` and import aliases from AST data without importing modules.

## `contracts.protect_signatures`

A boolean controlling whether public callable signatures are stored and checked in schema-2 and schema-3 baselines. It defaults to false in names mode and true in exports mode. Schema-1 baselines do not claim signature protection.

## `[effects]`

`mode` is `warn` (default) or `strict`. Unknown and noncanonical effect names warn or fail validation accordingly. `vocabulary` currently accepts `standard`; `allow` is a list of project-specific lowercase kebab-case additions. This validates declared names, not runtime behavior. Direct AST purity checks remain conservative and incomplete.

`require_declarations` is a boolean, defaulting to `false`. When enabled, static effect analysis reports symbols without an explicit `Effects:` declaration. Missing declarations remain distinct from an explicit `pure` declaration. This setting does not change baseline approval or automatically edit contracts.

## `[formatting]`

`line_length` accepts `"auto"` or a positive integer. With `"auto"`, ContractLedger asks Ruff for effective per-file settings, including nested configuration. A positive integer adds a limit; the stricter Ruff formatter, E501, or ContractLedger value wins. Use `ruff_config` to name a repository-relative Ruff config when automatic discovery does not match the repository's lint hook. The `--line-length` and `--ruff-config` command options provide per-run overrides.

`strict` controls what happens when Ruff settings cannot be queried or parsed. The package default is `false`: an explicit integer can be used as an unverified limit, or ContractLedger reports the unverified policy and uses an 88-character fallback. With `strict = true`, unresolved policy is an error and formatting writes are refused. The ContractLedger repository enables strict mode.

## Disposable scan cache

AST discovery uses a disposable cache at `.ledger/contractledger-cache/scan-cache.json`. Cache entries are keyed by parser and cache schema versions, relevant configuration, relative source path, and content hash. Configuration changes, modified or deleted files, and corrupted entries invalidate cached data. The cache is ignored by Git and can be deleted at any time.

## `verification.crosshair_timeout`

A positive integer, defaulting to 10 seconds. `verify` uses this value unless `--timeout` overrides it.

## Errors

Malformed TOML, an unsupported schema version, wrong section types, wrong field types, and non-positive timeouts are configuration errors. The CLI reports them with exit code 2.
