from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

from .analysis import AnalysisGraph, detect_changes
from .evidence import evidence_invalidation_reasons, load_evidence


@dataclass(frozen=True)
class ImpactPlan:
    base_commit: str | None
    changed_paths: tuple[str, ...]
    changed_symbols: tuple[str, ...]
    removed_symbols: tuple[str, ...]
    impacted_symbols: tuple[str, ...]
    selected_tests: tuple[str, ...]
    test_reasons: tuple[tuple[str, tuple[str, ...]], ...]
    unresolved_edges: tuple[tuple[str, str, str, int], ...]
    evidence_quality: str
    full_run_required: bool
    fallback_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {"schema_version": 1, **asdict(self)}


def _test_path(path: str) -> bool:
    value = Path(path)
    return value.name == "conftest.py" or value.name.startswith("test_") or "tests" in value.parts


def plan_impact(
    root: Path | str,
    base: str,
    *,
    graph: AnalysisGraph | None = None,
    evidence: dict[str, Any] | None = None,
) -> ImpactPlan:
    root_path = Path(root).resolve()
    current_graph = graph
    if current_graph is None:
        from .analysis import analyze_project

        current_graph = analyze_project(root_path)
    changes = detect_changes(root_path, base, current_graph=current_graph)
    snapshot = load_evidence(root_path) if evidence is None else evidence
    reasons = list(changes.fallback_reasons)
    full_run = changes.full_run_required
    if not changes.changed_paths:
        full_run = True
        reasons.append(
            "no working-tree changes; a testmon empty selection is not treated as a verified run"
        )
    evidence_quality = "complete"
    selected: dict[str, set[str]] = {}
    mapped_impacts: set[str] = set()

    if snapshot is None:
        evidence_quality = "missing"
        full_run = True
        reasons.append("per-test evidence is missing or corrupt")
    else:
        invalidation = evidence_invalidation_reasons(snapshot, current_graph, root_path)
        if invalidation:
            evidence_quality = "stale"
            full_run = True
            reasons.extend(f"evidence invalidated: {item}" for item in invalidation)
        elif snapshot.get("learning_complete") is not True:
            evidence_quality = "incomplete"
            full_run = True
            reasons.append("a successful full test learning run is not recorded")
        else:
            tests_value = snapshot.get("tests", {})
            if not isinstance(tests_value, dict):
                evidence_quality = "corrupt"
                full_run = True
                reasons.append("per-test evidence has an invalid test map")
                tests: dict[str, Any] = {}
            else:
                tests = cast(dict[str, Any], tests_value)
            for nodeid, test_value in sorted(tests.items()):
                if not isinstance(test_value, dict):
                    continue
                test = cast(dict[str, Any], test_value)
                raw_symbols_value = test.get("symbols", [])
                if not isinstance(raw_symbols_value, list):
                    evidence_quality = "corrupt"
                    full_run = True
                    reasons.append(f"invalid symbol mapping for test {nodeid}")
                    continue
                raw_symbols_items = cast(list[object], raw_symbols_value)
                if not all(isinstance(item, str) for item in raw_symbols_items):
                    evidence_quality = "corrupt"
                    full_run = True
                    reasons.append(f"invalid symbol mapping for test {nodeid}")
                    continue
                symbols = set(cast(list[str], raw_symbols_value))
                overlap = symbols & set(changes.impacted_symbols)
                if overlap:
                    mapped_impacts.update(overlap)
                    selected.setdefault(nodeid, set()).add("affected-symbol")
                if test.get("outcome") == "failed":
                    selected.setdefault(nodeid, set()).add("previously-failed")

            unresolved = tuple(
                sorted(
                    (
                        edge.caller,
                        edge.target,
                        edge.span.path,
                        edge.span.start_line,
                    )
                    for edge in current_graph.edges
                    if edge.caller in set(changes.impacted_symbols)
                    and (edge.kind == "unresolved" or edge.confidence != "certain")
                )
            )
            if unresolved:
                full_run = True
                reasons.append("unresolved impacted dependencies can hide test reachability")

            changed_tests = tuple(path for path in changes.changed_paths if _test_path(path))
            if changed_tests:
                full_run = True
                reasons.append("test or fixture source changed; recollect the full test suite")

            source_changes = set(changes.changed_symbols) | set(changes.removed_symbols)
            if source_changes and not mapped_impacts:
                full_run = True
                reasons.append("coverage gap: no recorded test maps to the changed symbols")

    unresolved_edges = tuple(
        sorted(
            (
                edge.caller,
                edge.target,
                edge.span.path,
                edge.span.start_line,
            )
            for edge in current_graph.edges
            if edge.caller in set(changes.impacted_symbols)
            and (edge.kind == "unresolved" or edge.confidence != "certain")
        )
    )
    return ImpactPlan(
        changes.base_commit,
        changes.changed_paths,
        changes.changed_symbols,
        changes.removed_symbols,
        changes.impacted_symbols,
        tuple(sorted(selected)),
        tuple((nodeid, tuple(sorted(items))) for nodeid, items in sorted(selected.items())),
        unresolved_edges,
        evidence_quality,
        full_run,
        tuple(sorted(set(reasons))),
    )
