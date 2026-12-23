---
name: contractledger
description: Use ContractLedger to inspect and preserve Python behavior contracts, manage baseline drift, and verify contracted code before and after changes.
---

# ContractLedger agent workflow

Use ContractLedger before and after modifying contracted Python behavior. Treat an approved contract as normative unless the user explicitly requests and approves a contract change.

## Before editing

1. Run `contractledger status --json` and read `baseline_mode`.
2. Run `contractledger baseline diff --json`.
3. If the baseline is clean, continue.
4. If the baseline is missing or drifted:
   - manual mode: stop and report the drift. Continue only after the user reviews and approves the contract set.
   - managed mode: inspect the drift and run `contractledger baseline sync --json` only when source discovery and contract validation are clean. If synchronization fails, inspect and fix the source or baseline problem first. Do not overwrite a malformed baseline.
5. Use `contractledger scan --summary --json` for a bounded overview. Use `scan PATH --public`, `--behavior`, or `--effects` to filter; combine filters for an intersection.
6. Inspect the declaration with `contractledger inspect SYMBOL --json`. In names mode, use `PATH:QUALNAME`; in exports mode, an exported identity such as `pkg.api:make` also works. Use `--signature` for canonical callable signature data or `--exports` to see export identities.
7. Review its preconditions, postconditions, invariants, raises declarations, effects, and signature.

## While editing

- Preserve approved contracts and effects.
- Do not weaken, remove, or rewrite a contract merely to make verification pass.
- If requested behavior conflicts with an approved contract, report the conflict and request a decision.
- `Effects:` is declaration metadata. ContractLedger validates names and reports only limited, direct AST purity contradictions; it does not infer a complete effect set or enforce runtime effects.

## After editing

1. Run `contractledger check PATH --json`.
2. In managed mode, inspect any findings. If source discovery and contract validation are clean, run `contractledger baseline sync --json`; no user baseline approval prompt is needed.
3. Run `contractledger check PATH --json` again and `contractledger baseline diff --json`. Require a clean check and `clean: true`.
4. In manual mode, preserve the existing explicit approval workflow. Do not accept a changed baseline without user review and approval.
5. Run `contractledger typecheck PATH` when BasedPyright is installed.
6. Before symbolic analysis, use `contractledger verify PATH --plan --json` to inspect eligible, skipped, and clause-less declarations without executing targets. Use `--pure-only` when limiting CrossHair to declarations explicitly marked pure. That metadata is a selection hint, not proof; run CrossHair only on trusted targets when appropriate.
7. Treat a CrossHair counterexample as actionable evidence. Do not describe the absence of a counterexample as proof.

## Baseline policies

`[baseline].mode` defaults to `manual`. Managed mode is an explicit repository policy that treats the baseline as a generated snapshot of source contracts, not as a second approval boundary.

Schema-2 baselines separate public export identities, optional callable signatures, behavior clauses, and effects. Schema-1 files remain readable but provide no signature or export-identity guarantee. Implementation-body hashes are not blocking contracts. Migrate only through the repository's configured workflow: user-reviewed `baseline accept` in manual mode or validated `baseline sync` in managed mode.

### Manual mode

`contractledger baseline accept` changes the repository's normative approved contract set.

- Never run it automatically to clear a failing check or diff.
- Accept an initial or changed baseline only after the user reviews and approves that contract set.
- After acceptance, rerun `contractledger baseline diff --json` and require `clean: true`.

### Managed mode

Use `contractledger baseline sync --json` after intentional contract changes. Sync validates source and contracts before writing, refuses malformed baselines, and verifies the resulting diff. It is not approval, and it does not change Taskledger's user-only plan approval gate.

## CrossHair safety

CrossHair executes analyzed Python code. Run it only on trusted code and prefer pure, self-contained targets. Do not run symbolic verification on untrusted or side-effectful code unless an appropriate external sandbox is in place.

## Verification workflow and recovery

Use structured verification when choosing a backend or reporting CI evidence:

```bash
contractledger verify PATH --backend auto --policy tested --total-timeout 60 --json
```

`verify PATH` without structured options preserves the legacy CrossHair invocation. `--timeout` remains CrossHair's per-condition timeout. Structured reports use schema version 2 and retain condition-level attempts, source locations, backend versions, durations, diagnostics, coverage, and reproduction data. `--total-timeout` is a separate whole-run budget.

Select `crosshair`, `hypothesis`, `auto`, or `all` with `--backend`. `auto` tries Hypothesis after CrossHair reports an engine error, timeout, unsupported result, or inconclusive result. It does not hide a CrossHair counterexample. `all` runs every selected backend. The default structured policy is `strict-symbolic`, which requires CrossHair confirmation. `--policy tested` accepts a confirmed condition or at least `--min-valid-examples` concrete examples (100 by default); this is testing evidence, not proof. Repeat `--strategy-module MODULE` to load trusted Hypothesis strategy registrations.

Inspect every condition and attempt. Counterexamples require investigation. Engine errors and timeouts are not violations. Unsupported or inconclusive results are not confirmation. A successful fallback remains `tested`, and the original CrossHair failure remains in the report. Verification executes trusted project code and is not a sandbox.

| Observation                                        | Agent action                                                                                                                                                     |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Counterexample                                     | Reproduce it and compare behavior with the intended contract. Fix a real defect or request a specification decision.                                             |
| CrossHair internal error during model construction | Preserve the engine error, minimize the reproduction, and verify a pure core separately. Do not weaken contracts or change solver dependencies without evidence. |
| Pydantic rejects generated candidates              | Keep normal constructors and validators. Improve the strategy, and inspect rejected-candidate counts.                                                            |
| Timeout or inconclusive result                     | Isolate the target and review complexity and budgets. Fallback may provide tested evidence, not symbolic confirmation.                                           |
| No valid examples                                  | Fix the strategy or investigate the input domain. Report the condition as inconclusive.                                                                          |
| Symbolic confirmation                              | Name the exact confirmed conditions and remaining model or wrapper obligations.                                                                                  |
| Fallback passes                                    | Report tested, not confirmed, and preserve the original engine diagnostic.                                                                                       |
| Mixed module results                               | Report each target and condition independently. Continue unaffected targets and retain failures beside successes.                                                |

For a Pydantic recovery example and strategy registration, see [`references/pydantic-verification.md`](references/pydantic-verification.md).

## Human inspection

`contractledger view [PATH]` is a read-only terminal dashboard for humans. It summarizes coverage, validation findings, and repository-wide baseline drift. Do not use its rendered output for agent decisions. Continue to use `status --json`, `check --json`, and `baseline diff --json` for machine-readable evidence.
