from __future__ import annotations

import json
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from typing import Literal

from .analysis import (
    EFFECT_REGISTRY_VERSION,
    AnalysisGraph,
    SymbolRecord,
)
from .effects import effect_name_finding

Policy = Literal["inventory", "audit", "strict"]


@dataclass(frozen=True)
class EffectWitness:
    effect: str
    call_chain: tuple[str, ...]
    path: str
    line: int
    registry_rule: str


@dataclass(frozen=True)
class SymbolEffects:
    symbol: str
    declared: tuple[str, ...]
    inferred: tuple[str, ...]
    unresolved: tuple[str, ...]
    witnesses: tuple[EffectWitness, ...]


@dataclass(frozen=True)
class EffectFinding:
    code: str
    level: str
    symbol: str
    path: str
    line: int
    declared: tuple[str, ...]
    inferred: tuple[str, ...]
    evidence_kind: str
    call_chain: tuple[str, ...]
    registry_rule: str | None
    message: str
    remediation: str


@dataclass(frozen=True)
class EffectReport:
    policy: Policy
    registry_version: int
    registry_fingerprint: str
    symbols: tuple[SymbolEffects, ...]
    findings: tuple[EffectFinding, ...]

    @property
    def ok(self) -> bool:
        return not any(item.level == "error" for item in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "policy": self.policy,
            "registry_version": self.registry_version,
            "registry_fingerprint": self.registry_fingerprint,
            "ok": self.ok,
            "symbols": [
                {
                    **asdict(item),
                    "declared": list(item.declared),
                    "inferred": list(item.inferred),
                    "unresolved": list(item.unresolved),
                    "witnesses": [asdict(witness) for witness in item.witnesses],
                }
                for item in self.symbols
            ],
            "findings": [
                {
                    **asdict(item),
                    "declared": list(item.declared),
                    "inferred": list(item.inferred),
                    "call_chain": list(item.call_chain),
                }
                for item in self.findings
            ],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    def render(self) -> str:
        if not self.findings:
            return f"No effect findings ({self.policy} policy)."
        lines: list[str] = []
        for finding in self.findings:
            lines.append(
                f"{finding.code} {finding.path}:{finding.line} {finding.symbol}: {finding.message}"
            )
            if finding.declared or finding.inferred:
                lines.append(f"  declared: {', '.join(finding.declared) or '<missing>'}")
                lines.append(f"  inferred: {', '.join(finding.inferred) or '<none>'}")
            if finding.call_chain:
                lines.append(f"  witness: {' -> '.join(finding.call_chain)}")
            lines.append(f"  action: {finding.remediation}")
        return "\n".join(lines)


@dataclass(frozen=True)
class _Trace:
    chain: tuple[str, ...]
    path: str
    line: int
    registry_rule: str


def _display(record: SymbolRecord) -> str:
    return f"{record.id.module}:{record.id.qualified_name}"


def _prefer(candidate: _Trace, current: _Trace | None) -> bool:
    return current is None or (len(candidate.chain), candidate.chain) < (
        len(current.chain),
        current.chain,
    )


def _seed_traces(
    graph: AnalysisGraph,
    symbols: dict[str, SymbolRecord],
    display: dict[str, str],
    unresolved: dict[str, set[str]],
) -> tuple[dict[str, dict[str, _Trace]], dict[str, dict[str, _Trace]]]:
    effects: dict[str, dict[str, _Trace]] = {key: {} for key in symbols}
    unknown: dict[str, dict[str, _Trace]] = {key: {} for key in symbols}
    for edge in graph.edges:
        if edge.caller not in symbols:
            continue
        trace = _Trace(
            (display[edge.caller], edge.target),
            edge.span.path,
            edge.span.start_line,
            edge.provenance,
        )
        if edge.kind == "effect" and edge.effect:
            effects[edge.caller][edge.effect] = trace
            if edge.confidence != "certain":
                unknown[edge.caller][edge.target] = trace
        elif edge.kind == "unresolved":
            unknown[edge.caller][edge.target] = trace
    for key, record in symbols.items():
        for name in unresolved[key]:
            if name not in unknown[key]:
                unknown[key][name] = _Trace(
                    (display[key], name), record.span.path, record.span.start_line, "ast-analysis"
                )
    return effects, unknown


def _merge_trace(
    traces: dict[str, dict[str, _Trace]], owner: str, name: str, candidate: _Trace
) -> bool:
    current = traces[owner].get(name)
    if _prefer(candidate, current):
        traces[owner][name] = candidate
        return True
    return False


def _merge_callee(
    caller: str,
    callee: str,
    display: dict[str, str],
    effects: dict[str, set[str]],
    unresolved: dict[str, set[str]],
    effect_traces: dict[str, dict[str, _Trace]],
    unresolved_traces: dict[str, dict[str, _Trace]],
) -> bool:
    changed = False
    for effect in sorted(effects[callee]):
        if effect not in effects[caller]:
            effects[caller].add(effect)
            changed = True
        trace = effect_traces[callee].get(effect)
        if trace is not None:
            candidate = _Trace(
                (display[caller], *trace.chain), trace.path, trace.line, trace.registry_rule
            )
            changed = _merge_trace(effect_traces, caller, effect, candidate) or changed
    for name in sorted(unresolved[callee]):
        if name not in unresolved[caller]:
            unresolved[caller].add(name)
            changed = True
        trace = unresolved_traces[callee].get(name)
        if trace is not None:
            candidate = _Trace(
                (display[caller], *trace.chain), trace.path, trace.line, trace.registry_rule
            )
            changed = _merge_trace(unresolved_traces, caller, name, candidate) or changed
    return changed


def _infer(
    graph: AnalysisGraph,
) -> tuple[
    dict[str, set[str]],
    dict[str, set[str]],
    dict[str, dict[str, _Trace]],
    dict[str, dict[str, _Trace]],
]:
    symbols = {item.id.value: item for item in graph.symbols}
    display = {key: _display(value) for key, value in symbols.items()}
    effects = {key: set(item.direct_effects) for key, item in symbols.items()}
    unresolved = {key: set(item.unresolved) for key, item in symbols.items()}
    effect_traces, unresolved_traces = _seed_traces(graph, symbols, display, unresolved)
    callers: dict[str, list[str]] = defaultdict(list)
    for edge in graph.edges:
        if edge.kind == "call" and edge.dependency in symbols:
            callers[edge.dependency].append(edge.caller)
    for dependencies in callers.values():
        dependencies.sort()
    worklist = deque(sorted(symbols))
    queued = set(worklist)
    while worklist:
        callee = worklist.popleft()
        queued.remove(callee)
        for caller in callers.get(callee, ()):
            if (
                _merge_callee(
                    caller,
                    callee,
                    display,
                    effects,
                    unresolved,
                    effect_traces,
                    unresolved_traces,
                )
                and caller not in queued
            ):
                worklist.append(caller)
                queued.add(caller)
    return effects, unresolved, effect_traces, unresolved_traces


def analyze_effects(
    graph: AnalysisGraph,
    *,
    policy: Policy = "inventory",
    required_symbols: frozenset[str] = frozenset(),
    require_declarations: bool = False,
    allowed_effects: tuple[str, ...] = (),
) -> EffectReport:
    if policy not in {"inventory", "audit", "strict"}:
        raise ValueError(f"unsupported effect policy: {policy}")
    inferred, unresolved, traces, unresolved_traces = _infer(graph)
    symbols = {item.id.value: item for item in graph.symbols}
    level = {"inventory": "info", "audit": "warning", "strict": "error"}[policy]
    reports: list[SymbolEffects] = []
    findings: list[EffectFinding] = []

    for symbol_id, symbol in sorted(symbols.items()):
        declared = symbol.declaration
        actual = tuple(sorted(inferred[symbol_id]))
        unknown = tuple(sorted(unresolved[symbol_id]))
        witnesses = tuple(
            EffectWitness(
                effect,
                traces[symbol_id][effect].chain,
                traces[symbol_id][effect].path,
                traces[symbol_id][effect].line,
                traces[symbol_id][effect].registry_rule,
            )
            for effect in actual
            if effect in traces[symbol_id]
        )
        reports.append(SymbolEffects(symbol_id, declared, actual, unknown, witnesses))

        for declaration in declared:
            issue = effect_name_finding(declaration, allowed_effects)
            if issue is not None:
                findings.append(
                    EffectFinding(
                        "CL-EFFECT-003",
                        level,
                        symbol_id,
                        symbol.span.path,
                        symbol.span.start_line,
                        declared,
                        actual,
                        "declaration",
                        (),
                        None,
                        issue[1],
                        "Use a canonical effect token or add an explicitly allowed project token.",
                    )
                )
        if "pure" in declared and len(declared) > 1:
            findings.append(
                EffectFinding(
                    "CL-EFFECT-003",
                    level,
                    symbol_id,
                    symbol.span.path,
                    symbol.span.start_line,
                    declared,
                    actual,
                    "declaration",
                    (),
                    None,
                    "pure cannot be combined with other effect tokens",
                    "Keep pure exclusive or declare the permitted effects.",
                )
            )

        if (require_declarations or symbol_id in required_symbols) and not declared:
            findings.append(
                EffectFinding(
                    "CL-EFFECT-005",
                    level,
                    symbol_id,
                    symbol.span.path,
                    symbol.span.start_line,
                    declared,
                    actual,
                    "static",
                    (),
                    None,
                    "required effect declaration is missing",
                    "Add an explicit Effects declaration after reviewing inferred and unresolved "
                    "behavior.",
                )
            )

        if declared:
            allowed = set(declared) - {"pure"}
            for effect in sorted(set(actual) - allowed):
                witness = traces[symbol_id].get(effect)
                findings.append(
                    EffectFinding(
                        "CL-EFFECT-001",
                        level,
                        symbol_id,
                        witness.path if witness else symbol.span.path,
                        witness.line if witness else symbol.span.start_line,
                        declared,
                        actual,
                        "static",
                        witness.chain if witness else (_display(symbol),),
                        witness.registry_rule if witness else None,
                        f"undeclared known effect {effect}",
                        "Remove the operation or request explicit contract approval.",
                    )
                )

        for name in unknown:
            witness = unresolved_traces[symbol_id].get(name)
            findings.append(
                EffectFinding(
                    "CL-EFFECT-002",
                    level,
                    symbol_id,
                    witness.path if witness else symbol.span.path,
                    witness.line if witness else symbol.span.start_line,
                    declared,
                    actual,
                    "unresolved",
                    witness.chain if witness else (_display(symbol), name),
                    None,
                    f"unresolved behavior at {name}",
                    "Resolve the dependency statically, add a reviewed summary, or keep the "
                    "result unknown.",
                )
            )

    findings.extend(_protocol_findings(graph, reports, symbols, level))
    return EffectReport(
        policy,
        EFFECT_REGISTRY_VERSION,
        graph.registry_fingerprint,
        tuple(reports),
        tuple(
            sorted(
                findings,
                key=lambda item: (
                    item.path,
                    item.line,
                    item.symbol,
                    item.code,
                    item.message,
                ),
            )
        ),
    )


def _protocol_findings(
    graph: AnalysisGraph,
    reports: list[SymbolEffects],
    symbols: dict[str, SymbolRecord],
    level: str,
) -> list[EffectFinding]:
    summaries = {item.symbol: item for item in reports}
    protocol_ids = {key for key, item in symbols.items() if item.protocol}
    result: list[EffectFinding] = []
    for inheritance in graph.edges:
        if inheritance.kind != "inheritance" or inheritance.dependency not in protocol_ids:
            continue
        implementation_class = symbols.get(inheritance.caller)
        protocol = symbols.get(inheritance.dependency)
        if implementation_class is None or protocol is None or implementation_class.protocol:
            continue
        port_prefix = f"{protocol.id.qualified_name}."
        implementation_prefix = f"{implementation_class.id.qualified_name}."
        for interface in graph.symbols:
            if (
                interface.id.kind not in {"function", "async_function"}
                or not interface.id.qualified_name.startswith(port_prefix)
                or not interface.declaration
            ):
                continue
            method_name = interface.id.qualified_name[len(port_prefix) :]
            implementation_name = implementation_prefix + method_name
            method = next(
                (
                    candidate
                    for candidate in graph.symbols
                    if candidate.id.module == implementation_class.id.module
                    and candidate.id.qualified_name == implementation_name
                    and candidate.id.kind in {"function", "async_function"}
                ),
                None,
            )
            if method is None:
                continue
            summary = summaries[method.id.value]
            permitted = set(interface.declaration) - {"pure"}
            witness_by_effect = {item.effect: item for item in summary.witnesses}
            for effect in sorted(set(summary.inferred) - permitted):
                witness = witness_by_effect.get(effect)
                result.append(
                    EffectFinding(
                        "CL-EFFECT-001",
                        level,
                        method.id.value,
                        witness.path if witness else method.span.path,
                        witness.line if witness else method.span.start_line,
                        interface.declaration,
                        summary.inferred,
                        "protocol-bound",
                        witness.call_chain if witness else (_display(method),),
                        witness.registry_rule if witness else None,
                        f"implementation exceeds Protocol effect upper bound with {effect}",
                        "Keep the concrete implementation within the declared Protocol "
                        "capability bound.",
                    )
                )
    return result
