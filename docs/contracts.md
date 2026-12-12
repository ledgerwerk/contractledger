# Contract language

This page is the v0.1 reference for declarations discovered in Python docstrings. ContractLedger parses Python source with the AST and does not import inspected modules during native discovery or `check`.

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

or:

```text
Effects:
    filesystem-read
    filesystem-write
```

In v0.1, effect values are arbitrary declaration strings. Duplicate values are deduplicated while preserving their first occurrence. `pure` cannot be combined with another effect. Effects are not inferred or enforced. They are protected by the approved baseline, whose fingerprint covers the declaration payload, not implementation semantics.

## Validation and findings

- Non-`raises` expressions are syntax-checked with Python expression parsing. Empty expressions fail.
- `raises:` must be non-empty but is not executed during discovery or `check`.
- Contracted functions with untyped parameters receive a warning. `self` and `cls` are exempt from the missing-annotation warning.
- Contracted functions without a return annotation receive a warning.
- When `contracts.require_public = true`, each discovered public symbol must contain at least one clause or effect declaration.

## Public symbols

With `contracts.require_public = true`, public means:

- a top-level class or function whose name does not start with `_`;
- a method of a public class whose name does not start with `_`.

Nested functions and classes inside functions are not public API. A nested class directly inside a public class is public when its name and enclosing class names are public. Members under a private class are not public. The check is based on discovered names, not runtime exports or `__all__`.

## What the baseline means

> A clean baseline means the approved **contract declaration** has not changed. It does not mean the implementation has not changed and does not establish semantic correctness.

See [Approved baselines](baselines.md) for fingerprint and trust boundaries.
