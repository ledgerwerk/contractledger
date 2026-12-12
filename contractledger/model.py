from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Clause:
    kind: str
    expression: str
    raw: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SymbolContract:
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
        return bool(self.clauses or self.effects)

    @property
    def contract_payload(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "clauses": [c.to_dict() for c in self.clauses],
            "effects": list(self.effects),
        }

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["has_contract"] = self.has_contract
        return data


@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    symbol: str | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BaselineDiff:
    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (self.added or self.changed or self.removed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "clean": self.clean,
            "added": sorted(self.added),
            "changed": sorted(self.changed),
            "removed": sorted(self.removed),
        }
