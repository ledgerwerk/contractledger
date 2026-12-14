from __future__ import annotations

import ast
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath
from typing import cast

from .model import ExportContract, Finding, SymbolContract


@dataclass(frozen=True)
class ImportTarget:
    """An import alias represented by its source module and member.

    Effects:
    pure"""

    module: str
    name: str | None


@dataclass(frozen=True)
class ModuleExports:
    """Static top-level export information for one source module.

    Effects:
    pure"""

    module: str
    all_names: tuple[str, ...] | None
    has_all: bool
    imports: dict[str, ImportTarget]
    local_names: frozenset[str]

    @property
    def dynamic_all(self) -> bool:
        """Whether the module's __all__ could not be resolved statically.

        Effects:
        pure"""
        return self.has_all and self.all_names is None


def _module_name(relpath: str) -> tuple[str, str]:
    path = PurePosixPath(relpath)
    is_package = path.name == "__init__.py"
    parts = path.parts[:-1] if is_package else (*path.parts[:-1], path.stem)
    return ".".join(parts), "package" if is_package else "module"


def _from_module(module: str, kind: str, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    package_parts = module.split(".") if kind == "package" else module.split(".")[:-1]
    keep = len(package_parts) - node.level + 1
    if keep < 0:
        return ""
    parts = package_parts[:keep]
    if node.module:
        parts.extend(node.module.split("."))
    return ".".join(parts)


def _literal_names(node: ast.expr) -> tuple[str, ...] | None:
    try:
        value: object = ast.literal_eval(node)
    except (ValueError, TypeError):
        return None
    if not isinstance(value, (list, tuple)):
        return None
    items = cast(list[object] | tuple[object, ...], value)
    names: list[str] = []
    for item in items:
        if not isinstance(item, str):
            return None
        names.append(item)
    return tuple(names)


def _assigned_names(target: ast.expr) -> set[str]:
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        names: set[str] = set()
        for item in target.elts:
            names.update(_assigned_names(item))
        return names
    return set()


def parse_module_exports(relpath: str, source: str) -> ModuleExports:
    """Parse a module's static __all__ and import aliases without importing it.

    Effects:
    pure"""
    tree = ast.parse(source, filename=relpath)
    module, kind = _module_name(relpath)
    imports: dict[str, ImportTarget] = {}
    local_names: set[str] = set()
    all_names: tuple[str, ...] | None = None
    has_all = False
    top_level_all_seen = False

    for statement in tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local_names.add(statement.name)
        elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            for target in targets:
                assigned = _assigned_names(target)
                local_names.update(assigned)
                if "__all__" in assigned:
                    has_all = True
                    top_level_all_seen = True
                    value = statement.value
                    all_names = _literal_names(value) if value is not None else None
        elif isinstance(statement, ast.AugAssign) and "__all__" in _assigned_names(
            statement.target
        ):
            has_all = True
            top_level_all_seen = True
            addition = _literal_names(statement.value)
            if statement.op.__class__ is ast.Add and all_names is not None and addition is not None:
                all_names += addition
            else:
                all_names = None
        elif isinstance(statement, ast.Import):
            for alias in statement.names:
                bound_name = alias.asname or alias.name.split(".")[0]
                target_module = alias.name if alias.asname else alias.name.split(".")[0]
                imports[bound_name] = ImportTarget(target_module, None)
                local_names.add(bound_name)
        elif isinstance(statement, ast.ImportFrom):
            target_module = _from_module(module, kind, statement)
            for alias in statement.names:
                if alias.name == "*":
                    continue
                bound_name = alias.asname or alias.name
                imports[bound_name] = ImportTarget(target_module, alias.name)
                local_names.add(bound_name)

    if not top_level_all_seen:
        has_all = any(
            isinstance(node, ast.Name) and node.id == "__all__" for node in ast.walk(tree)
        )
    all_mutation = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "__all__"
        for node in ast.walk(tree)
    )
    if all_mutation:
        has_all = True
        all_names = None

    return ModuleExports(
        module=module,
        all_names=all_names,
        has_all=has_all,
        imports=imports,
        local_names=frozenset(local_names),
    )


