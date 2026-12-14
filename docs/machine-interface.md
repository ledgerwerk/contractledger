# Machine interface

This page documents ContractLedger's JSON interface for coding agents and CI. Native command envelopes use `schema_version: 1` and are emitted with sorted keys and indentation. The envelope version is distinct from the contract baseline schema. Fields may be added within the envelope version; command-specific output modes are described below.

## Exit codes

- `0`: success or clean result;
- `1`: source, contract, or baseline verification failure;
- `2`: invocation, configuration, environment, or optional-tool problem.

`verify` and `typecheck` normally delegate output and exit status to external tools. `verify --plan --json` is a native preflight response and does not invoke CrossHair.

## Scan output

`scan --json` includes detailed symbol records and findings. `scan --summary --json` omits those arrays and returns aggregate counts with finding counts by code. `--symbols` can be combined with `--summary` to include detailed records. The `--public`, `--behavior`, and `--effects` filters can be combined and select their intersection.

```json
{
  "finding_counts": {
    "by_code": {},
    "errors": 0,
    "warnings": 0
  },
  "ok": true,
  "schema_version": 1,
  "summary": {
    "behavior_contracts": 1,
    "contracted": 1,
    "declarations": 1,
    "effect_declarations": 1,
    "exports": 0,
    "filters": {
      "behavior": false,
      "effects": false,
      "public": false
    },
    "finding_count": 0,
    "symbols": 1
  }
}
```

Without `--summary`, the response also contains `symbols` and `findings`. Each symbol includes declaration, behavior, effects, canonical signature, purity facts, and source-location data where available. In export mode, `--public` selects declarations resolved from the configured public module surface. The per-file AST cache is disposable and does not change JSON semantics.

## Check output

A successful `check --json` response has `ok: true`, a `findings` array, and a `baseline` summary or null when no baseline exists. Baseline drift categories include public API additions/removals/retargeting, protected signature changes, behavior changes, and effects changes. `check PATH` still compares the complete repository baseline.

```json
{
  "baseline": null,
  "findings": [],
  "ok": true,
  "schema_version": 1
}
```

## Focused inspection

`inspect SYMBOL --json` returns a full symbol record. Use `--signature` for just the symbol identity and canonical signature, or `--exports` for resolved public export identities. These focused flags are mutually exclusive. In export mode, an identity such as `pkg.api:make` can be supplied as `SYMBOL`.

```json
{
  "ok": true,
  "schema_version": 1,
  "signature": {
    "decorators": [],
    "kind": "function",
    "parameters": [
      {
        "annotation": "Name(id='int', ctx=Load())",
        "default": null,
        "kind": "positional_or_keyword",
        "name": "amount"
      }
    ],
    "return_annotation": "Name(id='int', ctx=Load())"
  },
  "symbol": "example.py:transfer"
}
```

An unknown symbol has `ok: false`, a structured `unknown-symbol` finding, and exit code 2.

## Status and quality audit

`status --json` reports coverage, validation findings, public surface mode, and repository-wide baseline state. It includes a `quality_audit` object with non-blocking counts such as classes without invariants, effects-only declarations, public API functions without behavior, and postconditions without `__return__`. Audit counts do not affect `ok` or the command exit status.

## Verification preflight

`verify PATH --plan --json` reports `eligible`, `skipped`, and `clause_less` records and counts. Eligible symbols have behavior clauses and exactly the declared effect `pure`. Skipped behavior declarations either have non-pure effects or no effects declaration. Clause-less declarations are listed separately. The plan reads source through AST discovery, does not import inspected modules, and does not invoke CrossHair.

`verify PATH --pure-only` sends only eligible declarations to CrossHair using source file and line targets. This is metadata-based selection, not proof of purity or safety. Default `verify PATH` remains a path-wide external invocation.

## Baselines

The JSON envelope remains schema 1. The file `.ledger/contractledger/baseline.json` has its own schema version. Schema 2 separates public identity, resolved definition, optional signature, behavior, and effects. Schema-1 baselines remain readable but provide no signature or export-identity guarantee. See [Approved baselines](baselines.md) for migration and trust semantics.

## Fields to rely on

Use `schema_version` to select the CLI envelope, `ok` for command-level success where present, and documented command-specific fields such as `findings`, baseline drift categories, scan summaries, verifier plan lists, and coverage counts. Do not parse `view` output or infer baseline approval from `status.ok`.

## Recommended agent gates

```bash
contractledger status --json
contractledger check PATH --json
contractledger baseline diff --json
contractledger scan --summary --json
```
