# Machine interface

This page documents ContractLedger's JSON interface for coding agents and CI. Native command envelopes generally use `schema_version: 1` and are emitted with sorted keys and indentation. Structured `verify` reports use `schema_version: 2`; `verify --plan --json` remains schema 1. The envelope version is distinct from the contract baseline schema.

## Exit codes

- `0`: native result is clean or the structured verification policy is satisfied;
- `1`: native findings or a structured verification counterexample;
- `2`: invocation, configuration, environment, structured invalid source/contract, or legacy optional-tool startup problem;
- `3`: structured verification did not establish the requested assurance, including timeouts, unsupported conditions, engine errors, and insufficient valid examples.

Legacy `verify PATH` and `typecheck PATH` delegate the selected external tool's output and exit status. The structured `verify` report uses the documented 0–3 statuses above.

## Contract formatting

`format --json` uses the native `schema_version: 1` envelope and reports `mode` (`check`, `diff`, or `write`), `ok`, per-file results, findings, and summary counts. Check is the default mode. Exit status is `0` for a clean check or successful write, `1` for overlong or unformattable contract declarations, and `2` for invocation, source, I/O, or strict policy failures.

Each file result includes `path` and `file`, `changed`, the effective `line_length`, its `line_length_source`, whether that policy was verified, and any mismatch flag. A finding includes its diagnostic `code`, level, path/file, symbol, `clause_kind`, `source_span`, `actual_width`, effective `line_length`, and `fixable`. A source span uses one-based line numbers and zero-based columns. `--diff --json` adds a unified `diff` string to each file result. `--check` and `--diff` do not write source or baseline files. The formatter never accepts or synchronizes a baseline.

Important formatter diagnostics include `contract-line-too-long`, `contract-unformattable`, `format-policy-unresolved`, and `unsafe-format-rewrite`. A strict unresolved policy or unsafe rewrite is an exit-2 failure; an unformattable declaration is an exit-1 finding and prevents writes for the planned files.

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

The response also includes `effect_analysis` (policy, counts of inferred effect edges and unresolved symbol pairs, finding count, and latest observed event count) and `incremental_evidence` (`status` and invalidation `reasons`). Evidence status is `missing`, `incomplete`, `stale`, or `fresh`. These summaries are observational and do not alter `ok` or baseline status.

## Verification preflight and condition evidence

## Effect reports

`effects scan --json` and `effects check --json` emit schema-1 `EffectReport` objects with `policy`, `registry_version`, `registry_fingerprint`, `ok`, sorted `symbols`, and sorted `findings`. Each symbol distinguishes `declared`, `inferred`, and `unresolved` effects and may contain deterministic `witnesses`. A finding contains a stable code, severity, relative path and line, symbol, declaration and inferred sets, evidence kind, call chain, and remediation. `scan` uses inventory policy. `check` uses audit policy unless `--strict` or `[effects].mode = "strict"` selects strict policy.

```json
{
  "schema_version": 1,
  "policy": "audit",
  "registry_version": 1,
  "ok": true,
  "symbols": [
    {
      "symbol": "app:load_text#function:0",
      "declared": ["filesystem-read"],
      "inferred": ["filesystem-read"],
      "unresolved": [],
      "witnesses": []
    }
  ],
  "findings": []
}
```

`effects graph --json` wraps the graph and effect report as `graph` and `effects`. Its root is rendered as `.` and source paths are repository-relative. `effects verify --json` includes `pytest_exit_status`, a `runtime` report, and `runtime_findings`. Pytest stdout and stderr are sent to stderr so stdout remains one JSON value. Runtime events contain effect category, event type, test ID, relative source location, uncertainty, and an aggregate count, not event arguments. Strict verification can return 1 for static/runtime effect findings or incomplete attribution; a nonzero pytest status is preserved.

## Impact and incremental state

`impact --json` emits a schema-1 plan with `base_commit`, changed and impacted symbol lists, selected pytest node IDs, selection reasons, unresolved edges, `evidence_quality`, `full_run_required`, and `fallback_reasons`. `selected_tests` can be empty when a full run is required; that is not a successful no-tests plan. Callers must inspect `full_run_required` and the reasons.

`test --all`, `test --learn`, and `test --changed` forward pytest's exit status. Fallback and evidence status are printed on stderr. A completed pytest run does not mean evidence is complete: learning requires full selection and usable per-test coverage contexts. If optional pytest-cov is unavailable, the run can pass while evidence remains incomplete. The runner reports this and changed selection falls back to the full suite.

