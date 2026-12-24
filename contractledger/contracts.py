from __future__ import annotations

import ast
import hashlib
import inspect
import io
import os
import stat
import tokenize
from dataclasses import replace
from pathlib import Path

from .config import Config
from .effects import analyze_purity
from .exports import ModuleExports, parse_module_exports, resolve_public_exports
from .model import Clause, ExportContract, Finding, ScanResult, SymbolContract, _SourceSpan  # pyright: ignore[reportPrivateUsage]
from .scan_cache import ScanCache
from .signatures import signature_from_ast

CLAUSE_PREFIXES = ("pre:", "inv:", "raises:")


def _parse_clause(line: str) -> Clause | None:
    stripped = line.strip()
    for prefix in CLAUSE_PREFIXES:
        if stripped.startswith(prefix):
            return Clause(prefix[:-1], stripped[len(prefix) :].strip(), stripped)
    if stripped.startswith("post") and ":" in stripped:
        head, expression = stripped.split(":", 1)
        if head == "post" or head.startswith(("post[", "post ")):
            return Clause(head, expression.strip(), stripped)
    return None


def _expression_complete(expression: str) -> bool:
    closing = {
        ")": "(",
        "]": "[",
        "}": "{",
    }
    opening = set(closing.values())
    stack: list[str] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(expression).readline):
            if token.type != tokenize.OP:
                continue
            if token.string in opening:
                stack.append(token.string)
            elif token.string in closing:
                if not stack or stack[-1] != closing[token.string]:
                    return True
                stack.pop()
    except (tokenize.TokenError, IndentationError):
        return False
    return not stack


def _clause_boundary(expression: str, line: str) -> bool:
    if line.strip() != "Effects:" and _parse_clause(line) is None:
        return False
    candidate_line = expression.count("\n") + 2
    source = f"{expression}\n{line}"
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.start[0] != candidate_line:
                continue
            if token.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.NEWLINE):
                continue
            return token.type == tokenize.NAME
    except (tokenize.TokenError, IndentationError):
        return False
    return False


def _cleaned_docstring_line_map(docstring: str) -> tuple[tuple[int, int], ...] | None:
    source_lines = docstring.expandtabs().splitlines()
    if not source_lines:
        return ()
    margin = min(
        (len(line) - len(line.lstrip()) for line in source_lines[1:] if line.strip()),
        default=0,
    )
    cleaned_lines = [source_lines[0].strip()]
    line_map = [(0, len(source_lines[0]) - len(source_lines[0].lstrip()))]
    for index, line in enumerate(source_lines[1:], start=1):
        cleaned_lines.append(line[margin:].rstrip())
        line_map.append((index, margin))
    while cleaned_lines and not cleaned_lines[-1]:
        cleaned_lines.pop()
        line_map.pop()
    while cleaned_lines and not cleaned_lines[0]:
        cleaned_lines.pop(0)
        line_map.pop(0)
    if "\n".join(cleaned_lines) != inspect.cleandoc(docstring):
        return None
    return tuple(line_map)


def _source_span_for_clause(
    source: str,
    docstring_node: ast.Expr,
    docstring: str,
    span: _SourceSpan | None,
) -> _SourceSpan | None:
    if span is None or "\t" in docstring:
        return None
    line_map = _cleaned_docstring_line_map(docstring)
    if line_map is None or span.start_line > len(line_map) or span.end_line > len(line_map):
        return None
    segment = ast.get_source_segment(source, docstring_node)
    if segment is None:
        return None
    try:
        string_tokens = [
            token
            for token in tokenize.generate_tokens(io.StringIO(segment).readline)
            if token.type == tokenize.STRING
        ]
    except (tokenize.TokenError, IndentationError):
        return None
    if len(string_tokens) != 1:
        return None
    token = string_tokens[0]
    token_text = token.string
    prefix_end = 0
    while prefix_end < len(token_text) and token_text[prefix_end].isalpha():
        prefix_end += 1
    if token_text[:prefix_end].lower() not in ("", "r", "u"):
        return None
    delimiter = next(
        (quote for quote in ('"""', "'''", '"', "'") if token_text.startswith(quote, prefix_end)),
        None,
    )
    if delimiter is None or not token_text.endswith(delimiter):
        return None
    content_start = prefix_end + len(delimiter)
    content_end = len(token_text) - len(delimiter)
    content = token_text[content_start:content_end]
    try:
        decoded = ast.literal_eval(token_text)
    except (SyntaxError, ValueError):
        return None
    if not isinstance(decoded, str) or decoded != docstring or content != decoded:
        return None

    source_lines = source.splitlines()
    source_line = source_lines[docstring_node.lineno - 1]
    try:
        node_column = len(source_line.encode("utf-8")[: docstring_node.col_offset].decode("utf-8"))
    except UnicodeDecodeError:
        return None
    token_line = docstring_node.lineno + token.start[0] - 1
    token_column = node_column + token.start[1] if token.start[0] == 1 else token.start[1]
    content_line = token_line
    content_column = token_column + content_start

    def map_position(line: int, column: int) -> tuple[int, int]:
        source_docstring_line, source_docstring_column = line_map[line - 1]
        source_column = source_docstring_column + column
        if source_docstring_line == 0:
            source_column += content_column
        return content_line + source_docstring_line, source_column

    start_line, start_column = map_position(span.start_line, span.start_column)
    end_line, end_column = map_position(span.end_line, span.end_column)
    return _SourceSpan(start_line, start_column, end_line, end_column)


