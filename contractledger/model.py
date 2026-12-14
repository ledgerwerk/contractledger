from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .effects import PurityFacts
from .signatures import CallableSignature


@dataclass(frozen=True)
class Clause:
    """Effects:
    pure"""

    kind: str
    expression: str
    raw: str

    def to_dict(self) -> dict[str, Any]:
        """post[]: __return__["kind"] == self.kind
        Effects:
            pure"""
        return asdict(self)


@dataclass(frozen=True)
class SymbolContract:
    """Effects:
    pure"""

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

    @property
    def has_behavior_contract(self) -> bool:
        """Whether behavioral clauses are declared for this symbol.

        Effects:
            pure"""
        return bool(self.clauses)

    @property
    def has_effect_declaration(self) -> bool:
        """Whether effects metadata is declared for this symbol.

        Effects:
            pure"""
        return bool(self.effects)

    @property
    def has_declaration(self) -> bool:
        """Whether any behavior or effects declaration is present.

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
            "clauses": [c.to_dict() for c in self.clauses],
            "effects": list(self.effects),
        }

    def to_dict(self) -> dict[str, Any]:
        """Effects:
        pure"""
        data = asdict(self)
        data["has_contract"] = self.has_contract
        data["has_declaration"] = self.has_declaration
        data["has_behavior_contract"] = self.has_behavior_contract
        data["has_effect_declaration"] = self.has_effect_declaration
        return data


@dataclass(frozen=True)
class ExportContract:
    """Effects:
    pure"""

    symbol: str
    module: str
    name: str
    definition: str
    resolution_chain: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Effects:
        pure"""
        return asdict(self)


@dataclass(frozen=True)
class Finding:
    """Effects:
    pure"""

    level: str
    code: str
    symbol: str | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Effects:
        pure"""
        return asdict(self)


@dataclass(frozen=True)
class ScanResult:
    """Effects:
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
    """Effects:
    pure"""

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

        Effects:
            pure"""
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
        """Effects:
        pure"""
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
