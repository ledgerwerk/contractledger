from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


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
    docstring_present: bool = False
    source_hash: str = ""

    @property
    def has_contract(self) -> bool:
        """post[]: __return__ == bool(self.clauses or self.effects)
        Effects:
            pure"""
        return bool(self.clauses or self.effects)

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
        return data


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

    @property
    def clean(self) -> bool:
        """post[]: __return__ == (not self.added and not self.changed and not self.removed)
        Effects:
            pure"""  # noqa: E501
        return not (self.added or self.changed or self.removed)

    def to_dict(self) -> dict[str, Any]:
        """Effects:
        pure"""
        return {
            "clean": self.clean,
            "added": sorted(self.added),
            "changed": sorted(self.changed),
            "removed": sorted(self.removed),
        }
