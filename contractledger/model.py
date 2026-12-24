from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .effects import PurityFacts
from .signatures import CallableSignature


@dataclass(frozen=True)
class _SourceSpan:
    start_line: int
    start_column: int
    end_line: int
    end_column: int

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass(frozen=True)
class Clause:
    """inv: (
        (self.kind in ("pre", "inv", "raises") or self.kind == "post" or
        self.kind.startswith("post[") or self.kind.startswith("post ")) and ":" in self.raw and
        self.raw.split(":", 1)[0].strip() == self.kind and self.expression == self.raw.split(":",
        1)[1].strip()
    )

    Effects:
    pure"""  # noqa: E501

    kind: str
    expression: str
    raw: str
    docstring_span: _SourceSpan | None = None
    source_span: _SourceSpan | None = None

    def to_dict(self) -> dict[str, Any]:
        """post[]: __return__["kind"] == self.kind
        Effects:
            pure"""
        data: dict[str, Any] = {
            "kind": self.kind,
            "expression": self.expression,
            "raw": self.raw,
        }
        if self.docstring_span is not None:
            data["docstring_span"] = self.docstring_span.to_dict()
        if self.source_span is not None:
            data["source_span"] = self.source_span.to_dict()
        return data


@dataclass(frozen=True)
class SymbolContract:
    """inv: (
        self.symbol == f"{self.path}:{self.qualname}" and self.lineno > 0 and self.end_lineno >=
        self.lineno and (self.kind != "class" or all(clause.kind == "inv" for clause in
        self.clauses))
    )

    Effects:
    pure"""  # noqa: E501

    symbol: str
    path: str
    qualname: str
    lineno: int
    end_lineno: int
    kind: str
    is_public: bool
    parameters: tuple[str, ...]
    annotated_parameters: tuple[str, ...]
    return_annotated: bool
    clauses: tuple[Clause, ...] = ()
    effects: tuple[str, ...] = ()
    signature: CallableSignature | None = None
    purity_facts: PurityFacts | None = None
    docstring_present: bool = False
    source_hash: str = ""
    effects_span: _SourceSpan | None = None

    @property
    def has_behavior_contract(self) -> bool:
        """Whether behavioral clauses are declared for this symbol.

        post[]: __return__ == bool(self.clauses)
        Effects:
            pure"""
        return bool(self.clauses)

    @property
    def has_effect_declaration(self) -> bool:
        """Whether effects metadata is declared for this symbol.

        post[]: __return__ == bool(self.effects)
        Effects:
            pure"""
        return bool(self.effects)

    @property
    def has_declaration(self) -> bool:
        """Whether any behavior or effects declaration is present.

        post[]: __return__ == (self.has_behavior_contract or self.has_effect_declaration)
        Effects:
            pure"""
        return self.has_behavior_contract or self.has_effect_declaration

    @property
    def has_contract(self) -> bool:
        """Compatibility alias for :attr:`has_declaration`.

        post[]: __return__ == bool(self.clauses or self.effects)
        Effects:
            pure"""
        return self.has_declaration

    @property
    def contract_payload(self) -> dict[str, Any]:
        """post[]: __return__["symbol"] == self.symbol
        Effects:
            pure"""
        return {
            "symbol": self.symbol,
            "clauses": [
                {"kind": c.kind, "expression": c.expression, "raw": c.raw} for c in self.clauses
            ],
            "effects": list(self.effects),
        }

    def to_dict(self) -> dict[str, Any]:
        """post[]: (
            __return__["has_contract"] == self.has_contract and __return__["has_declaration"] ==
            self.has_declaration and __return__["has_behavior_contract"] ==
            self.has_behavior_contract and __return__["has_effect_declaration"] ==
            self.has_effect_declaration
        )

        Effects:
        pure"""  # noqa: E501
        data = asdict(self)
        data["clauses"] = [clause.to_dict() for clause in self.clauses]
        if self.effects_span is None:
            data.pop("effects_span")
        data["has_contract"] = self.has_contract
        data["has_declaration"] = self.has_declaration
        data["has_behavior_contract"] = self.has_behavior_contract
        data["has_effect_declaration"] = self.has_effect_declaration
        return data


