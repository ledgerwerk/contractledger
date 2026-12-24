# Verification layers

ContractLedger separates non-executing declaration checks, optional type checking, and execution-based contract verification. Each layer answers a different question.

## 1. Native declaration checks

Native discovery and `check` parse source with the AST and do not import or execute target modules. They cover:

- AST discovery of functions, classes, methods, and declarations;
- clause parsing and expression syntax validation;
- configured public-contract coverage;
- approved repository-wide baseline drift.

These checks validate declarations and approval state. They do not prove that the implementation satisfies a contract.

## 2. BasedPyright

Install and run the external type checker:

```bash
python -m pip install 'contractledger[verify]'
contractledger typecheck PATH
```

BasedPyright runs as an optional external process. ContractLedger delegates its output and exit status; it does not translate them into contract evidence.

## 3. Legacy CrossHair invocation

The existing invocation remains available and is still the default:

```bash
python -m pip install 'contractledger[verify]'
contractledger verify PATH
contractledger verify PATH --timeout 20
contractledger verify PATH --pure-only
contractledger verify PATH --plan --json
```

Without structured options, `verify PATH` delegates path-wide analysis to CrossHair and preserves its output and exit status. `--timeout` remains CrossHair's per-condition timeout. `--plan --json` is an AST preflight and does not execute target modules or start CrossHair.

## Multiline contract compatibility

Native discovery and checks support explicitly parenthesized multiline `pre`, `post`, post-capture, and `inv` expressions. CrossHair parses PEP 316 docstrings independently. The tested CrossHair 0.0.118 does not accept these multiline clauses; ContractLedger reports `multiline_contract_unsupported` for its legacy and structured CrossHair paths rather than silently dropping a condition or treating it as confirmed. Recheck this behavior against the installed CrossHair version when upgrading.

With structured `auto` or `all`, Hypothesis may retain an explicit fallback attempt for a condition CrossHair cannot parse. A `tested` result is concrete evidence, not proof. The `strict-symbolic` policy remains unsatisfied unless CrossHair confirms every required condition.

## 4. Structured, condition-level verification

Structured verification isolates targets in worker processes and reports evidence per contract condition. Install Hypothesis with its dedicated optional extra, or install both extras when using fallback:

```bash
python -m pip install 'contractledger[verification]'
python -m pip install 'contractledger[verify,verification]'
```

Examples:

```bash
contractledger verify PATH --backend crosshair --policy strict-symbolic --json
contractledger verify PATH --backend hypothesis --policy tested --json
contractledger verify PATH --backend auto --policy tested --json
contractledger verify PATH --backend all --policy tested --json
```

The structured report uses `schema_version: 2`. It includes target and condition source locations, each backend attempt, diagnostics, elapsed time, valid and rejected example counts, and coverage gaps.

Backend selection:

- `crosshair` runs symbolic analysis only.
- `hypothesis` runs concrete property testing only.
- `auto` runs CrossHair first, then uses Hypothesis for conditions that are unsupported, inconclusive, timed out, or had an engine error. A CrossHair counterexample is not hidden by fallback.
- `all` runs both backends and retains their independent evidence.

Policies:

- `strict-symbolic` is the default for structured verification. Every required condition must have a CrossHair `confirmed` attempt. Hypothesis testing alone does not satisfy this policy.
- `tested` accepts each required condition only when it is symbolically `confirmed` or has at least `--min-valid-examples` valid Hypothesis examples. The default threshold is 100. This is concrete testing, not proof.

`--timeout` remains CrossHair's per-condition timeout. `--total-timeout` bounds the complete structured run. If omitted, the total budget is derived from the condition count and per-condition timeout. `--strategy-module` may be repeated to import trusted Hypothesis strategy registrations in worker processes.

Conditions are reported individually. `confirmed` is symbolic evidence within CrossHair's analysis scope, not an unconditional mathematical proof. `tested` means valid concrete examples passed. `counterexample` identifies a violated postcondition or unexpected target exception for a valid input. `inconclusive`, `unsupported`, `timeout`, and `engine_error` do not establish correctness. Preconditions constrain analysis and are reported as skipped, not as proved postconditions.

Pydantic validators remain active during Hypothesis input construction. See the [Pydantic verification recovery reference](https://github.com/ledgerwerk/contractledger/blob/main/skills/contractledger/references/pydantic-verification.md) for valid-input strategies and failure classification.

All execution-based verification runs trusted project code. Subprocess isolation limits failure propagation; it is not a security sandbox. See [Security](security.md).
