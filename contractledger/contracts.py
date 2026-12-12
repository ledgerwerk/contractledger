from __future__ import annotations

import ast
import hashlib
import inspect
import os
import stat
from pathlib import Path

from .config import Config
from .model import Clause, Finding, ScanResult, SymbolContract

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
    """Effects:
    pure"""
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
        self.stack: list[tuple[str, str]] = []
        self.symbols: list[SymbolContract] = []

    def _qualname(self, name: str) -> str:
        return ".".join([*(scope_name for scope_name, _ in self.stack), name])

    def _is_public(self, name: str) -> bool:
        return (
            not name.startswith("_")
            and not any(kind == "function" for _, kind in self.stack)
            and not any(
                scope_name.startswith("_")
                for scope_name, kind in self.stack
                if kind == "class"
            )
        )

    def _record_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualname = self._qualname(node.name)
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
                is_public=self._is_public(node.name),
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
        qualname = self._qualname(node.name)
        docstring = ast.get_docstring(node, clean=False)
        clauses, effects = parse_docstring(docstring)
        self.symbols.append(
            SymbolContract(
                symbol=f"{self.relpath}:{qualname}",
                path=self.relpath,
                qualname=qualname,
                lineno=node.lineno,
                end_lineno=getattr(node, "end_lineno", node.lineno),
                kind="class",
                is_public=self._is_public(node.name),
                parameters=(),
                annotated_parameters=(),
                return_annotated=False,
                clauses=tuple(clause for clause in clauses if clause.kind == "inv"),
                effects=effects,
                docstring_present=docstring is not None,
                source_hash=_hash_node(node),
            )
        )
        self.stack.append((node.name, "class"))
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record_function(node)
        self.stack.append((node.name, "function"))
        self.generic_visit(node)
        self.stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record_function(node)
        self.stack.append((node.name, "function"))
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


def discover(root: Path, target: Path, config: Config) -> ScanResult:
    """Discover classes and functions from Python source without importing it.

    Fail with findings when a target or source file cannot be inspected or parsed.

    Effects:
        filesystem-read"""
    root = root.resolve()
    target = target.resolve()
    findings: list[Finding] = []
    paths: list[Path] = []

    try:
        target.relative_to(root)
    except ValueError:
        return ScanResult(
            findings=(
                Finding(
                    "error",
                    "target-outside-root",
                    None,
                    f"Target is outside project root: {target}",
                ),
            )
        )

    try:
        target_mode = target.stat().st_mode
    except FileNotFoundError:
        return ScanResult(
            findings=(
                Finding(
                    "error",
                    "target-not-found",
                    None,
                    f"Target does not exist: {target}",
                ),
            )
        )
    except OSError as exc:
        return ScanResult(
            findings=(
                Finding(
                    "error",
                    "source-unreadable",
                    None,
                    f"{target}: {exc.strerror or str(exc)}",
                ),
            )
        )

    if stat.S_ISREG(target_mode):
        if target.suffix != ".py":
            return ScanResult(
                findings=(
                    Finding(
                        "error",
                        "unsupported-target",
                        None,
                        f"Target file is not Python source: {target}",
                    ),
                )
            )
        paths = [target]
    elif stat.S_ISDIR(target_mode):
        paths = []

        def onerror(exc: OSError) -> None:
            unreadable_path = Path(exc.filename) if exc.filename else target
            try:
                relative = unreadable_path.relative_to(root).as_posix()
            except ValueError:
                relative = unreadable_path.as_posix()
            findings.append(
                Finding(
                    "error",
                    "source-unreadable",
                    None,
                    f"{relative}: {exc.strerror or str(exc)}",
                )
            )

        try:
            for directory, directories, filenames in os.walk(target, onerror=onerror):
                directories[:] = [
                    name for name in directories if name not in config.exclude
                ]
                paths.extend(
                    Path(directory) / filename
                    for filename in filenames
                    if filename.endswith(".py")
                )
        except OSError as exc:
            onerror(exc)
        paths.sort()
    else:
        return ScanResult(
            findings=(
                Finding(
                    "error",
                    "unsupported-target",
                    None,
                    f"Target is not a Python file or directory: {target}",
                ),
            )
        )

    symbols: list[SymbolContract] = []
    for path in paths:
        try:
            resolved_path = path.resolve()
            resolved_path.relative_to(root)
            rel = path.relative_to(root)
        except ValueError:
            findings.append(
                Finding(
                    "error",
                    "target-outside-root",
                    None,
                    f"Source path is outside project root: {path}",
                )
            )
            continue
        except OSError as exc:
            findings.append(
                Finding(
                    "error",
                    "source-unreadable",
                    None,
                    f"{path}: {exc.strerror or str(exc)}",
                )
            )
            continue
        if _excluded(rel, config) or not _included(rel, config):
            continue
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            findings.append(
                Finding(
                    "error",
                    "source-unreadable",
                    None,
                    f"{rel.as_posix()}: invalid UTF-8 source: {exc}",
                )
            )
            continue
        except OSError as exc:
            findings.append(
                Finding(
                    "error",
                    "source-unreadable",
                    None,
                    f"{rel.as_posix()}: {exc.strerror or str(exc)}",
                )
            )
            continue
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            findings.append(
                Finding(
                    "error",
                    "source-syntax-error",
                    None,
                    f"{rel.as_posix()}:{exc.lineno or 1}: {exc.msg}",
                )
            )
            continue
        visitor = _Visitor(rel.as_posix())
        visitor.visit(tree)
        symbols.extend(visitor.symbols)

    return ScanResult(
        symbols=tuple(
            sorted(
                symbols,
                key=lambda symbol: (symbol.path, symbol.lineno, symbol.qualname),
            )
        ),
        findings=tuple(
            sorted(findings, key=lambda finding: (finding.message, finding.code))
        ),
    )
