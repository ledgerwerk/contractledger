# CLI reference

Run commands from the project root. Paths resolve from the current working directory, scanned targets must remain inside the project root, and source files must be `.py` files. Unreadable, invalid UTF-8, or syntactically invalid Python source fails closed.

| Command                    | Purpose                                                                             | Options                                                                                                                                                     | Exit behavior                                                       |
| -------------------------- | ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `init`                     | Create the default config if missing                                                | none                                                                                                                                                        | 0 success, 2 configuration/environment problem                      |
| `scan [PATH]`              | Discover contracts, optionally filtered                                             | `--json`, `--summary`, `--symbols`, `--public`, `--behavior`, `--effects`                                                                                   | 0 clean scan, 1 scan finding                                        |
| `check [PATH]`             | Validate the target and approved repository baseline                                | `--json`                                                                                                                                                    | 0 success, 1 verification failure                                   |
| `inspect SYMBOL`           | Inspect a discovered symbol, export identity, or signature                          | `--json`, `--exports` or `--signature`                                                                                                                      | 0 found, 2 unknown symbol or invocation problem                     |
| `format [PATH...]`         | Check, diff, or safely write contract expressions                                   | `--check`, `--diff`, `--write`, `--json`, `--line-length`, `--ruff-config`                                                                                  | 0 clean/write, 1 formatting finding, 2 invocation or policy failure |
| `status [PATH]`            | Report coverage, findings, effect inventory, evidence freshness, and baseline state | `--json`                                                                                                                                                    | 0/1 based on validation findings                                    |
| `view [PATH]`              | Render the human dashboard with effect and evidence summaries                       | `--width`, `--no-color`                                                                                                                                     | 0/1 based on validation findings                                    |
| `baseline accept`          | Replace the approved repository-wide baseline after review                          | none                                                                                                                                                        | 0 success, 1 validation failure                                     |
| `baseline sync`            | Update a managed repository-wide baseline after validation                          | `--json`                                                                                                                                                    | 0 success, 1 validation failure, 2 wrong baseline mode              |
| `baseline diff`            | Compare the repository with its approved baseline                                   | `--json`                                                                                                                                                    | 0 clean, 1 drift, 2 missing baseline or invocation problem          |
| `verify [PATH]`            | Symbolic or structured condition-level verification, optionally changed-only        | `--timeout`, `--pure-only`, `--plan --json`, `--backend`, `--policy`, `--total-timeout`, `--min-valid-examples`, `--strategy-module`, `--changed`, `--base` | Legacy delegated status; structured 0/1/2/3                         |
| `effects scan/check/graph` | Inventory, check, or explain static effects                                         | `--json`; `effects check --strict`                                                                                                                          | Inventory/audit returns 0; strict errors return 1                   |
| `effects verify`           | Run pytest in a child process with runtime audit observation                        | `--strict`, `--json`, pytest args after `--`                                                                                                                | Preserve pytest status; strict incomplete evidence returns 1        |
| `impact`                   | Explain conservative test impact for a Git base                                     | `--base`, `--json`                                                                                                                                          | 0 plan generated                                                    |
| `test`                     | Run full, learning, or changed pytest selection                                     | `--all`, `--learn`, `--changed`, `--base`, pytest args after `--`                                                                                           | Preserve pytest status; uncertainty may force the full suite        |
| `typecheck [PATH]`         | Delegate type checking to BasedPyright                                              | none                                                                                                                                                        | Delegated tool status, or 2 if unavailable                          |
| `capabilities`             | Report supported feature semantics                                                  | `--json`                                                                                                                                                    | 0                                                                   |
| `--version`                | Print the installed package version                                                 | none                                                                                                                                                        | 0                                                                   |

`format` defaults to a read-only check and accepts multiple files or directories. `--diff` is read-only; `--write` is explicit, validates the candidate before atomic per-file replacement, and never modifies a baseline. See [Contract formatting](formatting.md) for line-length policy, diagnostics, and safety details.

## Approval gates and observational commands

`check` is a blocking verification command and converts approved baseline drift into errors. `baseline diff` is the canonical approval/drift gate. `status` and `view` show repository drift, but are observational surfaces and are not substitutes for `baseline diff`.

