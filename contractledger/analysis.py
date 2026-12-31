from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

_DefinitionNode = ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef

ANALYZER_SCHEMA = 1


@dataclass(frozen=True, order=True)
class SymbolId:
    module: str
    qualified_name: str
    kind: str
    discriminator: int = 0

    @property
    def value(self) -> str:
        return f"{self.module}:{self.qualified_name}#{self.kind}:{self.discriminator}"


@dataclass(frozen=True, order=True)
class SourceSpan:
    path: str
    start_line: int
    end_line: int
    start_column: int
    end_column: int


@dataclass(frozen=True)
class DependencyEdge:
    caller: str
    dependency: str | None
    kind: str
    target: str
    provenance: str
    confidence: str
    span: SourceSpan
    effect: str | None = None


@dataclass(frozen=True)
class SymbolRecord:
    id: SymbolId
    span: SourceSpan
    implementation_hash: str
    signature_hash: str
    contract_hash: str
    declaration: tuple[str, ...]
    direct_effects: tuple[str, ...]
    unresolved: tuple[str, ...]
    protocol: bool = False


@dataclass(frozen=True)
class AnalysisDiagnostic:
    code: str
    path: str
    message: str


@dataclass(frozen=True)
class AnalysisGraph:
    root: str
    symbols: tuple[SymbolRecord, ...]
    edges: tuple[DependencyEdge, ...]
    diagnostics: tuple[AnalysisDiagnostic, ...]
    registry_fingerprint: str

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": ANALYZER_SCHEMA,
            "root": self.root,
            "registry_fingerprint": self.registry_fingerprint,
            "symbols": [
                {
                    "id": asdict(item.id),
                    "span": asdict(item.span),
                    "implementation_hash": item.implementation_hash,
                    "signature_hash": item.signature_hash,
                    "contract_hash": item.contract_hash,
                    "declaration": list(item.declaration),
                    "direct_effects": list(item.direct_effects),
                    "unresolved": list(item.unresolved),
                    "protocol": item.protocol,
                }
                for item in self.symbols
            ],
            "edges": [{**asdict(edge), "span": asdict(edge.span)} for edge in self.edges],
            "diagnostics": [asdict(item) for item in self.diagnostics],
        }

    def reverse_closure(self, seeds: Iterable[str]) -> tuple[str, ...]:
        reverse: dict[str, set[str]] = defaultdict(set)
        for edge in self.edges:
            if edge.dependency is not None:
                reverse[edge.dependency].add(edge.caller)
        found = set(seeds)
        queue = deque(sorted(found))
        while queue:
            dependency = queue.popleft()
            for caller in sorted(reverse.get(dependency, ())):
                if caller not in found:
                    found.add(caller)
                    queue.append(caller)
        return tuple(sorted(found))


@dataclass(frozen=True)
class ChangeSet:
    base_commit: str | None
    changed_paths: tuple[str, ...]
    changed_symbols: tuple[str, ...]
    removed_symbols: tuple[str, ...]
    impacted_symbols: tuple[str, ...]
    full_run_required: bool
    fallback_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {"schema_version": 1, **asdict(self)}


EFFECT_REGISTRY_VERSION = 1

