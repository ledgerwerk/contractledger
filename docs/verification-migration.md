# Verification migration notes

ContractLedger adds structured condition-level verification without changing the existing default `verify PATH` behavior.

## Existing invocations

The following remain legacy CrossHair invocations:

```bash
contractledger verify PATH
contractledger verify PATH --timeout 20
contractledger verify PATH --pure-only
```

They preserve the existing CrossHair delegation and output behavior. `--timeout` remains the per-condition CrossHair timeout. It is not the whole-run budget.

`contractledger verify PATH --plan --json` remains a non-executing AST preflight with `schema_version: 1`. It reports eligible declarations, skipped behavioral declarations, and declarations without behavior clauses; it does not start either verification backend.

## Structured reports

Structured condition-level reports use `schema_version: 2`. The structured path is selected by `--json`, `--backend`, `--policy`, `--total-timeout`, a non-default `--min-valid-examples`, or `--strategy-module`.

Start with an explicit backend and policy:

```bash
contractledger verify PATH --backend crosshair --policy strict-symbolic --json
contractledger verify PATH --backend hypothesis --policy tested --json
```

The available backends are `crosshair`, `hypothesis`, `auto`, and `all`. `auto` runs CrossHair first and falls back to Hypothesis for unsupported, inconclusive, timed-out, or engine-error conditions. It does not fall back over a counterexample. `all` retains attempts from both backends.

## Multiline conditions

ContractLedger accepts explicitly parenthesized multiline behavior expressions natively, but CrossHair's PEP 316 parser is independent. CrossHair 0.0.118 was verified to reject multiline PEP 316 clauses, so the legacy and structured CrossHair paths report `multiline_contract_unsupported` instead of silently omitting the condition. `auto` and `all` may retain a Hypothesis fallback attempt. That result is `tested`, not symbolic confirmation, and does not satisfy `strict-symbolic` by itself. Verify compatibility again when changing CrossHair versions.

`strict-symbolic` is the structured default and requires CrossHair confirmation for every required condition. A Hypothesis result cannot satisfy this policy. The `tested` policy accepts symbolic confirmation or at least the configured number of valid Hypothesis examples for every required condition. The default threshold is 100. Concrete tests are not proof.

`--total-timeout` sets the whole structured-run wall-clock budget. If omitted, ContractLedger derives a budget from the condition count and per-condition timeout. `--min-valid-examples` controls the minimum valid Hypothesis examples. `--strategy-module` may be repeated to import custom strategy registrations in worker processes.

## Reading statuses and exit codes

Structured condition statuses distinguish `confirmed`, `tested`, `counterexample`, `inconclusive`, `unsupported`, `timeout`, `engine_error`, and `skipped`. A structured command exits:

- `0` when the selected policy is satisfied;
- `1` when a required condition has a counterexample;
- `2` for invocation, configuration, environment, or invalid source/contract errors;
- `3` when required assurance was not established.

A fallback result of `tested` remains visible alongside the original CrossHair attempt. Under `strict-symbolic`, that run exits 3 unless CrossHair confirms all required conditions. Engine errors and timeouts are not counterexamples. Review each condition and its attempts instead of treating the file-level status as a proof claim.

Both backends and custom strategy modules execute trusted project code. Subprocess isolation is for fault containment, not security. See [Verification](verification.md) and [Security](security.md).
