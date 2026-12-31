from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass

from .model import Finding

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


@dataclass(frozen=True)
class DashboardData:
    """inv: (
        self.contracted <= self.symbols and self.public_contracted <= self.public_symbols and
        self.public_symbols <= self.symbols and self.public_classes <= self.public_symbols and
        self.public_behavior <= self.public_symbols and self.public_effects <= self.public_symbols
        and self.behavior <= self.symbols and self.effects <= self.symbols and
        self.classes_with_invariants <= self.classes and self.public_classes_with_invariants <=
        self.public_classes and self.public_effects_only <= self.public_symbols and
        self.public_api_functions_without_behavior <= self.public_symbols and
        self.public_postconditions_without_return <= self.public_symbols and self.baseline_present
        == (self.baseline_clean is not None)
    )

    Effects:
    pure"""  # noqa: E501

    version: str
    target: str
    symbols: int
    contracted: int
    public_symbols: int
    public_contracted: int
    validation_errors: int
    validation_warnings: int
    findings: tuple[Finding, ...]
    baseline_present: bool
    baseline_clean: bool | None
    public_behavior: int = 0
    public_effects: int = 0
    behavior: int = 0
    effects: int = 0
    baseline_added: tuple[str, ...] = ()
    baseline_changed: tuple[str, ...] = ()
    baseline_removed: tuple[str, ...] = ()
    classes: int = 0
    classes_with_invariants: int = 0
    public_classes: int = 0
    public_classes_with_invariants: int = 0
    public_effects_only: int = 0
    public_api_functions_without_behavior: int = 0
    public_postconditions_without_return: int = 0
    inferred_effects: int = 0
    effect_unknowns: int = 0
    effect_findings: int = 0
    observed_effects: int | None = None
    incremental_evidence: str = "missing"


class _Palette:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def apply(self, value: str, code: str) -> str:
        if not self.enabled:
            return value
        return f"\x1b[{code}m{value}\x1b[0m"

    def green(self, value: str) -> str:
        return self.apply(value, "32;1")

    def yellow(self, value: str) -> str:
        return self.apply(value, "33;1")

    def red(self, value: str) -> str:
        return self.apply(value, "31;1")

    def dim(self, value: str) -> str:
        return self.apply(value, "2")


def _fit(value: str, width: int) -> str:
    visible = _ANSI_RE.sub("", value)
    if len(visible) <= width:
        return value + " " * (width - len(visible))
    if width <= 1:
        return visible[:width]
    return visible[: width - 1] + "…"


def _box_line(value: str, inner: int) -> str:
    return f"│ {_fit(value, inner - 2)} │"


def _section(title: str, width: int) -> str:
    inner = width - 2
    prefix = f"─ {title} "
    return "├" + prefix + "─" * max(inner - len(prefix), 0) + "┤"


def _bar(value: float, width: int = 24) -> str:
    bounded = max(0.0, min(1.0, value))
    filled = round(bounded * width)
    return "█" * filled + "░" * (width - filled)


def _coverage_line(label: str, numerator: int, denominator: int) -> str:
    ratio = numerator / denominator if denominator else 1.0
    return f"{label:<17} [{_bar(ratio)}] {ratio:6.1%}  {numerator:>3}/{denominator:<3}"


def _state(data: DashboardData, palette: _Palette) -> tuple[str, str]:
    if data.validation_errors:
        return palette.red("FAILED"), "validation errors"
    if data.baseline_present and data.baseline_clean is False:
        return palette.yellow("DRIFT"), "approved baseline changed"
    if not data.baseline_present:
        return palette.yellow("REVIEW"), "no approved baseline"
    if data.validation_warnings:
        return palette.yellow("REVIEW"), "validation warnings"
    return palette.green("READY"), "contracts and baseline are clean"


def _baseline_label(data: DashboardData, palette: _Palette) -> str:
    if not data.baseline_present:
        return palette.yellow("ABSENT")
    if data.baseline_clean:
        return palette.green("CLEAN")
    return palette.yellow("DRIFT")