@dataclass(frozen=True)
class ExportContract:
    """inv: (
        self.symbol == f"{self.module}:{self.name}" and bool(self.name) and
        bool(self.resolution_chain) and self.resolution_chain[0] == self.symbol
    )

    Effects:
    pure"""  # noqa: E501

    symbol: str
    module: str
    name: str
    definition: str
    resolution_chain: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """post[]: (
            __return__["symbol"] == self.symbol and __return__["definition"] == self.definition
        )

        Effects:
        pure"""  # noqa: E501
        return asdict(self)


@dataclass(frozen=True)
class Finding:
    """inv: (
        self.level in ("error", "warning") and bool(self.code) and bool(self.message) and
        (self.symbol is None or bool(self.symbol))
    )

    Effects:
    pure"""  # noqa: E501

    level: str
    code: str
    symbol: str | None
    message: str
    source_span: _SourceSpan | None = None

    def to_dict(self) -> dict[str, Any]:
        """post[]: (
            __return__["level"] == self.level and __return__["code"] == self.code and
            __return__["symbol"] == self.symbol and __return__["message"] == self.message
        )

        Effects:
        pure"""  # noqa: E501
        data = asdict(self)
        if self.source_span is None:
            data.pop("source_span")
        else:
            data["source_span"] = self.source_span.to_dict()
        return data


@dataclass(frozen=True)
class ScanResult:
    """inv: self.ok == (not any(f.level == "error" for f in self.findings))

    Effects:
    pure"""

    symbols: tuple[SymbolContract, ...] = ()
    findings: tuple[Finding, ...] = ()
    exports: tuple[ExportContract, ...] = ()

    @property
    def ok(self) -> bool:
        """post[]: __return__ == (not any(f.level == "error" for f in self.findings))
        Effects:
            pure"""
        return not any(f.level == "error" for f in self.findings)


@dataclass
class BaselineDiff:
    """inv: (
        self.clean == (not any((self.added, self.changed, self.removed, self.api_added,
        self.api_removed, self.api_retargeted, self.signature_changed, self.behavior_changed,
        self.effects_changed, self.mode_changed, self.signature_protection_changed)))
    )

    Effects:
    pure"""  # noqa: E501

    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    api_added: list[str] = field(default_factory=list)
    api_removed: list[str] = field(default_factory=list)
    api_retargeted: list[str] = field(default_factory=list)
    signature_changed: list[str] = field(default_factory=list)
    behavior_changed: list[str] = field(default_factory=list)
    effects_changed: list[str] = field(default_factory=list)
    mode_changed: bool = False
    signature_protection_changed: bool = False

    @property
    def clean(self) -> bool:
        """Whether no contract or policy drift was detected.

        post[]: (
            __return__ == (not any((self.added, self.changed, self.removed, self.api_added,
            self.api_removed, self.api_retargeted, self.signature_changed, self.behavior_changed,
            self.effects_changed, self.mode_changed, self.signature_protection_changed)))
        )
        Effects:
            pure"""  # noqa: E501
        return not any(
            (
                self.added,
                self.changed,
                self.removed,
                self.api_added,
                self.api_removed,
                self.api_retargeted,
                self.signature_changed,
                self.behavior_changed,
                self.effects_changed,
                self.mode_changed,
                self.signature_protection_changed,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        """post[]: (
            __return__["clean"] == self.clean and __return__["added"] == sorted(self.added) and
            __return__["changed"] == sorted(self.changed) and __return__["removed"] ==
            sorted(self.removed) and __return__["api_added"] == sorted(self.api_added) and
            __return__["api_removed"] == sorted(self.api_removed) and __return__["api_retargeted"]
            == sorted(self.api_retargeted) and __return__["signature_changed"] ==
            sorted(self.signature_changed) and __return__["behavior_changed"] ==
            sorted(self.behavior_changed) and __return__["effects_changed"] ==
            sorted(self.effects_changed)
        )

        Effects:
        pure"""  # noqa: E501
        return {
            "clean": self.clean,
            "added": sorted(self.added),
            "changed": sorted(self.changed),
            "removed": sorted(self.removed),
            "api_added": sorted(self.api_added),
            "api_removed": sorted(self.api_removed),
            "api_retargeted": sorted(self.api_retargeted),
            "signature_changed": sorted(self.signature_changed),
            "behavior_changed": sorted(self.behavior_changed),
            "effects_changed": sorted(self.effects_changed),
            "mode_changed": self.mode_changed,
            "signature_protection_changed": self.signature_protection_changed,
        }
