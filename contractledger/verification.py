from __future__ import annotations

import ast
import importlib.util
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Protocol

from .model import SymbolContract


class VerificationBackend(Protocol):
    name: str

    def verify_target(
        self,
        target: str,
        root: Path,
        symbol: SymbolContract,
        conditions: list[dict[str, Any]],
        timeout: int,
        wall_timeout: float,
        min_valid_examples: int,
        strategy_modules: tuple[str, ...],
    ) -> dict[str, Any]: ...


def condition_inventory(source: Path, symbol: SymbolContract) -> list[dict[str, Any]]:
    lines = source.read_text(encoding="utf-8").splitlines()
    target_lines = lines[max(symbol.lineno - 1, 0) : symbol.end_lineno]
    seen_lines: dict[str, int] = defaultdict(int)
    kind_counts: dict[str, int] = defaultdict(int)
    conditions: list[dict[str, Any]] = []
    next_relative_line = 0
    for clause in symbol.clauses:
        kind_index = kind_counts[clause.kind]
        kind_counts[clause.kind] += 1
        expected = clause.raw
        first = max(seen_lines[expected], next_relative_line)

        def matches_clause(line: str, expected: str = expected, kind: str = clause.kind) -> bool:
            candidate = line.strip()
            for quote in ('"""', "'''", '"', "'"):
                if quote in candidate:
                    candidate = candidate.split(quote, 1)[-1].split(quote, 1)[0].strip()
                    break
            return candidate == expected or candidate.startswith(f"{kind}:")

        relative_line = next(
            (
                index
                for index in range(first, len(target_lines))
                if matches_clause(target_lines[index])
            ),
            None,
        )
        if relative_line is None:
            relative_line = 0
        seen_lines[expected] = relative_line + 1
        next_relative_line = relative_line + 1
        line = symbol.lineno + relative_line
        condition: dict[str, Any] = {
            "id": f"{clause.kind}:{kind_index}",
            "kind": clause.kind,
            "expression": clause.expression,
            "source": {"path": symbol.path, "line": line},
            "required": clause.kind != "pre",
            "status": "skipped" if clause.kind == "pre" else "inconclusive",
            "attempts": [],
        }
        if clause.kind == "pre":
            condition["reason"] = (
                "preconditions constrain analysis; they are not proved as postconditions"
            )
            condition["attempts"].append(
                {
                    "backend": "contractledger",
                    "status": "skipped",
                    "diagnostic_code": "precondition_assumed",
                }
            )
        conditions.append(condition)
    return conditions


def _has_multiline_class_invariant(root: Path, symbol: SymbolContract) -> bool:
    if symbol.kind not in ("function", "async_function") or "." not in symbol.qualname:
        return False

    from .contracts import parse_docstring

    source_path = root / symbol.path
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))

    def visit(body: list[ast.stmt], scope: tuple[str, ...]) -> bool:
        for node in body:
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            qualified_name = ".".join((*scope, node.name))
            if isinstance(node, ast.ClassDef) and symbol.qualname.startswith(f"{qualified_name}."):
                clauses, _ = parse_docstring(ast.get_docstring(node, clean=False))
                if any(clause.kind == "inv" and "\n" in clause.raw for clause in clauses):
                    return True
            if visit(node.body, (*scope, node.name)):
                return True
        return False

    return visit(tree.body, ())