def _finding_lines(data: DashboardData, palette: _Palette, width: int) -> list[str]:
    if not data.findings:
        return [palette.green("No validation findings.")]
    lines: list[str] = []
    content_width = max(width - 8, 24)
    for finding in data.findings[:8]:
        level = finding.level.upper()
        if finding.level == "error":
            level = palette.red(level)
        elif finding.level == "warning":
            level = palette.yellow(level)
        symbol = f" [{finding.symbol}]" if finding.symbol else ""
        prefix = f"{level} {finding.code}{symbol}: "
        plain_prefix = _ANSI_RE.sub("", prefix)
        wrapped = textwrap.wrap(
            finding.message,
            width=max(content_width - len(plain_prefix), 16),
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
        lines.append(prefix + wrapped[0])
        indent = " " * len(plain_prefix)
        lines.extend(indent + part for part in wrapped[1:])
    if len(data.findings) > 8:
        lines.append(palette.dim(f"… {len(data.findings) - 8} more finding(s)"))
    return lines


def _drift_lines(data: DashboardData, palette: _Palette) -> list[str]:
    lines: list[str] = []
    for label, values, decorate in (
        ("ADDED", data.baseline_added, palette.green),
        ("CHANGED", data.baseline_changed, palette.yellow),
        ("REMOVED", data.baseline_removed, palette.red),
    ):
        label_text = f"{label:<7}"
        for value in values[:4]:
            lines.append(f"{decorate(label_text)} {value}")
        if len(values) > 4:
            lines.append(palette.dim(f"{label:<7} … {len(values) - 4} more"))
    return lines


def render_dashboard(data: DashboardData, *, width: int = 96, color: bool = False) -> str:
    """post[]: __return__.startswith("╭") and "Public surface" in __return__
    Effects:
        pure"""
    width = max(72, min(width, 120))
    inner = width - 2
    palette = _Palette(color)
    state, reason = _state(data, palette)
    title = f" ContractLedger {data.version} "
    left = max((inner - len(title)) // 2, 0)
    top = "╭" + "─" * left + title + "─" * (inner - left - len(title)) + "╮"
    lines = [top]
    lines.append(
        _box_line(f"Target: {data.target}    State: {state}  {palette.dim(reason)}", inner)
    )
    lines.append(_section("Public surface", width))
    for label, numerator, denominator in (
        ("Declarations", data.public_contracted, data.public_symbols),
        ("Effects", data.public_effects, data.public_symbols),
        ("Behavior clauses", data.public_behavior, data.public_symbols),
        ("Class invariants", data.public_classes_with_invariants, data.public_classes),
    ):
        lines.append(_box_line(_coverage_line(label, numerator, denominator), inner))
    lines.append(_section("All definitions", width))
    for label, numerator, denominator in (
        ("Declarations", data.contracted, data.symbols),
        ("Effects", data.effects, data.symbols),
        ("Behavior clauses", data.behavior, data.symbols),
        ("Class invariants", data.classes_with_invariants, data.classes),
    ):
        lines.append(_box_line(_coverage_line(label, numerator, denominator), inner))
    lines.append(_section("Effect inventory and incremental evidence", width))
    observed = "not run" if data.observed_effects is None else str(data.observed_effects)
    lines.append(
        _box_line(
            f"Inferred effect edges: {data.inferred_effects}    "
            f"Unresolved symbol pairs: {data.effect_unknowns}    Findings: {data.effect_findings}",
            inner,
        )
    )
    lines.append(
        _box_line(
            f"Observed audit events: {observed}    Test evidence: {data.incremental_evidence}",
            inner,
        )
    )
    lines.append(_section("Quality audit (non-blocking)", width))
    lines.append(
        _box_line(
            _coverage_line("Effects only", data.public_effects_only, data.public_symbols), inner
        )
    )
    lines.append(
        _box_line(
            f"API functions without behavior: {data.public_api_functions_without_behavior}",
            inner,
        )
    )
    lines.append(
        _box_line(
            f"Postconditions without __return__: {data.public_postconditions_without_return}",
            inner,
        )
    )
    lines.append(_section("Validation", width))
    validation_state = (
        palette.green("clean")
        if not data.validation_errors and not data.validation_warnings
        else palette.yellow("review findings")
    )
    validation = (
        f"Errors {data.validation_errors}    Warnings {data.validation_warnings}    "
        f"{validation_state}"
    )
    lines.append(_box_line(validation, inner))
    lines.append(_section("Approved repository baseline", width))
    lines.append(
        _box_line(
            f"{_baseline_label(data, palette)}    "
            f"added {len(data.baseline_added)}    "
            f"changed {len(data.baseline_changed)}    "
            f"removed {len(data.baseline_removed)}",
            inner,
        )
    )
    for line in _drift_lines(data, palette):
        lines.append(_box_line(line, inner))
    lines.append(_section("Findings", width))
    for line in _finding_lines(data, palette, width):
        lines.append(_box_line(line, inner))
    lines.append("╰" + "─" * inner + "╯")
    footer = (
        "Machine interface: contractledger status --json  •  "
        "Approval check: contractledger baseline diff --json"
    )
    lines.extend(
        palette.dim(part)
        for part in textwrap.wrap(
            footer, width=width, break_long_words=False, break_on_hyphens=False
        )
    )
    return "\n".join(lines)
