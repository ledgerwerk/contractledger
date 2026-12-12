# Machine interface

This page documents ContractLedger's JSON interface for coding agents and CI. JSON uses `schema_version: 1` and is emitted with sorted keys and indentation. The versioned envelope is not a promise of backwards-compatible field stability across every 0.1.x release.

## Exit codes

- `0`: success or clean result;
- `1`: source, contract, or baseline verification failure;
- `2`: invocation, configuration, environment, or optional-tool problem.

`verify` and `typecheck` delegate output and exit status to external tools, except that a missing optional tool returns 2.

## Representative responses

### `scan --json`

```json
{
  "schema_version": 1,
  "ok": true,
  "symbols": [],
  "findings": [],
  "summary": { "contracted": 0, "symbols": 0 }
}
```

### `check --json`

```json
{
  "schema_version": 1,
  "ok": true,
  "findings": [],
  "baseline": null
}
```

`baseline` is null when no approved baseline exists. A check can still pass without one if source and declarations validate.

### `inspect SYMBOL --json`

A successful response has `ok: true` and a `symbol` object containing the discovered declaration, clauses, effects, source location, and annotation data. An unknown symbol has `ok: false`, a structured finding, and exit code 2.

```json
{
  "schema_version": 1,
  "ok": true,
  "symbol": {
    "symbol": "example.py:transfer",
    "path": "example.py",
    "qualname": "transfer",
    "kind": "function",
    "is_public": true,
    "parameters": ["amount"],
    "annotated_parameters": ["amount"],
    "return_annotated": true,
    "clauses": [],
    "effects": [],
    "docstring_present": true,
    "source_hash": "<sha256>",
    "has_contract": false,
    "lineno": 1,
    "end_lineno": 2
  }
}
```

### `status --json`

```json
{
  "schema_version": 1,
  "ok": true,
  "target": ".",
  "symbols": 0,
  "contracted": 0,
  "public_symbols": 0,
  "public_contracted": 0,
  "contract_coverage": 1.0,
  "public_contract_coverage": 1.0,
  "all_symbol_contract_coverage": 1.0,
  "validation_errors": 0,
  "validation_warnings": 0,
  "findings": [],
  "baseline_present": false,
  "baseline_scope": "repository",
  "baseline": null
}
```

`status` is observational: it reports drift but does not make drift a blocking baseline-approval result.

### `baseline diff --json`

```json
{
  "schema_version": 1,
  "ok": true,
  "clean": true,
  "added": [],
  "changed": [],
  "removed": []
}
```

### `capabilities --json`

```json
{
  "schema_version": 1,
  "ok": true,
  "capabilities": {
    "ast_discovery": true,
    "fail_closed_discovery": true,
    "pep316_contracts": true,
    "class_invariants": true,
    "effects_metadata": true,
    "effect_inference": false,
    "baseline_protection": true,
    "baseline_scope": "repository",
    "crosshair": "external_optional",
    "basedpyright": "external_optional",
    "json": true,
    "terminal_dashboard": true,
    "incremental_dependency_graph": false
  }
}
```

## Fields to rely on

Use `schema_version` to select the interface version, `ok` for command-level success where present, and command-specific documented fields such as `findings`, baseline drift lists, and coverage counts. Do not parse `view` or infer baseline approval from `status.ok`.

## Recommended agent gates

```bash
contractledger check PATH --json
contractledger baseline diff --json
```
