from __future__ import annotations

import ast
from difflib import SequenceMatcher

from .config import Config
from .effects import effect_name_finding
from .model import Clause, ExportContract, Finding, SymbolContract


def _validate_effects(symbol: SymbolContract, config: Config) -> list[Finding]:
    findings: list[Finding] = []
    for effect in symbol.effects:
        issue = effect_name_finding(effect, config.effects_allow)
        if issue is not None:
            code, message = issue
            level = "error" if config.effects_mode == "strict" else "warning"
            findings.append(Finding(level, code, symbol.symbol, message))
    if "pure" in symbol.effects and len(symbol.effects) > 1:
        findings.append(
            Finding(
                "error",
                "conflicting-effects",
                symbol.symbol,
                "'pure' cannot be combined with other effects",
            )
        )
    purity = symbol.purity_facts
    if "pure" in symbol.effects and purity is not None:
        if purity.mutates_self:
            findings.append(
                Finding(
                    "error",
                    "pure-mutates-self",
                    symbol.symbol,
                    "pure declaration conflicts with direct self mutation",
                )
            )
        if purity.writes_global:
            findings.append(
                Finding(
                    "error",
                    "pure-writes-global",
                    symbol.symbol,
                    "pure declaration conflicts with direct global assignment",
                )
            )
        if purity.known_effectful_calls:
            calls = ", ".join(purity.known_effectful_calls)
            findings.append(
                Finding(
                    "warning",
                    "pure-calls-known-effectful-symbol",
                    symbol.symbol,
                    f"pure declaration calls known effectful symbol(s): {calls}",
                )
            )
    return findings


def _snapshot_names(kind: str) -> tuple[str, ...] | None:
    if kind == "post":
        return ()
    if not kind.startswith("post[") or not kind.endswith("]"):
        return None
    content = kind[5:-1]
    if not content.strip():
        return ()
    names = tuple(name.strip() for name in content.split(","))
    if any(not name.isidentifier() for name in names):
        return None
    return names


def _reserved_name_suggestion(name: str) -> str | None:
    if (
        name != "__return__"
        and name.startswith("__")
        and SequenceMatcher(None, name, "__return__").ratio() >= 0.8
    ):
        return "__return__"
    return None


def _reserved_name_findings(tree: ast.AST, symbol: SymbolContract) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name) or node.id in seen:
            continue
        seen.add(node.id)
        suggestion = _reserved_name_suggestion(node.id)
        if suggestion is not None:
            findings.append(
                Finding(
                    "error",
                    "reserved-name-typo",
                    symbol.symbol,
                    f"{node.id!r} looks like a misspelling of {suggestion!r}",
                )
            )
    return findings


def _validate_post_snapshot(clause: Clause, symbol: SymbolContract) -> list[Finding]:
    names = _snapshot_names(clause.kind)
    if names is None:
        return [
            Finding(
                "error",
                "invalid-post-snapshot",
                symbol.symbol,
                f"Malformed post snapshot declaration {clause.kind!r}",
            )
        ]
    if len(set(names)) != len(names):
        return [
            Finding(
                "error",
                "duplicate-post-snapshot",
                symbol.symbol,
                f"Post snapshot names must be unique in {clause.kind!r}",
            )
        ]
    findings: list[Finding] = []
    allowed_names = set(symbol.parameters) | {"__return__"}
    for name in names:
        suggestion = _reserved_name_suggestion(name)
        if suggestion is not None:
            findings.append(
                Finding(
                    "error",
                    "reserved-name-typo",
                    symbol.symbol,
                    f"{name!r} looks like a misspelling of {suggestion!r}",
                )
            )
        elif name not in allowed_names:
            findings.append(
                Finding(
                    "warning",
                    "unknown-post-snapshot",
                    symbol.symbol,
                    f"Post snapshot name {name!r} is not a parameter or allowed contract name",
                )
            )
    return findings


def _simple_exception_name(expression: str) -> bool:
    return all(part.isidentifier() for part in expression.split("."))


def validate(
    symbols: list[SymbolContract],
    config: Config,
    exports: tuple[ExportContract, ...] = (),
) -> list[Finding]:
    """post[]: (
        all(finding.level in ("error", "warning") and bool(finding.code) for finding in __return__)
    )

    Effects:
    pure"""  # noqa: E501
    findings: list[Finding] = []
    for symbol in symbols:
        for clause in symbol.clauses:
            if clause.kind == "raises":
                if not clause.expression:
                    findings.append(
                        Finding(
                            "error",
                            "empty-raises",
                            symbol.symbol,
                            "raises: must name an exception",
                        )
                    )
                elif not _simple_exception_name(clause.expression):
                    findings.append(
                        Finding(
                            "error",
                            "invalid-raises",
                            symbol.symbol,
                            f"Malformed raises declaration {clause.expression!r}",
                        )
                    )
                continue
            if clause.kind.startswith("post"):
                findings.extend(_validate_post_snapshot(clause, symbol))
            if not clause.expression:
                findings.append(
                    Finding(
                        "error",
                        "empty-clause",
                        symbol.symbol,
                        f"{clause.kind} has no expression",
                        source_span=clause.source_span,
                    )
                )
                continue
            try:
                tree = ast.parse(clause.expression, mode="eval")
            except SyntaxError as exc:
                findings.append(
                    Finding(
                        "error",
                        "invalid-expression",
                        symbol.symbol,
                        f"{clause.raw!r}: {exc.msg}",
                        source_span=clause.source_span,
                    )
                )
            else:
                findings.extend(_reserved_name_findings(tree, symbol))
        findings.extend(_validate_effects(symbol, config))
        if (
            config.require_public
            and config.public_mode == "names"
            and symbol.is_public
            and not symbol.has_declaration
        ):
            findings.append(
                Finding(
                    "error",
                    "missing-contract",
                    symbol.symbol,
                    "public symbol has no contract",
                )
            )
        if symbol.kind in ("function", "async_function") and symbol.has_contract:
            missing = set(symbol.parameters) - set(symbol.annotated_parameters)
            missing.discard("self")
            missing.discard("cls")
            if missing:
                findings.append(
                    Finding(
                        "warning",
                        "untyped-parameters",
                        symbol.symbol,
                        "untyped parameters: " + ", ".join(sorted(missing)),
                    )
                )
            if not symbol.return_annotated:
                findings.append(
                    Finding(
                        "warning",
                        "untyped-return",
                        symbol.symbol,
                        "contracted function has no return annotation",
                    )
                )
    if config.require_public and config.public_mode == "exports":
        symbols_by_id = {symbol.symbol: symbol for symbol in symbols}
        for export in exports:
            definition = symbols_by_id.get(export.definition)
            if definition is None or not definition.has_declaration:
                findings.append(
                    Finding(
                        "error",
                        "missing-contract",
                        export.symbol,
                        "public export origin has no behavior or effects declaration",
                    )
                )
    return findings