def _parse_node_docstring(
    node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
    source: str,
) -> tuple[tuple[Clause, ...], tuple[str, ...], str | None, _SourceSpan | None]:
    docstring = ast.get_docstring(node, clean=False)
    clauses, effects, effects_docstring_span = _parse_docstring_details(docstring)
    if (
        docstring is None
        or not node.body
        or not isinstance(node.body[0], ast.Expr)
        or not isinstance(node.body[0].value, ast.Constant)
        or not isinstance(node.body[0].value.value, str)
    ):
        return clauses, effects, docstring, None
    docstring_node = node.body[0]
    clauses = tuple(
        replace(
            clause,
            source_span=_source_span_for_clause(
                source,
                docstring_node,
                docstring,
                clause.docstring_span,
            ),
        )
        for clause in clauses
    )
    effects_span = (
        _source_span_for_clause(source, docstring_node, docstring, effects_docstring_span)
        if effects_docstring_span is not None
        else None
    )
    return clauses, effects, docstring, effects_span


def parse_docstring(
    docstring: str | None,
) -> tuple[tuple[Clause, ...], tuple[str, ...]]:
    """post[]: (
        len(__return__) == 2 and len(__return__[1]) == len(set(__return__[1])) and all(clause.kind
        in ("pre", "inv", "raises") or clause.kind == "post" or clause.kind.startswith("post[") or
        clause.kind.startswith("post ") for clause in __return__[0])
    )

    Effects:
    pure"""  # noqa: E501
    clauses, effects, _ = _parse_docstring_details(docstring)
    return clauses, effects


def _parse_docstring_details(
    docstring: str | None,
) -> tuple[tuple[Clause, ...], tuple[str, ...], _SourceSpan | None]:
    if not docstring:
        return (), (), None
    lines = inspect.cleandoc(docstring).splitlines()
    clauses: list[Clause] = []
    effects: list[str] = []
    effects_span: _SourceSpan | None = None
    in_effects = False
    index = 0
    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()
        if stripped == "Effects:":
            in_effects = True
            index += 1
            continue
        clause = _parse_clause(raw)
        if clause is not None:
            end = index + 1
            if clause.kind != "raises" and clause.expression.startswith("("):
                expression_lines = [clause.expression]
                end = index + 1
                while not _expression_complete("\n".join(expression_lines)) and end < len(lines):
                    continuation = lines[end]
                    if _clause_boundary("\n".join(expression_lines), continuation):
                        break
                    expression_lines.append(continuation)
                    end += 1
                expression = "\n".join(expression_lines).strip()
                raw_clause = raw.strip()
                if end > index + 1:
                    raw_clause += "\n" + "\n".join(lines[index + 1 : end])
                clause = Clause(clause.kind, expression, raw_clause)
            span = _SourceSpan(
                index + 1,
                len(raw) - len(raw.lstrip()),
                end,
                len(lines[end - 1].rstrip()),
            )
            clauses.append(replace(clause, docstring_span=span))
            index = end
            in_effects = False
            continue
        if in_effects:
            if not stripped:
                in_effects = False
                index += 1
                continue
            if stripped.endswith(":") and not stripped.startswith(("-", "*")):
                in_effects = False
                index += 1
                continue
            effect = stripped.lstrip("-* ").strip()
            if effect:
                effects.append(effect)
                line_span = _SourceSpan(
                    index + 1,
                    len(raw) - len(raw.lstrip()),
                    index + 1,
                    len(raw.rstrip()),
                )
                effects_span = (
                    line_span
                    if effects_span is None
                    else _SourceSpan(
                        effects_span.start_line,
                        effects_span.start_column,
                        line_span.end_line,
                        line_span.end_column,
                    )
                )
        index += 1
    return tuple(clauses), tuple(dict.fromkeys(effects)), effects_span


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
    def __init__(self, relpath: str, source: str) -> None:
        self.relpath = relpath
        self.source = source
        self.stack: list[tuple[str, str]] = []
        self.symbols: list[SymbolContract] = []

    def _qualname(self, name: str) -> str:
        return ".".join([*(scope_name for scope_name, _ in self.stack), name])

    def _is_public(self, name: str) -> bool:
        return (
            not name.startswith("_")
            and not any(kind == "function" for _, kind in self.stack)
            and not any(
                scope_name.startswith("_") for scope_name, kind in self.stack if kind == "class"
            )
        )

    def _record_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualname = self._qualname(node.name)
        clauses, effects, docstring, effects_span = _parse_node_docstring(node, self.source)
        self.symbols.append(
            SymbolContract(
                symbol=f"{self.relpath}:{qualname}",
                path=self.relpath,
                qualname=qualname,
                lineno=node.lineno,
                end_lineno=getattr(node, "end_lineno", node.lineno),
                kind="async_function" if isinstance(node, ast.AsyncFunctionDef) else "function",
                is_public=self._is_public(node.name),
                parameters=_arg_names(node),
                annotated_parameters=_annotated_arg_names(node),
                return_annotated=node.returns is not None,
                clauses=clauses,
                effects=effects,
                signature=signature_from_ast(
                    node,
                    is_method=bool(self.stack and self.stack[-1][1] == "class"),
                ),
                purity_facts=analyze_purity(
                    node,
                    receiver_name=(
                        "self" if node.name != "__init__" and "self" in _arg_names(node) else None
                    ),
                ),
                docstring_present=docstring is not None,
                source_hash=_hash_node(node),
                effects_span=effects_span,
            )
        )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualname = self._qualname(node.name)
        clauses, effects, docstring, effects_span = _parse_node_docstring(node, self.source)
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
                effects_span=effects_span,
                source_hash=_hash_node(node),
            )
        )
        class_index = len(self.symbols) - 1
        self.stack.append((node.name, "class"))
        self.generic_visit(node)
        self.stack.pop()
        members = {symbol.qualname: symbol for symbol in self.symbols[class_index + 1 :]}
        constructor = members.get(f"{qualname}.__init__") or members.get(f"{qualname}.__new__")
        if constructor is not None and constructor.signature is not None:
            self.symbols[class_index] = replace(
                self.symbols[class_index], signature=constructor.signature
            )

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
    return any(rel_posix == p or rel_posix.startswith(p.rstrip("/") + "/") for p in config.include)