def target_conditions_by_line(conditions: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    by_line: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for condition in conditions:
        line = condition["source"]["line"]
        if condition["kind"] == "pre":
            condition["status"] = "skipped"
            condition["reason"] = (
                "preconditions constrain CrossHair analysis; they are not proved as postconditions"
            )
            condition["attempts"].append(
                {
                    "backend": "crosshair",
                    "status": "skipped",
                    "diagnostic_code": "precondition_assumed",
                }
            )
        else:
            by_line[line].append(condition)
    return by_line


class CrossHairBackend:
    name = "crosshair"

    def verify_target(
        self,
        target: str,
        root: Path,
        symbol: SymbolContract,
        conditions: list[dict[str, Any]],
        timeout: int,
        wall_timeout: float,
        min_valid_examples: int,
        strategy_modules: tuple[str, ...],
    ) -> dict[str, Any]:
        del min_valid_examples, strategy_modules
        if importlib.util.find_spec("crosshair") is None:
            for condition in conditions:
                if not condition["required"]:
                    continue
                condition["status"] = "unsupported"
                condition["attempts"].append(
                    {
                        "backend": self.name,
                        "status": "unsupported",
                        "diagnostic_code": "backend_not_installed",
                        "message": "CrossHair is not installed; install contractledger[verify].",
                    }
                )
            return {
                "backend": self.name,
                "status": "unsupported",
                "diagnostic_code": "backend_not_installed",
                "message": "CrossHair is not installed; install contractledger[verify].",
                "conditions": conditions,
            }

        if any("\n" in clause.raw for clause in symbol.clauses) or _has_multiline_class_invariant(
            root, symbol
        ):
            message = (
                "CrossHair's PEP 316 parser does not support parenthesized multiline "
                "ContractLedger clauses."
            )
            for condition in conditions:
                if not condition["required"]:
                    continue
                condition["status"] = "unsupported"
                condition["attempts"].append(
                    {
                        "backend": self.name,
                        "status": "unsupported",
                        "diagnostic_code": "multiline_contract_unsupported",
                        "message": message,
                    }
                )
            return {
                "backend": self.name,
                "status": "unsupported",
                "diagnostic_code": "multiline_contract_unsupported",
                "message": message,
                "conditions": conditions,
            }
        from .runners import run_crosshair_target

        return run_crosshair_target(
            target,
            conditions,
            timeout,
            wall_timeout=wall_timeout,
        )


def _attempt_status(condition: dict[str, Any]) -> str:
    statuses = [attempt["status"] for attempt in condition["attempts"]]
    if "counterexample" in statuses:
        return "counterexample"
    if "confirmed" in statuses:
        return "confirmed"
    if "tested" in statuses:
        return "tested"
    for status in ("engine_error", "timeout", "unsupported", "inconclusive", "skipped"):
        if status in statuses:
            return status
    return "inconclusive"


def _valid_examples(condition: dict[str, Any]) -> int:
    return sum(
        attempt.get("valid_examples", 0)
        for attempt in condition["attempts"]
        if attempt["status"] == "tested"
    )


def _policy_result(
    conditions: list[dict[str, Any]], policy: str, min_valid_examples: int
) -> tuple[str, int]:
    required = [condition for condition in conditions if condition["required"]]
    if any(condition["status"] == "counterexample" for condition in required):
        return "counterexample", 1
    if not required:
        return "assurance_not_established", 3
    if policy == "strict-symbolic":
        established = all(
            any(
                attempt["backend"] == "crosshair" and attempt["status"] == "confirmed"
                for attempt in condition["attempts"]
            )
            for condition in required
        )
    else:
        established = all(
            condition["status"] == "confirmed"
            or (
                condition["status"] == "tested" and _valid_examples(condition) >= min_valid_examples
            )
            for condition in required
        )
    if established:
        return "passed", 0
    return "assurance_not_established", 3


def summarize_conditions(
    conditions: list[dict[str, Any]], policy: str, min_valid_examples: int
) -> tuple[str, int, dict[str, int], int]:
    for condition in conditions:
        if condition["required"]:
            condition["status"] = _attempt_status(condition)
            statuses = {attempt["status"] for attempt in condition["attempts"]}
            condition["disagreement"] = "counterexample" in statuses and bool(
                statuses.intersection({"confirmed", "tested"})
            )
    outcome, exit_code = _policy_result(conditions, policy, min_valid_examples)
    counts = Counter(condition["status"] for condition in conditions)
    valid_examples = sum(_valid_examples(condition) for condition in conditions)
    return outcome, exit_code, dict(sorted(counts.items())), valid_examples


def verify_symbols(
    root: Path,
    symbols: list[SymbolContract],
    *,
    target_label: str,
    backend_names: tuple[str, ...],
    selection: str,
    timeout: int,
    total_timeout: float,
    policy: str,
    min_valid_examples: int = 100,
    strategy_modules: tuple[str, ...] = (),
    skipped: list[dict[str, Any]] | None = None,
    backends: dict[str, VerificationBackend] | None = None,
) -> tuple[dict[str, Any], int]:
    started = time.monotonic()
    deadline = started + total_timeout
    if backends is None:
        from .hypothesis_backend import HypothesisBackend

        backend_map = {"crosshair": CrossHairBackend(), "hypothesis": HypothesisBackend()}
    else:
        backend_map = backends
    conditions: list[dict[str, Any]] = []
    targets: list[dict[str, Any]] = []
    for symbol in symbols:
        current_conditions = condition_inventory(root / symbol.path, symbol)
        conditions.extend(current_conditions)
        for condition in current_conditions:
            condition["target"] = symbol.symbol
        target_name = f"{root / symbol.path}:{symbol.lineno}"
        target_record: dict[str, Any] = {
            "symbol": symbol.symbol,
            "source": {"path": symbol.path, "line": symbol.lineno},
            "conditions": [condition["id"] for condition in current_conditions],
            "attempts": [],
        }
        targets.append(target_record)
        for index, backend_name in enumerate(backend_names):
            if selection == "auto" and index > 0:
                pending = [
                    condition
                    for condition in current_conditions
                    if condition["required"]
                    and condition["status"]
                    in ("unsupported", "inconclusive", "timeout", "engine_error")
                ]
            else:
                pending = [condition for condition in current_conditions if condition["required"]]
            if not pending:
                continue
            remaining = max(deadline - time.monotonic(), 0.0)
            if remaining == 0:
                message = "The total verification budget was exhausted."
                attempt: dict[str, Any] = {
                    "backend": backend_name,
                    "status": "timeout",
                    "diagnostic_code": "total_run_timeout",
                    "message": message,
                }
                for condition in pending:
                    condition["attempts"].append(
                        {
                            "backend": backend_name,
                            "status": "timeout",
                            "diagnostic_code": "total_run_timeout",
                        }
                    )
            else:
                backend = backend_map.get(backend_name)
                if backend is None:
                    message = (
                        "Hypothesis is not installed; install contractledger[verification]."
                        if backend_name == "hypothesis"
                        else f"Verification backend {backend_name!r} is unavailable."
                    )
                    attempt = {
                        "backend": backend_name,
                        "status": "unsupported",
                        "diagnostic_code": "backend_not_installed",
                        "message": message,
                    }
                    for condition in pending:
                        condition["status"] = "unsupported"
                        condition["attempts"].append(
                            {
                                "backend": backend_name,
                                "status": "unsupported",
                                "diagnostic_code": "backend_not_installed",
                                "message": message,
                            }
                        )
                else:
                    attempt = backend.verify_target(
                        target_name,
                        root,
                        symbol,
                        pending,
                        timeout,
                        remaining,
                        min_valid_examples,
                        strategy_modules,
                    )
            target_record["attempts"].append(
                {key: value for key, value in attempt.items() if key != "conditions"}
            )
    outcome, exit_code, counts, valid_examples = summarize_conditions(
        conditions, policy, min_valid_examples
    )
    report = {
        "schema_version": 2,
        "ok": exit_code == 0,
        "status": outcome,
        "target": target_label,
        "backend_selection": selection,
        "backends": list(backend_names),
        "policy": policy,
        "budgets": {"per_condition_seconds": timeout, "total_seconds": total_timeout},
        "duration_seconds": round(time.monotonic() - started, 3),
        "summary": {
            "targets": len(targets),
            "conditions": len(conditions),
            "required_conditions": sum(condition["required"] for condition in conditions),
            "by_status": dict(sorted(counts.items())),
            "valid_examples": valid_examples,
        },
        "conditions": conditions,
        "targets": targets,
        "skipped": skipped or [],
        "coverage_gaps": [
            {
                "target": condition["target"],
                "condition": condition["id"],
                "backend": attempt["backend"],
                "status": attempt["status"],
                "diagnostic_code": attempt.get("diagnostic_code"),
            }
            for condition in conditions
            if condition["required"]
            for attempt in condition["attempts"]
            if attempt["status"]
            in ("engine_error", "timeout", "unsupported", "inconclusive", "skipped")
        ],
    }
    return report, exit_code