`baseline accept` scans and validates before writing. It refuses to write a baseline when validation errors are present. Baseline acceptance is always repository-wide. A path-scoped `check PATH` validates that target and also compares the complete repository contract set against the baseline.

## Paths and failures

Paths resolve from the current working directory. Targets outside the project root are rejected. A single source target must be a `.py` file; directory scans discover Python files. Source that cannot be read, decoded as UTF-8, or parsed as Python produces a finding rather than being silently skipped.

## Scan summaries and filters

`scan --json` retains the detailed symbol records for compatibility. Add `--summary` to omit the `symbols` and detailed `findings` arrays. The compact response contains aggregate counts and finding counts by code. Add `--symbols` with `--summary` when both counts and detailed records are needed. Filters may be combined and are intersected: `--public`, `--behavior`, and `--effects`. Public selection uses name-based visibility in names mode and resolved exports in exports mode.

```bash
contractledger scan --summary --json
contractledger scan src --public --behavior --json
contractledger scan --summary --symbols --json
```

Discovery caches parsed per-file results under `.ledger/contractledger-cache/`. The cache is disposable, ignored by Git, and invalidated by source content, relative path, parser/cache schema, and configuration changes. It may be deleted without affecting contract or baseline state.

## Focused inspection

`inspect SYMBOL --signature --json` returns canonical signature data. `inspect SYMBOL --exports --json` returns export identities that resolve to the declaration. An exported identity such as `pkg.api:make` can be used as `SYMBOL` in exports mode. The two focused modes are mutually exclusive. The default inspect response remains the complete symbol record.

## Verifier preflight and structured verification

`verify PATH --plan --json` performs non-executing AST discovery and reports eligible explicitly pure declarations, skipped behavioral declarations, and declarations without behavioral clauses. It does not invoke CrossHair or execute target modules. The preflight uses schema version 1.

`verify PATH --pure-only` passes only declarations with behavior clauses and exactly the `pure` effect declaration to CrossHair, using their file and line locations. Declarations with no effect metadata or any non-pure effect are skipped. A `pure` declaration is metadata, not proof that the implementation is safe or pure.

The plain `verify PATH` invocation remains a legacy direct CrossHair call. Structured condition-level reports are selected with `--json`, `--backend`, `--policy`, `--total-timeout`, a non-default `--min-valid-examples`, or `--strategy-module`; they use schema version 2. `--backend` accepts `crosshair`, `hypothesis`, `auto`, or `all`. `auto` falls back to Hypothesis for unsupported, inconclusive, timed-out, or engine-error conditions, but preserves counterexamples. `all` records both backend attempts.

`strict-symbolic` is the structured default and requires a CrossHair `confirmed` attempt for every required condition. `tested` accepts symbolic confirmation or enough valid Hypothesis examples for every required condition. `--min-valid-examples` defaults to 100. Concrete tests are not proof, and a Hypothesis-only run should select `--policy tested` when concrete evidence is the intended assurance.

`--timeout` remains CrossHair's per-condition timeout. `--total-timeout` bounds the complete structured run. Repeat `--strategy-module` to register custom Hypothesis strategies. Missing or unsupported backends, engine errors, timeouts, counterexamples, and insufficient coverage remain distinct in condition-level JSON. See [Machine interface](machine-interface.md) for the report schema and [Verification migration notes](verification-migration.md) for compatibility guidance.

## Effect-aware and incremental execution

Effect analysis, conservative impact fallback, runtime observation, and changed contract verification are documented in [Effect-aware and incremental verification](effect-aware-verification.md). `effects scan/check/graph` emit deterministic schema-1 JSON. `effects verify --json` reserves stdout for its report and forwards pytest output to stderr. `test` preserves pytest exit codes and reports fallback and evidence status on stderr.

## Dashboard

```bash
contractledger view
contractledger view path/to/package
contractledger view --width 88
contractledger view --no-color
```

The renderer clamps the width to 72–120 columns and honors `NO_COLOR`. It is intended for people, not for machine parsing.
