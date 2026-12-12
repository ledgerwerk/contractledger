from __future__ import annotations

import ast
import hashlib
import inspect
from pathlib import Path

from .config import Config
from .model import Clause, SymbolContract

CLAUSE_PREFIXES = ("pre:", "inv:", "raises:")


def _parse_clause(line: str) -> Clause | None:
    stripped = line.strip()
    for prefix in CLAUSE_PREFIXES:
        if stripped.startswith(prefix):
            return Clause(prefix[:-1], stripped[len(prefix) :].strip(), stripped)
    if stripped.startswith("post") and ":" in stripped:
        head, expression = stripped.split(":", 1)
        if head == "post" or (head.startswith("post[") and head.endswith("]")):
            return Clause(head, expression.strip(), stripped)
    return None


def parse_docstring(
    docstring: str | None,
) -> tuple[tuple[Clause, ...], tuple[str, ...]]:
    if not docstring:
        return (), ()
    lines = inspect.cleandoc(docstring).splitlines()
    clauses: list[Clause] = []
    effects: list[str] = []
    in_effects = False
    for raw in lines:
        stripped = raw.strip()
        if stripped == "Effects:":
            in_effects = True
            continue
        clause = _parse_clause(raw)
        if clause is not None:
            clauses.append(clause)
            in_effects = False
            continue
        if in_effects:
            if not stripped:
                in_effects = False
                continue
            if stripped.endswith(":") and not stripped.startswith(("-", "*")):
                in_effects = False
                continue
            effect = stripped.lstrip("-* ").strip()
            if effect:
                effects.append(effect)
    return tuple(clauses), tuple(dict.fromkeys(effects))


def _hash_node(node: ast.AST) -> str:
    payload = ast.dump(node, annotate_fields=True, include_attributes=False).encode()
    return hashlib.sha256(payload).hexdigest()


def _arg_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, ...]:
    args = node.args
    names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
    if args.vararg:
        names.append(args.vararg.arg)
    if args.kwarg:
        names.append(args.kwarg.arg)
    return tuple(names)


def _annotated_arg_names(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
) -> tuple[str, ...]:
    args = node.args
    values = args.posonlyargs + args.args + args.kwonlyargs
    names = [a.arg for a in values if a.annotation is not None]
    if args.vararg and args.vararg.annotation is not None:
        names.append(args.vararg.arg)
    if args.kwarg and args.kwarg.annotation is not None:
        names.append(args.kwarg.arg)
    return tuple(names)


class _Visitor(ast.NodeVisitor):
    def __init__(self, relpath: str) -> None:
        self.relpath = relpath
        self.stack: list[str] = []
        self.symbols: list[SymbolContract] = []

    def _record(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualname = ".".join([*self.stack, node.name])
        clauses, effects = parse_docstring(ast.get_docstring(node, clean=False))
        self.symbols.append(
            SymbolContract(
                symbol=f"{self.relpath}:{qualname}",
                path=self.relpath,
                qualname=qualname,
                lineno=node.lineno,
                end_lineno=getattr(node, "end_lineno", node.lineno),
                kind="async_function"
                if isinstance(node, ast.AsyncFunctionDef)
                else "function",
                is_public=not node.name.startswith("_"),
                parameters=_arg_names(node),
                annotated_parameters=_annotated_arg_names(node),
                return_annotated=node.returns is not None,
                clauses=clauses,
                effects=effects,
                docstring_present=ast.get_docstring(node, clean=False) is not None,
                source_hash=_hash_node(node),
            )
        )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record(node)
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record(node)
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()


def _excluded(rel: Path, config: Config) -> bool:
    return any(part in config.exclude for part in rel.parts)


def _included(rel: Path, config: Config) -> bool:
    if not config.include:
        return True
    rel_posix = rel.as_posix()
    return any(
        rel_posix == p or rel_posix.startswith(p.rstrip("/") + "/")
        for p in config.include
    )


def discover(root: Path, target: Path, config: Config) -> list[SymbolContract]:
    root = root.resolve()
    target = target.resolve()
    paths = (
        [target]
        if target.is_file() and target.suffix == ".py"
        else sorted(target.rglob("*.py"))
    )
    result: list[SymbolContract] = []
    for path in paths:
        try:
            rel = path.relative_to(root)
        except ValueError:
            rel = path
        if _excluded(rel, config) or not _included(rel, config):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (UnicodeDecodeError, SyntaxError):
            continue
        visitor = _Visitor(rel.as_posix())
        visitor.visit(tree)
        result.extend(visitor.symbols)
    return sorted(result, key=lambda s: (s.path, s.lineno, s.qualname))
