# CLI reference

Run commands from the project root. Paths resolve from the current working directory, scanned targets must remain inside the project root, and source files must be `.py` files. Unreadable, invalid UTF-8, or syntactically invalid Python source fails closed.

| Command            | Purpose                                                    | JSON            | Exit behavior                                              |
| ------------------ | ---------------------------------------------------------- | --------------- | ---------------------------------------------------------- |
| `init`             | Create the default config if missing                       | No              | 0 success, 2 configuration/environment problem             |
| `scan [PATH]`      | Discover source contracts                                  | `--json`        | 0 clean scan, 1 scan finding                               |
| `check [PATH]`     | Validate the target and approved repository baseline       | `--json`        | 0 success, 1 verification failure                          |
| `inspect SYMBOL`   | Inspect one discovered symbol                              | `--json`        | 0 found, 2 unknown symbol or invocation problem            |
| `status [PATH]`    | Report coverage, findings, and baseline state              | `--json`        | 0/1 based on validation findings                           |
| `view [PATH]`      | Render the human dashboard                                 | No              | 0/1 based on validation findings                           |
| `baseline accept`  | Replace the approved repository-wide baseline after review | No              | 0 success, 1 validation failure                            |
| `baseline diff`    | Compare the repository with its approved baseline          | `--json`        | 0 clean, 1 drift, 2 missing baseline or invocation problem |
| `verify [PATH]`    | Delegate symbolic analysis to CrossHair                    | External output | Delegated tool status, or 2 if unavailable                 |
| `typecheck [PATH]` | Delegate type checking to BasedPyright                     | External output | Delegated tool status, or 2 if unavailable                 |
| `capabilities`     | Report supported feature semantics                         | `--json`        | 0                                                          |
| `--version`        | Print the installed package version                        | No              | 0                                                          |

## Approval gates and observational commands

`check` is a blocking verification command and converts approved baseline drift into errors. `baseline diff` is the canonical approval/drift gate. `status` and `view` show repository drift, but are observational surfaces and are not substitutes for `baseline diff`.

`baseline accept` scans and validates before writing. It refuses to write a baseline when validation errors are present. Baseline acceptance is always repository-wide. A path-scoped `check PATH` validates that target and also compares the complete repository contract set against the baseline.

## Paths and failures

Paths resolve from the current working directory. Targets outside the project root are rejected. A single source target must be a `.py` file; directory scans discover Python files. Source that cannot be read, decoded as UTF-8, or parsed as Python produces a finding rather than being silently skipped.

## Dashboard

```bash
contractledger view
contractledger view path/to/package
contractledger view --width 88
contractledger view --no-color
```

The renderer clamps the width to 72–120 columns and honors `NO_COLOR`. It is intended for people, not for machine parsing.
