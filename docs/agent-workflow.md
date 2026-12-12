# Agent workflow

This page explains the repository agent procedure described by [`skills/contractledger/SKILL.md`](https://github.com/ledgerwerk/contractledger/blob/main/skills/contractledger/SKILL.md). The skill is concise and normative; this page gives the reasons for each step.

## Before editing

```bash
contractledger baseline diff --json
contractledger scan PATH --json
contractledger inspect PATH:QUALNAME --json
```

Check the approved state and inspect the target declaration before editing. If the baseline is missing or drifted, report it. Do not silently approve a new baseline.

## After editing

```bash
contractledger check PATH --json
contractledger baseline diff --json
contractledger typecheck PATH
```

`check` validates the target and compares the complete repository baseline, even when `PATH` is narrow. `baseline diff` is the explicit approval/drift gate. Run type checking when BasedPyright is installed. Run CrossHair only when the target is trusted and symbolic analysis is appropriate.

## Intentional contract changes

A change to an approved precondition, postcondition, invariant, `raises` declaration, or effect is a separate approval decision from an implementation edit. Review the full resulting contract set and its diff. Only after explicit human approval should the repository baseline be replaced:

```bash
contractledger baseline accept
contractledger baseline diff --json
```

Never accept a baseline automatically merely to make a failing check green.

## Machine versus human output

Agents should consume JSON commands, not parse the terminal dashboard. Use `check PATH --json` for a blocking verification result and `baseline diff --json` for repository-wide approval state. `status` and `view` are observational surfaces.
