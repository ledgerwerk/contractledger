# ContractLedger agent workflow

Use ContractLedger before and after modifying contracted Python behavior. Treat an approved contract as normative unless the user explicitly requests and approves a contract change.

## Before editing

1. Run `contractledger baseline diff --json`.
2. If the baseline is missing or drifted, stop and report that state. Do not edit contracts or accept a baseline to hide it.
3. Locate the symbol with `contractledger scan PATH --json`.
4. Inspect it with `contractledger inspect PATH:QUALNAME --json`.
5. Review the approved preconditions, postconditions, invariants, raises declarations, and effects.

## While editing

- Preserve approved contracts and effects.
- Do not weaken, remove, or rewrite a contract merely to make verification pass.
- If requested behavior conflicts with an approved contract, report the conflict and request a decision.
- `Effects:` is declaration metadata in v0.1. Do not claim that ContractLedger inferred or enforced an effect.

## After editing

1. Run `contractledger check PATH --json`.
2. Run `contractledger baseline diff --json`. This is repository-wide even when `check` targets one path.
3. Run `contractledger typecheck PATH` when BasedPyright is installed.
4. Run `contractledger verify PATH` only when CrossHair is installed and the target is appropriate for symbolic execution.
5. Treat a CrossHair counterexample as actionable evidence. Do not describe the absence of a counterexample as proof.

## Baseline acceptance

`contractledger baseline accept` changes the repository's normative approved contract set.

- Never run it automatically to clear a failing check or diff.
- Accept an initial baseline only after its contracts have been reviewed and the user has approved that contract set.
- Accept a changed baseline only when the contract change itself is intentional and approved.
- After acceptance, rerun `contractledger baseline diff --json` and require `clean: true`.

## CrossHair safety

CrossHair executes analyzed Python code. Run it only on trusted code and prefer pure, self-contained targets. Do not run symbolic verification on untrusted or side-effectful code unless an appropriate external sandbox is in place.

## Human inspection

`contractledger view [PATH]` is a read-only terminal dashboard for humans. It summarizes coverage, validation findings, and repository-wide baseline drift. Do not use its rendered output for agent decisions. Continue to use `status --json`, `check --json`, and `baseline diff --json` for machine-readable evidence.
