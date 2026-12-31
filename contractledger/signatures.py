from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from typing import Literal

ParameterKind = Literal[
    "positional_only",
    "positional_or_keyword",
    "var_positional",
    "keyword_only",
    "var_keyword",
]
CallableKind = Literal["function", "async_function", "method", "async_method"]


@dataclass(frozen=True)
class SignatureParameter:
    """One parameter in a canonical callable signature.

    Effects:
    pure"""

    name: str
    kind: ParameterKind
    annotation: str | None
    default: str | None


@dataclass(frozen=True)
class CallableSignature:
    """Formatting-insensitive callable signature data derived from AST.

    Effects:
    pure"""

    kind: CallableKind
    parameters: tuple[SignatureParameter, ...]
    return_annotation: str | None
    decorators: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Effects:
        pure"""
        return asdict(self)


def _is_ast_class(name: str) -> bool:
    candidate = getattr(ast, name, None)
    return isinstance(candidate, type) and issubclass(candidate, ast.AST)


def _render_description(node: ast.expr) -> str | None:
    """Render an AST dump description or literal in canonical form without empty fields."""
    if isinstance(node, ast.Constant):
        return repr(node.value)
    if isinstance(node, ast.Name) and node.id == "Ellipsis":
        return "Ellipsis"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        operand = node.operand
        if isinstance(operand, ast.Constant) and isinstance(operand.value, (int, float, complex)):
            return repr(-operand.value)
        return None
    if isinstance(node, (ast.List, ast.Tuple)):
        items: list[str] = []
        for element in node.elts:
            rendered = _render_description(element)
            if rendered is None:
                return None
            items.append(rendered)
        return "[" + ", ".join(items) + "]"
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.args:
        if not _is_ast_class(node.func.id):
            return None
        fields: list[str] = []
        for keyword in node.keywords:
            if keyword.arg is None:
                return None
            rendered = _render_description(keyword.value)
            if rendered is None:
                return None
            if rendered in ("None", "[]"):
                continue
            fields.append(f"{keyword.arg}={rendered}")
        return f"{node.func.id}({', '.join(fields)})"
    return None


def _canonical_identity(text: str) -> str:
    """Canonical, Python-version-stable identity for expression text or a dump rendering."""
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError:
        return text
    body = tree.body
    if (
        isinstance(body, ast.Call)
        and isinstance(body.func, ast.Name)
        and not body.args
        and _is_ast_class(body.func.id)
    ):
        rendered = _render_description(body)
        if rendered is not None:
            return rendered
    return _canonical_identity(ast.dump(tree, include_attributes=False))


def _expression(node: ast.expr | None) -> str | None:
    if node is None:
        return None
    return _canonical_identity(ast.dump(node, annotate_fields=True, include_attributes=False))


def signature_from_ast(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    is_method: bool,
) -> CallableSignature:
    """Build a canonical signature from a function or method AST node.

    Effects:
    pure"""
    args = node.args
    positional = args.posonlyargs + args.args
    default_offset = len(positional) - len(args.defaults)
    parameters: list[SignatureParameter] = []

    for index, argument in enumerate(args.posonlyargs):
        default_index = index - default_offset
        default = args.defaults[default_index] if default_index >= 0 else None
        parameters.append(
            SignatureParameter(
                name=argument.arg,
                kind="positional_only",
                annotation=_expression(argument.annotation),
                default=_expression(default),
            )
        )

    for index, argument in enumerate(args.args, start=len(args.posonlyargs)):
        default_index = index - default_offset
        default = args.defaults[default_index] if default_index >= 0 else None
        parameters.append(
            SignatureParameter(
                name=argument.arg,
                kind="positional_or_keyword",
                annotation=_expression(argument.annotation),
                default=_expression(default),
            )
        )

    if args.vararg is not None:
        parameters.append(
            SignatureParameter(
                name=args.vararg.arg,
                kind="var_positional",
                annotation=_expression(args.vararg.annotation),
                default=None,
            )
        )

    for argument, default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        parameters.append(
            SignatureParameter(
                name=argument.arg,
                kind="keyword_only",
                annotation=_expression(argument.annotation),
                default=_expression(default),
            )
        )

    if args.kwarg is not None:
        parameters.append(
            SignatureParameter(
                name=args.kwarg.arg,
                kind="var_keyword",
                annotation=_expression(args.kwarg.annotation),
                default=None,
            )
        )

    is_async = isinstance(node, ast.AsyncFunctionDef)
    if is_method:
        kind: CallableKind = "async_method" if is_async else "method"
    else:
        kind = "async_function" if is_async else "function"
    return CallableSignature(
        kind=kind,
        parameters=tuple(parameters),
        return_annotation=_expression(node.returns),
        decorators=tuple(_expression(decorator) or "" for decorator in node.decorator_list),
    )