_EFFECT_RULES = {
    "builtins.open": "open",
    "io.open": "open",
    "pathlib.Path.open": "open",
    "pathlib.Path.read_text": "filesystem-read",
    "pathlib.Path.read_bytes": "filesystem-read",
    "pathlib.Path.write_text": "filesystem-write",
    "pathlib.Path.write_bytes": "filesystem-write",
    "pathlib.Path.touch": "filesystem-write",
    "pathlib.Path.unlink": "filesystem-write",
    "pathlib.Path.mkdir": "filesystem-write",
    "os.listdir": "filesystem-read",
    "os.scandir": "filesystem-read",
    "os.stat": "filesystem-read",
    "os.remove": "filesystem-write",
    "os.rename": "filesystem-write",
    "shutil.copy": "filesystem-read-write",
    "shutil.copyfile": "filesystem-read-write",
    "requests.get": "network-read",
    "requests.post": "network-write",
    "requests.request": "network-unknown",
    "requests.Session.get": "network-read",
    "requests.Session.post": "network-write",
    "requests.Session.request": "network-unknown",
    "requests.Session.put": "network-write",
    "requests.Session.patch": "network-write",
    "requests.Session.delete": "network-write",
    "httpx.Client.get": "network-read",
    "httpx.Client.post": "network-write",
    "httpx.Client.put": "network-write",
    "httpx.Client.patch": "network-write",
    "httpx.Client.delete": "network-write",
    "httpx.Client.request": "network-unknown",
    "httpx.AsyncClient.get": "network-read",
    "httpx.AsyncClient.post": "network-write",
    "httpx.AsyncClient.put": "network-write",
    "httpx.AsyncClient.patch": "network-write",
    "httpx.AsyncClient.delete": "network-write",
    "httpx.AsyncClient.request": "network-unknown",
    "socket.socket.connect": "network-write",
    "socket.socket.send": "network-write",
    "socket.socket.sendall": "network-write",
    "socket.socket.recv": "network-read",
    "socket.socket.recvfrom": "network-read",
    "httpx.get": "network-read",
    "httpx.post": "network-write",
    "httpx.request": "network-unknown",
    "urllib.request.urlopen": "network-unknown",
    "socket.connect": "network-write",
    "socket.create_connection": "network-write",
    "socket.getaddrinfo": "network-read",
    "subprocess.run": "process-execution",
    "subprocess.Popen": "process-execution",
    "subprocess.call": "process-execution",
    "subprocess.check_call": "process-execution",
    "subprocess.check_output": "process-execution",
    "os.system": "process-execution",
    "print": "console-write",
    "input": "console-read",
}
_KNOWN_PURE = frozenset(
    {
        "abs",
        "all",
        "any",
        "bool",
        "dict",
        "enumerate",
        "filter",
        "float",
        "int",
        "isinstance",
        "iter",
        "len",
        "list",
        "map",
        "max",
        "min",
        "reversed",
        "round",
        "set",
        "sorted",
        "str",
        "sum",
        "tuple",
        "zip",
        "range",
        "repr",
        "pathlib.Path",
        "requests.Session",
        "httpx.Client",
        "httpx.AsyncClient",
        "socket.socket",
        "hash",
    }
)
_REGISTRY_FINGERPRINT = hashlib.sha256(
    json.dumps(
        {
            "version": EFFECT_REGISTRY_VERSION,
            "rules": _EFFECT_RULES,
            "known_pure": sorted(_KNOWN_PURE),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
).hexdigest()


def _digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _dump(node: ast.AST) -> str:
    return ast.dump(node, annotate_fields=True, include_attributes=False)


def _dotted(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted(node.value)
        return f"{parent}.{node.attr}" if parent else None
    return None


def _module_name(path: str) -> str:
    parts = Path(path).with_suffix("").parts
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or "__main__"


def _span(path: str, node: ast.AST) -> SourceSpan:
    line = getattr(node, "lineno", 1)
    return SourceSpan(
        path,
        line,
        getattr(node, "end_lineno", line),
        getattr(node, "col_offset", 0),
        getattr(node, "end_col_offset", 0),
    )


def _signature_payload(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, object]:
    return {
        "args": _dump(node.args),
        "returns": _dump(node.returns) if node.returns else None,
        "decorators": [_dump(item) for item in node.decorator_list],
        "type_comment": node.type_comment,
    }


def _runtime_definition(node: ast.AST) -> object:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return {
            "function": node.name,
            "signature": _signature_payload(node),
            "docstring": ast.get_docstring(node, clean=False),
        }
    if isinstance(node, ast.ClassDef):
        return {
            "class": node.name,
            "bases": [_dump(item) for item in node.bases],
            "keywords": [_dump(item) for item in node.keywords],
            "decorators": [_dump(item) for item in node.decorator_list],
            "body": [_runtime_definition(item) for item in node.body],
            "docstring": ast.get_docstring(node, clean=False),
        }
    return _dump(node)


def _effect_declaration(node: _DefinitionNode) -> tuple[str, ...]:
    doc = ast.get_docstring(node, clean=False)
    if not doc:
        return ()
    lines = doc.splitlines()
    for index, line in enumerate(lines):
        if line.strip() != "Effects:":
            continue
        result: list[str] = []
        for item in lines[index + 1 :]:
            value = item.strip()
            if not value:
                if result:
                    break
                continue
            if value.endswith(":") or value.startswith(("pre:", "post", "inv:", "raises:")):
                break
            result.append(value)
        return tuple(sorted(result))
    return ()


def _function_locals(node: ast.FunctionDef | ast.AsyncFunctionDef) -> frozenset[str]:
    names = {arg.arg for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)}
    if node.args.vararg:
        names.add(node.args.vararg.arg)
    if node.args.kwarg:
        names.add(node.args.kwarg.arg)

    class LocalNames(ast.NodeVisitor):
        def visit_Name(self, node: ast.Name) -> None:
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            names.add(node.name)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            names.add(node.name)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            names.add(node.name)

        def visit_Lambda(self, node: ast.Lambda) -> None:
            return

    visitor = LocalNames()
    for statement in node.body:
        visitor.visit(statement)
    return frozenset(names)


def _module_locals(tree: ast.Module) -> frozenset[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for child in ast.walk(target):
                    if isinstance(child, ast.Name):
                        names.add(child.id)
    return frozenset(names)


def _module_rebound_names(tree: ast.Module) -> frozenset[str]:
    names: set[str] = set()

    class ReboundNames(ast.NodeVisitor):
        def visit_Name(self, node: ast.Name) -> None:
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            names.add(node.name)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            names.add(node.name)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            names.add(node.name)

        def visit_Import(self, node: ast.Import) -> None:
            return

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            return

    visitor = ReboundNames()
    for statement in tree.body:
        visitor.visit(statement)
    return frozenset(names)


class _NestedDefinitionSkipper(ast.NodeVisitor):
    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for expression in (*node.decorator_list, *node.args.defaults, *node.args.kw_defaults):
            if expression is not None:
                self.visit(expression)
        for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
            if arg.annotation is not None:
                self.visit(arg.annotation)
        if node.args.vararg and node.args.vararg.annotation:
            self.visit(node.args.vararg.annotation)
        if node.args.kwarg and node.args.kwarg.annotation:
            self.visit(node.args.kwarg.annotation)
        if node.returns:
            self.visit(node.returns)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        for expression in (*node.args.defaults, *node.args.kw_defaults):
            if expression is not None:
                self.visit(expression)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for expression in (*node.decorator_list, *node.bases, *node.keywords):
            self.visit(expression)


@dataclass
class _Pending:
    id: SymbolId
    node: _DefinitionNode
    path: str
    scope: tuple[str, ...]
    class_name: str | None
    local_names: frozenset[str]
    path_receivers: frozenset[str]
    receiver_types: tuple[tuple[str, str], ...]


class _CallVisitor(_NestedDefinitionSkipper):
    def __init__(self, path: str) -> None:
        self.path = path
        self.calls: list[tuple[ast.Call, SourceSpan]] = []

    def visit_Call(self, node: ast.Call) -> None:
        self.calls.append((node, _span(self.path, node)))
        self.generic_visit(node)


class _Unit:
    def __init__(self, path: str, source: str) -> None:
        self.path = path
        self.module = _module_name(path)
        self.tree = ast.parse(source, filename=path)
        self.imports: dict[str, str] = {}
        self.pending: list[_Pending] = []
        self._ordinals: dict[tuple[str, str], int] = defaultdict(int)
        self._read_imports()
        self.module_rebound_names = _module_rebound_names(self.tree)
        self._add(self.tree, "module", ("<module>",), None, _module_locals(self.tree))
        self._collect(self.tree.body, (), None)

    def _read_imports(self) -> None:
        package = self.module.split(".")[:-1]
        if self.path.endswith("/__init__.py"):
            package = self.module.split(".")
        for node in self.tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    key = alias.asname or alias.name.split(".")[0]
                    self.imports[key] = alias.name if alias.asname else alias.name.split(".")[0]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package[: max(0, len(package) - node.level + 1)]
                    imported_module = ".".join((*base, node.module or "")).rstrip(".")
                else:
                    imported_module = node.module or ""
                for alias in node.names:
                    if alias.name != "*":
                        value = f"{imported_module}.{alias.name}" if imported_module else alias.name
                        self.imports[alias.asname or alias.name] = value

    def _add(
        self,
        node: _DefinitionNode,
        kind: str,
        scope: tuple[str, ...],
        class_name: str | None,
        local_names: frozenset[str],
    ) -> None:
        qualified = "<module>" if isinstance(node, ast.Module) else ".".join((*scope, node.name))
        key = (qualified, kind)
        discriminator = self._ordinals[key]
        self._ordinals[key] += 1
        self.pending.append(
            _Pending(
                SymbolId(self.module, qualified, kind, discriminator),
                node,
                self.path,
                scope,
                class_name,
                local_names,
                _path_receivers(node, self.imports),
                _receiver_types(node, self.imports),
            )
        )

    def _collect(
        self, body: list[ast.stmt], scope: tuple[str, ...], class_name: str | None
    ) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                self._add(node, "class", scope, class_name, frozenset())
                class_scope = (*scope, node.name)
                self._collect(node.body, class_scope, ".".join(class_scope))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"
                self._add(node, kind, scope, class_name, _function_locals(node))
                self._collect_nested(node.body, (*scope, node.name), class_name)
            else:
                for child in _nested_bodies(node):
                    self._collect(child, scope, class_name)

    def _collect_nested(
        self, body: list[ast.stmt], scope: tuple[str, ...], class_name: str | None
    ) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"
                self._add(node, kind, scope, class_name, _function_locals(node))
                self._collect_nested(node.body, (*scope, node.name), class_name)
            elif isinstance(node, ast.ClassDef):
                self._add(node, "class", scope, class_name, frozenset())
                nested_scope = (*scope, node.name)
                self._collect(node.body, nested_scope, ".".join(nested_scope))
            else:
                for child in _nested_bodies(node):
                    self._collect_nested(child, scope, class_name)


def _nested_bodies(node: ast.stmt) -> list[list[ast.stmt]]:
    if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
        return [node.body, getattr(node, "orelse", [])]
    if isinstance(node, ast.Try):
        return [
            node.body,
            node.orelse,
            node.finalbody,
            *(handler.body for handler in node.handlers),
        ]
    if isinstance(node, ast.Match):
        return [case.body for case in node.cases]
    return []


def _path_receivers(node: ast.AST, imports: dict[str, str]) -> frozenset[str]:
    receivers: set[str] = set()
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return frozenset()

    def is_path_type(annotation: ast.expr) -> bool:
        name = _dotted(annotation)
        return name == "pathlib.Path" or (name is not None and imports.get(name) == "pathlib.Path")

    arguments = (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
    for argument in arguments:
        if argument.annotation and is_path_type(argument.annotation):
            receivers.add(argument.arg)
    for child in ast.walk(node):
        if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
            if child.annotation and is_path_type(child.annotation):
                receivers.add(child.target.id)
        if isinstance(child, ast.Assign) and isinstance(child.value, ast.Call):
            name = _dotted(child.value.func)
            if name == "pathlib.Path" or (name is not None and imports.get(name) == "pathlib.Path"):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        receivers.add(target.id)
    return frozenset(receivers)


def _receiver_types(node: ast.AST, imports: dict[str, str]) -> tuple[tuple[str, str], ...]:
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return ()
    result: dict[str, str] = {}

    def imported_type(name: str | None) -> str | None:
        if name is None:
            return None
        head, dot, tail = name.partition(".")
        imported = imports.get(head)
        if imported is not None:
            return f"{imported}.{tail}" if dot else imported
        return name if "." in name else None

    arguments = (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
    for argument in arguments:
        resolved = imported_type(_dotted(argument.annotation)) if argument.annotation else None
        if resolved is not None:
            result[argument.arg] = resolved
    for child in ast.walk(node):
        if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
            resolved = imported_type(_dotted(child.annotation))
            if resolved is not None:
                result[child.target.id] = resolved
        elif isinstance(child, ast.Assign) and isinstance(child.value, ast.Call):
            resolved = imported_type(_dotted(child.value.func))
            if resolved is not None:
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        result[target.id] = resolved
    return tuple(sorted(result.items()))


def _open_effect(call: ast.Call, *, mode_position: int = 1) -> tuple[set[str], bool]:
    mode: str | None = "r"
    if len(call.args) > mode_position:
        value = call.args[mode_position]
        mode = (
            value.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str)
            else None
        )
    else:
        keyword = next((item for item in call.keywords if item.arg == "mode"), None)
        if keyword is not None:
            mode = (
                keyword.value.value
                if isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str)
                else None
            )
    if mode is None:
        return {"filesystem-read", "filesystem-write"}, True
    if "+" in mode:
        return {"filesystem-read", "filesystem-write"}, False
    if mode and mode[0] in "wax":
        return {"filesystem-write"}, False
    if mode and mode[0] == "r":
        return {"filesystem-read"}, False
    return {"filesystem-read", "filesystem-write"}, True


def _effect_for_call(name: str, call: ast.Call) -> tuple[set[str], bool]:
    rule = _EFFECT_RULES.get(name)
    if rule is None:
        return set(), False
    if rule == "open":
        return _open_effect(call, mode_position=0 if name == "pathlib.Path.open" else 1)
    if rule == "filesystem-read-write":
        return {"filesystem-read", "filesystem-write"}, False
    if rule == "network-unknown":
        return {"network-read", "network-write"}, True
    return {rule}, False


def _resolve_import(name: str, unit: _Unit, pending: _Pending) -> str | None:
    head, dot, tail = name.partition(".")
    if head in unit.module_rebound_names or (
        head in pending.local_names and pending.id.kind != "module"
    ):
        return None
    imported = unit.imports.get(head)
    if imported is not None:
        return f"{imported}.{tail}" if dot else imported
    if name == "open":
        return "builtins.open"
    return name if "." in name or name in _KNOWN_PURE else None


def _resolve_internal(name: str, unit: _Unit, pending: _Pending) -> str | None:
    candidates = [
        candidate
        for candidate in unit.pending
        if candidate.id.kind in {"function", "async_function"}
    ]
    if pending.class_name and name.startswith(("self.", "cls.")):
        wanted = f"{pending.class_name}.{name.split('.', 1)[1]}"
        matches = [item.id.value for item in candidates if item.id.qualified_name == wanted]
        return matches[0] if len(matches) == 1 else None
    if "." not in name:
        scope = pending.scope
        if pending.id.kind in {"function", "async_function"}:
            scope = (*scope, pending.id.qualified_name.rsplit(".", 1)[-1])
        for depth in range(len(scope), -1, -1):
            wanted = ".".join((*scope[:depth], name))
            matches = [item.id.value for item in candidates if item.id.qualified_name == wanted]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                return None
    module_prefix = f"{unit.module}."
    if name.startswith(module_prefix):
        wanted = name[len(module_prefix) :]
        matches = [item.id.value for item in candidates if item.id.qualified_name == wanted]
        if len(matches) == 1:
            return matches[0]
    return None


def _call_target(call: ast.Call, unit: _Unit, pending: _Pending) -> str | None:
    name = _dotted(call.func)
    if isinstance(call.func, ast.Attribute):
        receiver = call.func.value
        if isinstance(receiver, ast.Name):
            receiver_type = dict(pending.receiver_types).get(receiver.id)
            method = f"{receiver_type}.{call.func.attr}" if receiver_type else None
            if method in _EFFECT_RULES:
                return method
        if isinstance(receiver, ast.Name) and receiver.id in pending.path_receivers:
            if call.func.attr in {
                "open",
                "read_text",
                "read_bytes",
                "write_text",
                "write_bytes",
                "touch",
                "unlink",
                "mkdir",
            }:
                return f"pathlib.Path.{call.func.attr}"
        if isinstance(receiver, ast.Call):
            constructor = _dotted(receiver.func)
            if constructor is not None:
                resolved = unit.imports.get(constructor, constructor)
                if resolved == "pathlib.Path":
                    return f"pathlib.Path.{call.func.attr}"
    if name is None:
        return None
    return _resolve_import(name, unit, pending)


def _analyze_symbol(
    unit: _Unit,
    pending: _Pending,
    by_qualified: dict[str, list[str]],
) -> tuple[SymbolRecord, list[DependencyEdge]]:
    node = pending.node
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        implementation_hash = _digest([_dump(item) for item in node.body])
        signature_hash = _digest(
            {
                **_signature_payload(node),
                "defaults": [
                    _dump(item)
                    for item in (*node.args.defaults, *node.args.kw_defaults)
                    if item is not None
                ],
            }
        )
    elif isinstance(node, ast.ClassDef):
        implementation_hash = _digest([_runtime_definition(item) for item in node.body])
        signature_hash = _digest(
            {
                "bases": [_dump(item) for item in node.bases],
                "keywords": [_dump(item) for item in node.keywords],
                "decorators": [_dump(item) for item in node.decorator_list],
            }
        )
    else:
        implementation_hash = _digest([_runtime_definition(item) for item in node.body])
        signature_hash = _digest([])

    visitor = _CallVisitor(unit.path)
    for statement in node.body:
        visitor.visit(statement)
    direct: set[str] = set()
    unresolved: set[str] = set()
    edges: list[DependencyEdge] = []
    for call, location in visitor.calls:
        raw_name = _dotted(call.func)
        target = _call_target(call, unit, pending)
        local_id = _resolve_internal(raw_name or "", unit, pending)
        if local_id is None and target is not None:
            local_id = _resolve_internal(target, unit, pending)
        if local_id is None and target:
            matches = by_qualified.get(target, [])
            if len(matches) == 1:
                local_id = matches[0]
            elif len(matches) > 1:
                unresolved.add(target)
        if local_id:
            edges.append(
                DependencyEdge(
                    pending.id.value,
                    local_id,
                    "call",
                    target or raw_name or "call",
                    "ast-call",
                    "certain",
                    location,
                )
            )
            continue
        if target is None:
            unresolved_name = raw_name or "dynamic call"
            unresolved.add(unresolved_name)
            edges.append(
                DependencyEdge(
                    pending.id.value,
                    None,
                    "unresolved",
                    unresolved_name,
                    "ast-call",
                    "unknown",
                    location,
                )
            )
            continue
        effects, uncertain = _effect_for_call(target, call)
        if effects:
            direct.update(effects)
            for effect in sorted(effects):
                edges.append(
                    DependencyEdge(
                        pending.id.value,
                        None,
                        "effect",
                        target,
                        "registry",
                        "heuristic" if uncertain else "certain",
                        location,
                        effect,
                    )
                )
            if uncertain:
                unresolved.add(target)
        elif target not in _KNOWN_PURE and not target.startswith(("typing.", "dataclasses.")):
            unresolved.add(target)
            edges.append(
                DependencyEdge(
                    pending.id.value,
                    None,
                    "unresolved",
                    target,
                    "unregistered-call",
                    "heuristic",
                    location,
                )
            )

    protocol = False
    if isinstance(node, ast.ClassDef):
        for base in node.bases:
            base_name = _dotted(base)
            if base_name is None:
                continue
            resolved_base = _resolve_import(base_name, unit, pending)
            if resolved_base in {"typing.Protocol", "typing_extensions.Protocol"}:
                protocol = True
            target_base = resolved_base or f"{unit.module}.{base_name}"
            class_matches = [
                item
                for item in by_qualified.get(target_base, [])
                if item.rsplit("#", 1)[-1].startswith("class:")
            ]
            if len(class_matches) == 1:
                edges.append(
                    DependencyEdge(
                        pending.id.value,
                        class_matches[0],
                        "inheritance",
                        target_base,
                        "ast-base",
                        "certain",
                        _span(unit.path, base),
                    )
                )

    declaration = _effect_declaration(node)
    contract_hash = _digest(ast.get_docstring(node, clean=False))
    return (
        SymbolRecord(
            pending.id,
            _span(unit.path, node),
            implementation_hash,
            signature_hash,
            contract_hash,
            declaration,
            tuple(sorted(direct)),
            tuple(sorted(unresolved)),
            protocol,
        ),
        edges,
    )


def analyze_sources(sources: dict[str, str], *, root: Path | str = ".") -> AnalysisGraph:
    root_path = Path(root).resolve()
    units: list[_Unit] = []
    diagnostics: list[AnalysisDiagnostic] = []
    for raw_path, source in sorted(sources.items()):
        path = Path(raw_path)
        if path.is_absolute():
            try:
                relative = path.resolve().relative_to(root_path).as_posix()
            except ValueError:
                diagnostics.append(
                    AnalysisDiagnostic(
                        "path-outside-root", str(path), "Source path is outside analysis root"
                    )
                )
                continue
        else:
            relative = path.as_posix()
        try:
            units.append(_Unit(relative, source))
        except (SyntaxError, ValueError) as exc:
            diagnostics.append(
                AnalysisDiagnostic("parse-error", relative, f"{type(exc).__name__}: {exc}")
            )

    by_qualified: dict[str, list[str]] = defaultdict(list)
    pending_items = [(unit, item) for unit in units for item in unit.pending]
    for unit, pending in pending_items:
        target = f"{unit.module}.{pending.id.qualified_name}"
        by_qualified[target].append(pending.id.value)

    symbols: list[SymbolRecord] = []
    edges: list[DependencyEdge] = []
    for unit, pending in pending_items:
        symbol, symbol_edges = _analyze_symbol(unit, pending, by_qualified)
        symbols.append(symbol)
        edges.extend(symbol_edges)
    return AnalysisGraph(
        str(root_path),
        tuple(sorted(symbols, key=lambda item: item.id)),
        tuple(
            sorted(
                edges,
                key=lambda item: (
                    item.caller,
                    item.dependency or "",
                    item.target,
                    item.span,
                ),
            )
        ),
        tuple(sorted(diagnostics, key=lambda item: (item.path, item.code, item.message))),
        _REGISTRY_FINGERPRINT,
    )


def analyze_project(root: Path | str) -> AnalysisGraph:
    root_path = Path(root).resolve()
    sources: dict[str, str] = {}
    for path in sorted(root_path.rglob("*.py")):
        relative = path.relative_to(root_path)
        if any(
            part in {".git", ".venv", "__pycache__", "build", "dist", ".taskledger"}
            for part in relative.parts
        ):
            continue
        try:
            sources[relative.as_posix()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"cannot read Python source {relative}: {exc}") from exc
    return analyze_sources(sources, root=root_path)


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False)
    if check and result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(message or f"git {' '.join(args)} failed with {result.returncode}")
    return result


def _git_python_sources(root: Path, commit: str) -> dict[str, str]:
    paths = _git(root, "ls-tree", "-r", "--name-only", "-z", commit).stdout
    result: dict[str, str] = {}
    for raw_path in paths.split(b"\0"):
        if not raw_path.endswith(b".py"):
            continue
        path = raw_path.decode("utf-8", errors="surrogateescape")
        content = _git(root, "show", f"{commit}:{path}", check=False)
        if content.returncode == 0:
            result[path] = content.stdout.decode("utf-8", errors="replace")
    return result


def _changed_paths(root: Path, commit: str) -> set[str]:
    output = _git(root, "diff", "--name-status", "-z", "--find-renames", commit, "--").stdout
    values = output.decode("utf-8", errors="surrogateescape").split("\0")
    paths: set[str] = set()
    index = 0
    while index < len(values) and values[index]:
        code = values[index]
        index += 1
        if code.startswith(("R", "C")):
            paths.update((values[index], values[index + 1]))
            index += 2
        else:
            paths.add(values[index])
            index += 1
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z").stdout
    paths.update(
        path for path in untracked.decode("utf-8", errors="surrogateescape").split("\0") if path
    )
    return paths


def detect_changes(
    root: Path | str, base: str, *, current_graph: AnalysisGraph | None = None
) -> ChangeSet:
    root_path = Path(root).resolve()
    reasons: list[str] = []
    try:
        commit = (
            _git(root_path, "rev-parse", "--verify", f"{base}^{{commit}}").stdout.decode().strip()
        )
        paths = _changed_paths(root_path, commit)
        old_graph = analyze_sources(_git_python_sources(root_path, commit), root=root_path)
        new_graph = current_graph or analyze_project(root_path)
    except (OSError, ValueError, UnicodeError) as exc:
        graph = current_graph or analyze_project(root_path)
        all_symbols = tuple(symbol.id.value for symbol in graph.symbols)
        return ChangeSet(
            None,
            tuple(
                sorted(path.relative_to(root_path).as_posix() for path in root_path.rglob("*.py"))
            ),
            all_symbols,
            (),
            all_symbols,
            True,
            (f"Git change detection unavailable: {exc}",),
        )

    old_by_id = {symbol.id.value: symbol for symbol in old_graph.symbols}
    new_by_id = {symbol.id.value: symbol for symbol in new_graph.symbols}
    changed: set[str] = set()
    removed: set[str] = set()
    for symbol_id in old_by_id.keys() | new_by_id.keys():
        before, after = old_by_id.get(symbol_id), new_by_id.get(symbol_id)
        if before is None:
            changed.add(symbol_id)
        elif after is None:
            removed.add(symbol_id)
        elif (
            before.implementation_hash != after.implementation_hash
            or before.signature_hash != after.signature_hash
            or before.contract_hash != after.contract_hash
            or before.declaration != after.declaration
        ):
            changed.add(symbol_id)

    global_files = {
        "conftest.py",
        "pytest.ini",
        "pyproject.toml",
        "tox.ini",
        "setup.cfg",
        "requirements.txt",
        "uv.lock",
        "poetry.lock",
        "Pipfile.lock",
    }
    full_run = any(not path.endswith(".py") or Path(path).name in global_files for path in paths)
    if old_graph.diagnostics or new_graph.diagnostics:
        reasons.append("Source parse diagnostics invalidate incremental mapping")
        full_run = True
    if any(Path(path).name == "conftest.py" for path in paths):
        reasons.append("conftest.py change requires full test collection")
        full_run = True
    if any(not path.endswith(".py") for path in paths):
        reasons.append("Changed non-Python resource has no verified dependency mapping")
    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in (*old_graph.edges, *new_graph.edges):
        if edge.dependency:
            reverse[edge.dependency].add(edge.caller)
    impacted = changed | removed
    queue = deque(sorted(impacted))
    while queue:
        dependency = queue.popleft()
        for caller in sorted(reverse.get(dependency, ())):
            if caller not in impacted:
                impacted.add(caller)
                queue.append(caller)
    return ChangeSet(
        commit,
        tuple(sorted(paths)),
        tuple(sorted(changed)),
        tuple(sorted(removed)),
        tuple(sorted(impacted)),
        full_run,
        tuple(sorted(set(reasons))),
    )
