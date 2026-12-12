from __future__ import annotations

import ast

from .config import Config
from .model import Finding, SymbolContract


def validate(symbols: list[SymbolContract], config: Config) -> list[Finding]:
    """Effects:
    pure"""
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
                continue
            if not clause.expression:
                findings.append(
                    Finding(
                        "error",
                        "empty-clause",
                        symbol.symbol,
                        f"{clause.kind} has no expression",
                    )
                )
                continue
            try:
                ast.parse(clause.expression, mode="eval")
            except SyntaxError as exc:
                findings.append(
                    Finding(
                        "error",
                        "invalid-expression",
                        symbol.symbol,
                        f"{clause.raw!r}: {exc.msg}",
                    )
                )
        if "pure" in symbol.effects and len(symbol.effects) > 1:
            findings.append(
                Finding(
                    "error",
                    "conflicting-effects",
                    symbol.symbol,
                    "'pure' cannot be combined with other effects",
                )
            )
        if config.require_public and symbol.is_public and not symbol.has_contract:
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
    return findings
