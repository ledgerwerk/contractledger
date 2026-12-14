from __future__ import annotations

import ast
from dataclasses import dataclass

STANDARD_EFFECTS = frozenset(
    {
        "pure",
        "filesystem-read",
        "filesystem-write",
        "network-read",
        "network-write",
        "system-time",
        "system-random",
        "process-io",
        "process-identity",
        "process-execution",
        "process-state",
        "process-exit",
        "environment-read",
        "environment-write",
        "python-state",
        "console-read",
        "console-write",
        "callback-execution",
        "in-memory-mutation",
        "dynamic-import",
        "cache",
    }
)

EFFECT_ALIASES = {
    "process_exec": "process-execution",
    "process-exec": "process-execution",
    "random": "system-random",
    "callback": "callback-execution",
}

KNOWN_EFFECTFUL_CALLS = frozenset(
    {
        "print",
        "input",
        "open",
        "eval",
        "exec",
        "__import__",
        "time.sleep",
        "time.time",
        "random.random",
        "os.getenv",
        "subprocess.run",
        "sys.exit",
    }
)


@dataclass(frozen=True)
class PurityFacts:
    """Directly observed mutation and known effectful call facts.

    Effects:
    pure"""

    mutates_self: bool
    writes_global: bool
    known_effectful_calls: tuple[str, ...]


def effect_name_finding(
    effect: str,
    allowed: tuple[str, ...],
) -> tuple[str, str] | None:
    """Return a finding code and message for an unknown or aliased effect.

    Effects:
    pure"""
    canonical = EFFECT_ALIASES.get(effect)
    if canonical is not None:
        return "noncanonical-effect", f"Use canonical effect {canonical!r} instead of {effect!r}"
    if effect not in STANDARD_EFFECTS and effect not in allowed:
        return (
            "unknown-effect",
            f"Effect {effect!r} is not in the standard vocabulary or effects.allow",
        )
    return None


def _dotted_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent is not None else None
    return None


def _is_self_target(node: ast.expr, receiver_name: str) -> bool:
    if isinstance(node, ast.Name):
        return node.id == receiver_name
    if isinstance(node, ast.Attribute):
        return _is_self_target(node.value, receiver_name)
    if isinstance(node, ast.Subscript):
        return _is_self_target(node.value, receiver_name)
    return False


class _PurityVisitor(ast.NodeVisitor):
    def __init__(self, receiver_name: str | None) -> None:
        self.receiver_name = receiver_name
        self.global_names: set[str] = set()
        self.stored_names: set[str] = set()
        self.mutates_self = False
        self.known_effectful_calls: set[str] = set()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        return

    def visit_Lambda(self, node: ast.Lambda) -> None:
        return

    def visit_Global(self, node: ast.Global) -> None:
        self.global_names.update(node.names)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.stored_names.add(node.id)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if (
            self.receiver_name is not None
            and isinstance(node.ctx, (ast.Store, ast.Del))
            and _is_self_target(node, self.receiver_name)
        ):
            self.mutates_self = True
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if (
            self.receiver_name is not None
            and isinstance(node.ctx, (ast.Store, ast.Del))
            and _is_self_target(node, self.receiver_name)
        ):
            self.mutates_self = True
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        call_name = _dotted_name(node.func)
        if call_name in KNOWN_EFFECTFUL_CALLS:
            self.known_effectful_calls.add(call_name)
        self.generic_visit(node)


def analyze_purity(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    receiver_name: str | None,
) -> PurityFacts:
    """Collect only direct, syntactically certain purity contradictions.

    Effects:
    pure"""
    visitor = _PurityVisitor(receiver_name)
    for statement in node.body:
        visitor.visit(statement)
    return PurityFacts(
        mutates_self=visitor.mutates_self,
        writes_global=bool(visitor.global_names & visitor.stored_names),
        known_effectful_calls=tuple(sorted(visitor.known_effectful_calls)),
    )
