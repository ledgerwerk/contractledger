# Agent workflow

This page explains the repository agent procedure described by [`skills/contractledger/SKILL.md`](https://github.com/ledgerwerk/contractledger/blob/main/skills/contractledger/SKILL.md). The skill is concise and normative; this page gives the reasons for each step.

## Before editing

```bash
contractledger baseline diff --json
contractledger scan --summary --json
contractledger scan PATH --public --behavior --json
contractledger inspect SYMBOL --signature --json
contractledger effects scan --json
```

Check the approved state and inspect the target declaration before editing. If the baseline is missing or drifted, report it. Do not silently approve a new baseline.

## After editing

```bash
contractledger format --check
contractledger check PATH --json
contractledger baseline diff --json
contractledger typecheck PATH
contractledger verify PATH --plan --json
```

For local iteration, inspect `contractledger impact --base HEAD --json` and use `contractledger test --changed --base HEAD`. The runner may broaden to the full suite when evidence is unavailable or impact is uncertain. Use `contractledger test --all` and the repository's existing verification gates before completion. Changed selection and cached verification are not correctness proofs. Install the optional `incremental` extra only when using testmon and coverage evidence. Review [Effect-aware and incremental verification](effect-aware-verification.md) for limits and fallback reasons.

`check` validates the target and compares the complete repository baseline, even when `PATH` is narrow. `baseline diff` is the explicit approval/drift gate. Run type checking when BasedPyright is installed. The verifier plan is an AST-only preflight and does not invoke CrossHair. Use `--pure-only` to select explicitly pure behavioral declarations; this metadata is not proof of purity or safety. Run CrossHair only when the target is trusted and symbolic analysis is appropriate.

`contractledger format --check` is read-only and checks contract expressions against the effective per-file Ruff/E501 policy. If it reports a safe fix, inspect `contractledger format --diff`, run `contractledger format --write` explicitly, review the source diff, and rerun formatting, Ruff, native checks, and baseline diff. Formatting does not approve or synchronize a baseline. See [Contract formatting](formatting.md) for multiline syntax and rewrite limits.

## Intentional contract changes

A change to an approved precondition, postcondition, invariant, `raises` declaration, or effect is a separate approval decision from an implementation edit. Review the full resulting contract set and its diff. Only after explicit human approval should the repository baseline be replaced:

```bash
contractledger baseline accept
contractledger baseline diff --json
```

Never accept a baseline automatically merely to make a failing check green.

## Machine versus human output

Agents should consume JSON commands, not parse the terminal dashboard. Use `check PATH --json` for a blocking verification result and `baseline diff --json` for repository-wide approval state. `status` and `view` are observational surfaces.