def _scan_file(
    path: Path,
    relpath: str,
    config: Config,
    cache: ScanCache,
) -> tuple[tuple[SymbolContract, ...], ModuleExports | None, Finding | None]:
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        cache.invalidate_path(relpath)
        return (
            (),
            None,
            Finding(
                "error",
                "source-unreadable",
                None,
                f"{relpath}: invalid UTF-8 source: {exc}",
            ),
        )
    except OSError as exc:
        cache.invalidate_path(relpath)
        return (
            (),
            None,
            Finding(
                "error",
                "source-unreadable",
                None,
                f"{relpath}: {exc.strerror or str(exc)}",
            ),
        )

    content_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    cached_file = cache.get(relpath, content_hash)
    if cached_file is not None and (
        config.public_mode != "exports" or cached_file.surface is not None
    ):
        return cached_file.symbols, cached_file.surface, None

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        cache.invalidate_path(relpath)
        return (
            (),
            None,
            Finding(
                "error",
                "source-syntax-error",
                None,
                f"{relpath}:{exc.lineno or 1}: {exc.msg}",
            ),
        )

    visitor = _Visitor(relpath, source)
    visitor.visit(tree)
    symbols = tuple(visitor.symbols)
    surface = parse_module_exports(relpath, source) if config.public_mode == "exports" else None
    cache.set(relpath, content_hash, symbols, surface)
    return symbols, surface, None


def discover(root: Path, target: Path, config: Config) -> ScanResult:
    """Discover classes and functions from Python source without importing it.

    Fail with findings when a target or source file cannot be inspected or parsed.

    post[]: (
        __return__.symbols == tuple(sorted(__return__.symbols, key=lambda symbol: (symbol.path,
        symbol.lineno, symbol.qualname)))
    )
    Effects:
        filesystem-read
        filesystem-write
        cache"""  # noqa: E501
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
                directories[:] = [name for name in directories if name not in config.exclude]
                paths.extend(
                    Path(directory) / filename for filename in filenames if filename.endswith(".py")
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
    surfaces: list[ModuleExports] = []
    cache = ScanCache(root, config)
    active_paths: set[str] = set()
    cache_scope = target.relative_to(root).as_posix()
    target_is_file = stat.S_ISREG(target_mode)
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
        relpath = rel.as_posix()
        active_paths.add(relpath)
        file_symbols, surface, file_finding = _scan_file(path, relpath, config, cache)
        if file_finding is not None:
            findings.append(file_finding)
            continue
        symbols.extend(file_symbols)
        if surface is not None:
            surfaces.append(surface)

    export_contracts: tuple[ExportContract, ...] = ()
    if config.public_mode == "exports" and target == root:
        export_contracts, export_findings = resolve_public_exports(
            tuple(surfaces), tuple(symbols), config.public_modules
        )
        findings.extend(export_findings)

    cache.prune(active_paths, cache_scope, target_is_file)
    cache.save()
    return ScanResult(
        symbols=tuple(
            sorted(
                symbols,
                key=lambda symbol: (symbol.path, symbol.lineno, symbol.qualname),
            )
        ),
        findings=tuple(sorted(findings, key=lambda finding: (finding.message, finding.code))),
        exports=export_contracts,
    )