def resolve_public_exports(
    surfaces: tuple[ModuleExports, ...],
    symbols: tuple[SymbolContract, ...],
    public_modules: tuple[str, ...],
) -> tuple[tuple[ExportContract, ...], tuple[Finding, ...]]:
    """Resolve configured exports to their origins using only parsed AST data.

    Effects:
    pure"""
    modules = {surface.module: surface for surface in surfaces}
    definitions = {
        (module, symbol.qualname): symbol.symbol
        for symbol in symbols
        if "." not in symbol.qualname
        for module, _kind in (_module_name(symbol.path),)
    }
    findings: list[Finding] = []
    exports: list[ExportContract] = []

    def resolve(
        module: str,
        name: str,
        chain: tuple[str, ...],
        active: frozenset[tuple[str, str]],
        export_symbol: str,
    ) -> tuple[str | None, tuple[str, ...]]:
        key = (module, name)
        identity = f"{module}:{name}"
        if key in active:
            cycle = " -> ".join((*chain, identity))
            findings.append(
                Finding("error", "export-cycle", export_symbol, f"Cyclic public re-export: {cycle}")
            )
            return None, (*chain, identity)
        surface = modules.get(module)
        if surface is None:
            findings.append(
                Finding(
                    "error",
                    "unresolved-public-export",
                    export_symbol,
                    f"Public export target is not an in-repository module: {identity}",
                )
            )
            return None, (*chain, identity)

        next_chain = (*chain, identity)
        target = surface.imports.get(name)
        if target is not None:
            if target.name is None:
                if target.module in modules:
                    return f"module:{target.module}", (*next_chain, target.module)
                findings.append(
                    Finding(
                        "error",
                        "unresolved-public-export",
                        export_symbol,
                        f"Public export references an external or missing module: {target.module}",
                    )
                )
                return None, next_chain
            return resolve(
                target.module,
                target.name,
                next_chain,
                active | {key},
                export_symbol,
            )

        submodule = f"{module}.{name}" if module else name
        if submodule in modules:
            return f"module:{submodule}", (*next_chain, f"module:{submodule}")
        definition = definitions.get(key)
        if definition is not None:
            return definition, next_chain
        if name in surface.local_names:
            return identity, next_chain
        findings.append(
            Finding(
                "error",
                "unresolved-public-export",
                export_symbol,
                f"Public export does not resolve to a local definition or import: {identity}",
            )
        )
        return None, next_chain

    selected = sorted(
        (
            surface
            for surface in surfaces
            if any(fnmatchcase(surface.module, pattern) for pattern in public_modules)
        ),
        key=lambda surface: surface.module,
    )
    for pattern in public_modules:
        if not any(fnmatchcase(surface.module, pattern) for surface in surfaces):
            findings.append(
                Finding(
                    "error",
                    "public-module-not-found",
                    pattern,
                    f"Configured public module pattern matches no source modules: {pattern}",
                )
            )
    for surface in selected:
        if surface.dynamic_all:
            findings.append(
                Finding(
                    "error",
                    "dynamic-public-surface",
                    surface.module,
                    f"Configured public module has a non-static __all__: {surface.module}",
                )
            )
            continue
        names = (
            surface.all_names
            if surface.has_all
            else tuple(sorted(name for name in surface.local_names if not name.startswith("_")))
        )
        for name in dict.fromkeys(names or ()):
            export_symbol = f"{surface.module}:{name}"
            definition, chain = resolve(surface.module, name, (), frozenset(), export_symbol)
            if definition is not None:
                exports.append(
                    ExportContract(
                        symbol=export_symbol,
                        module=surface.module,
                        name=name,
                        definition=definition,
                        resolution_chain=chain,
                    )
                )

    return (
        tuple(sorted(exports, key=lambda item: (item.module, item.name))),
        tuple(sorted(findings, key=lambda finding: (finding.code, finding.message))),
    )