`verify --changed --base REF --json` retains the ordinary condition-level schema-2 report and adds a `cache` object with enabled state, hits, misses, and an optional warning. Only passing reports are eligible for reuse. Fallback or force-full verification disables cache reuse for that run.

`verify PATH --plan --json` reports `eligible`, `skipped`, and `clause_less` records and counts. Eligible symbols have behavior clauses and exactly the declared effect `pure`. Skipped behavior declarations either have non-pure effects or no effects declaration. The plan reads source through AST discovery, does not import inspected modules, and does not invoke CrossHair. This preflight retains `schema_version: 1`.

`verify PATH --pure-only` sends only declarations with behavior clauses and exactly the `pure` effect declaration to CrossHair, using their file and line locations. Declarations with no effect metadata or any non-pure effect are skipped. This metadata-based selection is not proof of purity or safety.

Structured condition-level verification is selected by `--json`, `--backend`, `--policy`, `--total-timeout`, a non-default `--min-valid-examples`, or `--strategy-module`. It emits `schema_version: 2` with target and condition inventories, source locations, backend attempts, diagnostics, counts, and coverage gaps. Preconditions are listed as skipped assumptions, not as proved postconditions.

The `--backend` values are `crosshair`, `hypothesis`, `auto`, and `all`. `auto` falls back from CrossHair to Hypothesis for unsupported, inconclusive, timed-out, or engine-error conditions, but does not hide a counterexample. `all` retains independent results from both backends.

`strict-symbolic` is the default policy for structured output and requires a CrossHair `confirmed` attempt for every required condition. `tested` accepts each required condition when it is symbolically confirmed or has at least `--min-valid-examples` valid Hypothesis examples. The default threshold is 100; concrete testing is not proof.

`--timeout` remains the CrossHair per-condition timeout. `--total-timeout` is the whole structured-run budget. Repeat `--strategy-module` to import registered Hypothesis strategies into workers. Verification workers execute trusted code and are not security sandboxes; see [Security](security.md).

## Structured verification report

Structured `verify --json` output includes a `schema_version: 2` report with `target`, `backend_selection`, `backends`, `policy`, `budgets`, `summary`, `conditions`, `targets`, `skipped`, and `coverage_gaps`. Each condition has a stable condition ID, kind, source location, required flag, aggregate status, and separate backend attempts. Attempts retain backend status, diagnostic code, timing and backend-specific evidence such as valid examples or counterexamples.

```json
{
  "schema_version": 2,
  "ok": false,
  "status": "assurance_not_established",
  "backend_selection": "auto",
  "backends": ["crosshair", "hypothesis"],
  "policy": "strict-symbolic",
  "conditions": [
    {
      "id": "post:0",
      "kind": "post",
      "source": { "path": "example.py", "line": 8 },
      "required": true,
      "status": "tested",
      "attempts": [
        {
          "backend": "crosshair",
          "status": "engine_error",
          "diagnostic_code": "crosshair_internal"
        },
        { "backend": "hypothesis", "status": "tested", "valid_examples": 100 }
      ]
    }
  ],
  "coverage_gaps": [
    {
      "target": "example.check",
      "condition": "post:0",
      "backend": "crosshair",
      "status": "engine_error",
      "diagnostic_code": "crosshair_internal"
    }
  ]
}
```

The example illustrates an unsuccessful strict-symbolic policy even though Hypothesis tested the condition. `confirmed` is symbolic evidence within CrossHair's scope. `tested` is concrete evidence and is never proof. `counterexample` is a violation for a valid input. `inconclusive`, `unsupported`, `timeout`, and `engine_error` do not establish correctness. Preconditions appear as skipped assumptions rather than required postconditions. A structured run exits 3 when required assurance is not established.

## Baselines

Native command and verifier-preflight envelopes use schema 1. Structured `verify` reports use schema 2. The file `.ledger/contractledger/baseline.json` has its own schema version. Baseline schemas 1 and 2 retain their historical raw-expression identity; new schema-3 snapshots use canonical AST expression identity for behavior clauses. See [Approved baselines](baselines.md) for baseline migration and trust semantics.

## Fields to rely on

Use `schema_version` to select the CLI envelope, `ok` for command-level success where present, and documented command-specific fields such as `findings`, baseline drift categories, scan summaries, verifier plan lists, and coverage counts. Do not parse `view` output or infer baseline approval from `status.ok`.

## Recommended agent gates

```bash
contractledger status --json
contractledger check PATH --json
contractledger baseline diff --json
contractledger scan --summary --json
contractledger format --check
```
