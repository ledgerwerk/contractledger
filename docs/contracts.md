# Contract language

This page describes declarations discovered in Python docstrings. ContractLedger parses Python source with the AST and does not import inspected modules during native discovery, validation, or preflight planning.

## Function and method clauses

A function or method docstring can declare:

```text
pre: EXPRESSION
post: EXPRESSION
post[]: EXPRESSION
post[name,...]: EXPRESSION
raises: EXCEPTION_DECLARATION
```

`post[]` and `post[name,...]` follow PEP 316-style clause spellings. ContractLedger records the clause text and syntax-checks non-`raises` expressions as Python expressions. It does not execute them during discovery or `check`, nor does it validate exception names in `raises:`. A `raises:` clause must contain a non-empty declaration.

Expression clauses may span physical lines when the expression is explicitly parenthesized. The opening parenthesis must follow the clause marker; nested parentheses, strings, and comments are parsed as Python tokens:

```python
def approve(record: Record) -> bool:
    """Approve a record.

    pre: (
        record.owner is not None
        and record.status != "blocked"
    )
    post[previous_status]: (
        __return__ is True
        and record.status == "approved"
        and previous_status != record.status
    )
    """
    return True
```

The same syntax is supported for `post[]` and class-level `inv:`. ContractLedger does not evaluate these expressions during discovery or native checks. `raises:` and `Effects:` retain their existing metadata syntax and are not rewritten by the contract formatter; overlong metadata is reported when its source span is available.

## Class clauses

Class docstrings may declare invariants:

```text
inv: EXPRESSION
```

Class discovery retains `inv:` clauses. Class-level `pre:` and `post:` text is not supported as class contract semantics.

## Effects metadata

Effects are declared in an `Effects:` block:

```text
Effects:
    pure
```

The standard vocabulary also includes `filesystem-read`, `filesystem-write`, `network-read`, `network-write`, `system-time`, `system-random`, `process-io`, `process-identity`, `process-execution`, `process-state`, `process-exit`, `environment-read`, `environment-write`, `python-state`, `console-read`, `console-write`, `callback-execution`, `in-memory-mutation`, `dynamic-import`, and `cache`.

`[effects].mode` selects `warn` (the default) or `strict` handling for unknown and noncanonical names. Projects can add kebab-case names with `[effects].allow`. Aliases such as `random` and `process_exec` are reported as noncanonical and should be replaced by their canonical names. `pure` cannot be combined with another effect.

Effects remain declaration metadata in existing contract and baseline checks. The separate `effects scan/check/graph` commands perform best-effort AST inference and transitive propagation over a versioned registry; they report known effects and unresolved sites without importing target modules. This is not complete effect inference. The existing direct AST purity checks remain conservative, and runtime audit observation covers only supported events. Neither static nor runtime reports are a sandbox or proof of purity. See [Effect-aware and incremental verification](effect-aware-verification.md) for the analysis model and limits.

## Validation and findings

- Non-`raises` expressions are syntax-checked with Python expression parsing. Empty expressions fail.
- `raises:` must be non-empty but is not executed during discovery or `check`.
- Contracted functions with untyped parameters receive a warning. `self` and `cls` are exempt from the missing-annotation warning.
- Contracted functions without a return annotation receive a warning.
- When `contracts.require_public = true`, each discovered public symbol must contain at least one clause or effect declaration.

## Public symbols

With `contracts.public_mode = "names"` (the default), public means:

- a top-level class or function whose name does not start with `_`;
- a method of a public class whose name does not start with `_`.

Nested functions and classes inside functions are not public API. A nested class directly inside a public class is public when its name and enclosing class names are public. Members under a private class are not public. With `contracts.require_public = true`, each discovered public symbol must contain at least one behavior clause or effects declaration.

## Static public exports

Set `contracts.public_mode = "exports"` and configure one or more `contracts.public_modules` patterns to model the exported API. ContractLedger statically parses literal `__all__` declarations and import aliases, then resolves in-repository re-exports without importing target modules. Cycles, dynamic `__all__`, unresolved imports, and missing configured modules produce findings. Export identities and their resolved definitions are distinct baseline identities. Use `scan --public` to select this configured public surface.

## Callable signatures

ContractLedger captures canonical AST signatures for functions, methods, and constructors. Signature data includes parameter names and kinds, defaults, annotations, return annotation, and relevant decorators. Formatting changes do not alter the canonical signature. In `public_mode = "exports"`, signature protection defaults to enabled. In names mode, opt in with `contracts.protect_signatures = true`. Signatures are stored separately from behavior and effects, so body-only changes are not signature drift.

## What the baseline means

> A clean baseline means the approved **contract declaration** has not changed. It does not mean the implementation has not changed and does not establish semantic correctness.

See [Approved baselines](baselines.md) for fingerprint and trust boundaries.
