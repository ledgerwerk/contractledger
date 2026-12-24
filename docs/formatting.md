# Contract formatting

`contractledger format` formats only recognized contract expressions inside Python docstrings. It is not a general Python formatter and does not replace Ruff. Ruff remains responsible for formatting and linting Python source outside contract declarations.

## Multiline expression syntax

`pre:`, `post:`, `post[]:`, `post[name,...]:`, and class-level `inv:` expressions may use explicitly parenthesized multiline syntax:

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

The opening parenthesis must follow the clause marker. ContractLedger uses Python tokenization and expression parsing to find the closing parenthesis, so nested delimiters, comments, and strings remain part of the expression. Existing single-line declarations continue to work. Class-level `inv:` is supported; class-level `pre:` and `post:` are not class contract semantics.

`raises:` and `Effects:` keep their existing metadata syntax. The formatter does not rewrite them. If a `raises:` declaration or an `Effects:` entry cannot fit the effective limit, the formatter reports it rather than changing its meaning.

## Commands

Run from the project root:

```bash
contractledger format --check
contractledger format --diff
contractledger format --write
contractledger format src/module.py other/module.py --check --json
```

The default is a read-only check. `--check`, `--diff`, and `--write` are mutually exclusive. Multiple files or directories may be selected; omitted paths mean the repository root. Discovery honors ContractLedger include and exclude settings. Symbolic-link targets are refused.

Exit status is `0` when the selected contracts are clean or a write succeeds, `1` for overlong or unformattable contract declarations, and `2` for invocation, source, I/O, or strict policy failures. `--diff` prints a unified diff without writing source. `--write` is an explicit repair action.

## Effective line-length policy

Formatting policy is resolved separately for each source file from Ruff's effective settings, including nested configuration and `extend`. The formatter uses the strictest applicable value among Ruff `line-length`, Ruff's E501 `lint.pycodestyle.max-line-length`, and a configured or command-line ContractLedger limit. ContractLedger measures physical source lines, including indentation and clause prefixes. Its Unicode-width calculation follows tab stops and wide characters. It checks contract declarations only; Ruff remains responsible for general Python lines.

Configure the policy in `.ledger/contractledger/config.toml`:

```toml
[formatting]
line_length = "auto"
strict = false
# ruff_config = ".ruff.toml"
```

`line_length` accepts `"auto"` or a positive integer. An integer adds an explicit maximum; it does not relax a stricter Ruff or E501 limit. `ruff_config` selects a Ruff configuration when automatic discovery is not the policy used by the repository. The command-line `--line-length` and `--ruff-config` options override their corresponding configuration inputs.

The package default is `line_length = "auto"` and `strict = false`. When Ruff settings cannot be queried, an explicit integer is used as an unverified limit; otherwise ContractLedger reports the unverified policy and uses 88 as a fallback. With `strict = true`, unresolved policy prevents a write and returns status 2. ContractLedger's own repository opts into strict policy.

## Safe rewrite behavior

For each candidate, ContractLedger works from discovered source spans without importing the target module. It wraps only expression tokens, preserving token spelling, comments, literals, clause order, captures, and unrelated docstring prose. It reparses the candidate and rediscovers the file before writing. A candidate is refused if the canonical expression AST, declaration metadata, or source invariants change. An unbreakable token or comment is reported as unformattable instead of being split or rewritten.

Automatic rewriting is refused when a source span cannot be mapped reliably, including some escaped or adjacent docstrings. Check and diff remain available for diagnosis. Writes use a sibling temporary file and atomic per-file replacement, preserve the original newline style and permissions, and refuse a source that changed after planning. This is atomic per file, not a transaction across the repository. A write run rechecks the resulting files and reports failure if another formatting pass would still change them.

Formatting never edits `.ledger/contractledger/baseline.json`. Schema-3 baselines compare behavior expressions by canonical AST structure, so whitespace and redundant outer parentheses do not change that expression identity. Schema-1 and schema-2 baselines retain their historical raw-expression identity; a cosmetic rewrite can therefore appear as baseline drift for an older baseline. Review that drift and use the explicit baseline approval or managed synchronization lifecycle separately. Never accept or sync a baseline merely because formatting changed source text. See [Approved baselines](baselines.md).

## Pre-commit and CI

This repository's pre-commit hook runs `contractledger format --check` before Ruff, scans the configured repository surface, and never writes files. CI runs the same check before Ruff lint and format checks. Install ContractLedger in the environment used by the local pre-commit executable. If the check reports a fixable declaration, review `contractledger format --diff`, run `contractledger format --write` explicitly, inspect the source diff, then rerun the formatter check, Ruff, ContractLedger checks, and baseline diff. CI and hooks do not accept or synchronize baselines.

CrossHair has its own PEP 316 docstring parser. Native ContractLedger support for multiline clauses does not imply that every CrossHair version can consume them. See [Verification](verification.md) for the observed compatibility and fallback behavior.
