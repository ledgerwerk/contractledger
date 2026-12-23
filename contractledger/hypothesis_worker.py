from __future__ import annotations

import ast
import builtins
import contextlib
import importlib
import importlib.metadata
import inspect
import json
import math
import operator
import os
import sys
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from enum import Enum
from pathlib import Path
from typing import Any, cast

from . import hypothesis_backend


class UnsupportedConstruct(Exception):
    pass


class ContractViolation(AssertionError):
    def __init__(self, code: str, error_type: str | None = None):
        super().__init__(code)
        self.code = code
        self.error_type = error_type


class ContractEvaluationError(Exception):
    def __init__(self, error_type: str):
        self.error_type = error_type


_SAFE_CALLS: dict[str, Callable[..., Any]] = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "bytes": bytes,
    "dict": dict,
    "divmod": divmod,
    "enumerate": enumerate,
    "float": float,
    "frozenset": frozenset,
    "int": int,
    "isinstance": isinstance,
    "issubclass": issubclass,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "pow": pow,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "type": type,
}
_BINARY_OPERATORS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: lambda left, right: left / right,
    ast.FloorDiv: lambda left, right: left // right,
    ast.Mod: operator.mod,
    ast.Pow: lambda left, right: left**right,
    ast.BitAnd: lambda left, right: left & right,
    ast.BitOr: lambda left, right: left | right,
    ast.BitXor: lambda left, right: left ^ right,
}
_UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[Any], Any]] = {
    ast.Not: operator.not_,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Invert: operator.invert,
}
_COMPARISONS: dict[type[ast.cmpop], Callable[[Any, Any], Any]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda left, right: left in right,
    ast.NotIn: lambda left, right: left not in right,
}


def _dotted_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else None
    return None


def _is_immutable(value: Any) -> bool:
    if value is None or type(value) in (bool, int, float, str, bytes):
        return True
    if type(value) is tuple:
        return all(_is_immutable(item) for item in cast(tuple[Any, ...], value))
    if type(value) is frozenset:
        return all(_is_immutable(item) for item in cast(frozenset[Any], value))
    return False


def _safe_value(value: Any, name: str = "", depth: int = 0) -> Any:
    if any(secret in name.lower() for secret in ("password", "secret", "token", "credential")):
        return "<redacted>"
    if value is None or type(value) in (bool, int, float, str):
        return value
    if depth >= 5:
        return {"type": type(value).__qualname__}
    if isinstance(value, (list, tuple)):
        items = cast(Sequence[Any], value)
        return [_safe_value(item, depth=depth + 1) for item in items[:20]]
    if isinstance(value, Mapping):
        entries: list[tuple[Any, Any]] = list(cast(Mapping[Any, Any], value).items())[:20]
        return {str(key): _safe_value(item, str(key), depth + 1) for key, item in entries}
    fields = getattr(cast(Any, type(value)), "model_fields", None)
    if isinstance(fields, dict):
        model_fields = cast(dict[str, Any], fields)
        return {
            field_name: _safe_value(getattr(value, field_name), field_name, depth + 1)
            for field_name in model_fields
        }
    if isinstance(value, Enum):
        return {"type": type(value).__qualname__, "name": value.name}
    return {"type": f"{type(value).__module__}.{type(value).__qualname__}"}


def _strategy_for(  # noqa: C901
    annotation: Any,
    target: str,
    parameter: str,
    st: Any,
    counters: dict[str, int],
    base_model: type[Any],
) -> Any:
    registered = hypothesis_backend.registered_target_strategy(target, parameter)
    if registered is not None:
        return registered
    registered = hypothesis_backend.registered_type_strategy(annotation)
    if registered is not None:
        return registered
    if annotation is Any or annotation is typing.Any:
        raise UnsupportedConstruct(
            f"No strategy is registered for untyped parameter {parameter!r}."
        )
    if annotation is bool:
        return st.booleans()
    if annotation is int:
        return st.integers(min_value=-10_000, max_value=10_000)
    if annotation is float:
        return st.floats(allow_nan=False, allow_infinity=False, min_value=-1e100, max_value=1e100)
    if annotation is str:
        return st.text(max_size=100)
    if annotation is bytes:
        return st.binary(max_size=100)
    if annotation is type(None):
        return st.none()
    origin = typing.get_origin(annotation)
    arguments = typing.get_args(annotation)
    if origin is typing.Annotated:
        return _strategy_for(arguments[0], target, parameter, st, counters, base_model)
    if origin is typing.Literal:
        return st.sampled_from(arguments)
    if origin in (typing.Union, types.UnionType):
        return st.one_of(
            *(
                _strategy_for(item, target, parameter, st, counters, base_model)
                for item in arguments
            )
        )
    if origin is list or annotation is list:
        item_type = arguments[0] if arguments else Any
        return st.lists(
            _strategy_for(item_type, target, parameter, st, counters, base_model), max_size=5
        )
    if origin is set or annotation is set:
        item_type = arguments[0] if arguments else Any
        return st.sets(
            _strategy_for(item_type, target, parameter, st, counters, base_model), max_size=5
        )
    if origin is frozenset or annotation is frozenset:
        item_type = arguments[0] if arguments else Any
        return st.frozensets(
            _strategy_for(item_type, target, parameter, st, counters, base_model), max_size=5
        )
    if origin is tuple or annotation is tuple:
        if not arguments:
            raise UnsupportedConstruct(f"Tuple parameter {parameter!r} needs annotated item types.")
        if len(arguments) == 2 and arguments[1] is Ellipsis:
            item_strategy = _strategy_for(arguments[0], target, parameter, st, counters, base_model)
            return st.lists(item_strategy, max_size=5).map(tuple)
        return st.tuples(
            *(
                _strategy_for(item, target, parameter, st, counters, base_model)
                for item in arguments
            )
        )
    if origin is dict or annotation is dict:
        if len(arguments) != 2:
            raise UnsupportedConstruct(
                f"Dictionary parameter {parameter!r} needs annotated key and value types."
            )
        return st.dictionaries(
            _strategy_for(arguments[0], target, parameter, st, counters, base_model),
            _strategy_for(arguments[1], target, parameter, st, counters, base_model),
            max_size=5,
        )
    if origin in (Sequence, typing.Sequence):
        item_type = arguments[0] if arguments else Any
        return st.lists(
            _strategy_for(item_type, target, parameter, st, counters, base_model), max_size=5
        )
    if isinstance(annotation, type):
        annotation_type = cast(type[Any], annotation)
        if issubclass(annotation_type, Enum):
            return st.sampled_from(list(annotation_type))
        if issubclass(annotation_type, base_model):
            fields = getattr(cast(Any, annotation_type), "model_fields", None)
            if not isinstance(fields, dict) or not fields:
                raise UnsupportedConstruct(
                    f"Pydantic model {annotation_type.__qualname__} has no supported fields."
                )
            model_fields = cast(dict[str, Any], fields)

            @st.composite
            def model_values(draw: Any) -> Any:
                values: dict[str, Any] = {}
                for field_name, field in model_fields.items():
                    field_strategy = _strategy_for(
                        field.annotation,
                        target,
                        f"{parameter}.{field_name}",
                        st,
                        counters,
                        base_model,
                    )
                    if not field.is_required() and field.default is not getattr(
                        __import__("pydantic"), "PydanticUndefined", object()
                    ):
                        field_strategy = st.one_of(st.just(field.default), field_strategy)
                    values[field.alias or field_name] = draw(field_strategy)
                try:
                    return annotation_type(**values)
                except __import__("pydantic").ValidationError:
                    counters["rejected_candidates"] += 1
                    from hypothesis import assume

                    assume(False)

            return model_values()
    raise UnsupportedConstruct(
        f"No built-in strategy supports annotation {annotation!r} for {parameter!r}."
    )


def _evaluate(  # noqa: C901
    node: ast.expr, environment: dict[str, Any], base_model: type[Any]
) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in environment:
            raise UnsupportedConstruct(
                f"Contract name {node.id!r} is not available to the concrete evaluator."
            )
        return environment[node.id]
    if isinstance(node, ast.Attribute):
        value = _evaluate(node.value, environment, base_model)
        fields = getattr(cast(Any, type(value)), "model_fields", {})
        if isinstance(value, base_model) and node.attr in fields:
            return getattr(value, node.attr)
        raise UnsupportedConstruct(
            f"Attribute access {node.attr!r} is not a supported contract operation."
        )
    if isinstance(node, ast.Subscript):
        value = _evaluate(node.value, environment, base_model)
        index = _evaluate(node.slice, environment, base_model)
        return value[index]
    if isinstance(node, ast.Slice):
        return slice(
            _evaluate(node.lower, environment, base_model) if node.lower is not None else None,
            _evaluate(node.upper, environment, base_model) if node.upper is not None else None,
            _evaluate(node.step, environment, base_model) if node.step is not None else None,
        )
    if isinstance(node, ast.BinOp):
        implementation = _BINARY_OPERATORS.get(type(node.op))
        if implementation is not None:
            return implementation(
                _evaluate(node.left, environment, base_model),
                _evaluate(node.right, environment, base_model),
            )
    if isinstance(node, ast.UnaryOp):
        implementation = _UNARY_OPERATORS.get(type(node.op))
        if implementation is not None:
            return implementation(_evaluate(node.operand, environment, base_model))
    if isinstance(node, ast.BoolOp):
        result: Any = _evaluate(node.values[0], environment, base_model)
        for value in node.values[1:]:
            if isinstance(node.op, ast.And) and not result:
                return result
            if isinstance(node.op, ast.Or) and result:
                return result
            result = _evaluate(value, environment, base_model)
        return result
    if isinstance(node, ast.Compare):
        left = _evaluate(node.left, environment, base_model)
        for operation, comparator in zip(node.ops, node.comparators, strict=True):
            right = _evaluate(comparator, environment, base_model)
            implementation = _COMPARISONS.get(type(operation))
            if implementation is None:
                raise UnsupportedConstruct(f"Comparison {type(operation).__name__} is unsupported.")
            if not implementation(left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        test = _evaluate(node.test, environment, base_model)
        return _evaluate(node.body if test else node.orelse, environment, base_model)
    if isinstance(node, ast.Tuple):
        return tuple(_evaluate(item, environment, base_model) for item in node.elts)
    if isinstance(node, ast.List):
        return [_evaluate(item, environment, base_model) for item in node.elts]
    if isinstance(node, ast.Set):
        return {_evaluate(item, environment, base_model) for item in node.elts}
    if isinstance(node, ast.Dict):
        dict_result: dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values, strict=True):
            if key_node is None:
                raise UnsupportedConstruct("Dictionary unpacking is not supported.")
            key = _evaluate(key_node, environment, base_model)
            dict_result[key] = _evaluate(value_node, environment, base_model)
        return dict_result
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _SAFE_CALLS
    ):
        function = _SAFE_CALLS[node.func.id]
        arguments = [_evaluate(item, environment, base_model) for item in node.args]
        keywords: dict[str, Any] = {}
        for item in node.keywords:
            if item.arg is None:
                raise UnsupportedConstruct("Keyword argument unpacking is not supported.")
            keywords[item.arg] = _evaluate(item.value, environment, base_model)
        return function(*arguments, **keywords)
    raise UnsupportedConstruct(
        f"Contract expression operation {type(node).__name__} is unsupported."
    )


def _evaluate_expression(
    expression: str, environment: dict[str, Any], base_model: type[Any]
) -> Any:
    try:
        tree = ast.parse(expression, mode="eval")
        return _evaluate(tree.body, environment, base_model)
    except UnsupportedConstruct:
        raise
    except Exception as exc:
        raise ContractEvaluationError(type(exc).__name__) from exc


def _safe_math_call(
    name: str | None, function: Any, parameter_names: set[str], nodes: list[ast.AST]
) -> bool:
    if name is None or name.count(".") != 1:
        return False
    module_name, attribute_name = name.split(".")
    if module_name != "math" or module_name in parameter_names:
        return False
    if any(
        isinstance(node, ast.Name) and node.id == module_name and isinstance(node.ctx, ast.Store)
        for node in nodes
    ):
        return False
    return function.__globals__.get(module_name) is math and callable(
        getattr(math, attribute_name, None)
    )


def _target_unsupported(function: Any, parameter_names: set[str]) -> str | None:
    try:
        tree = ast.parse(inspect.getsource(function))
    except (OSError, TypeError, IndentationError, SyntaxError):
        return "Target source is unavailable for side-effect capability assessment."
    definition = next(
        (node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))),
        None,
    )
    if definition is None:
        return "Target source does not contain a function definition."
    body = ast.Module(body=definition.body, type_ignores=[])
    allowed_calls = set(_SAFE_CALLS) | {
        "AssertionError",
        "IndexError",
        "KeyError",
        "TypeError",
        "ValueError",
        "ZeroDivisionError",
    }
    nodes = list(ast.walk(body))
    for node in nodes:
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            return "Target reads or writes state outside its call frame."
        if isinstance(node, ast.Call):
            name = _dotted_name(node.func)
            if name not in allowed_calls and not _safe_math_call(
                name, function, parameter_names, nodes
            ):
                validation_error = function.__globals__.get("ValidationError")
                is_validation_error_factory = (
                    name == "ValidationError.from_exception_data"
                    and getattr(validation_error, "__module__", "").startswith("pydantic_core")
                )
                if not is_validation_error_factory:
                    return f"Call to {name or 'dynamic expression'} is not classified as pure."
        targets: list[ast.expr] = []
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            targets.extend(node.targets if isinstance(node, ast.Assign) else [node.target])
        elif isinstance(node, (ast.AugAssign, ast.Delete)):
            targets.extend(node.targets if isinstance(node, ast.Delete) else [node.target])
        if any(isinstance(target, (ast.Attribute, ast.Subscript)) for target in targets):
            return "Target mutates an attribute or subscripted value."
    local_names = set(parameter_names)
    for node in nodes:
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            local_names.add(node.id)
    for node in nodes:
        if not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
            continue
        if node.id in local_names or hasattr(builtins, node.id):
            continue
        value = function.__globals__.get(node.id)
        if type(value) in (bool, int, float, str, bytes, type(None)) or value is math:
            continue
        if isinstance(value, type):
            value_type = cast(type[Any], value)
            if issubclass(value_type, BaseException) or hasattr(value_type, "model_fields"):
                continue
        return f"Access to mutable or unresolved module state {node.id!r} is unsupported."
    return None


def _import_target(payload: dict[str, Any]) -> Any:
    root = Path(payload["root"])
    sys.path.insert(0, str(root))
    relative = Path(payload["source_path"]).with_suffix("")
    parts = list(relative.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    module_name = ".".join(parts)
    if not module_name:
        raise UnsupportedConstruct(
            "A package initializer target cannot be imported by module name."
        )
    module = importlib.import_module(module_name)
    target: Any = module
    for part in payload["qualname"].split("."):
        if part == "<locals>":
            raise UnsupportedConstruct(
                "Nested local functions cannot be imported as verification targets."
            )
        target = getattr(target, part)
    return target


def _resolve_exception(expression: str, function: Any) -> type[BaseException] | None:
    value: Any = function.__globals__.get(expression.split(".", 1)[0])
    if value is None:
        value = getattr(builtins, expression.split(".", 1)[0], None)
    for part in expression.split(".")[1:]:
        value = getattr(value, part, None)
    if isinstance(value, type) and issubclass(value, BaseException):
        return value
    return None


def _model_base() -> type[Any]:
    try:
        from pydantic import BaseModel
    except ImportError:

        class NoPydanticBase:
            pass

        return NoPydanticBase
    return BaseModel


def _reproduction(parameters: list[inspect.Parameter], values: tuple[Any, ...]) -> dict[str, Any]:
    positional: list[Any] = []
    keywords: dict[str, Any] = {}
    for parameter, value in zip(parameters, values, strict=True):
        safe = _safe_value(value, parameter.name)
        if parameter.kind == inspect.Parameter.POSITIONAL_ONLY:
            positional.append(safe)
        else:
            keywords[parameter.name] = safe
    return {"args": positional, "kwargs": keywords}


def _make_property_check(
    parameters: list[inspect.Parameter],
    function: Any,
    preconditions: list[dict[str, Any]],
    snapshot_names: tuple[str, ...],
    expression: ast.expr,
    environment_types: dict[str, Any],
    declared_exceptions: tuple[type[BaseException], ...],
    base_model: type[Any],
    assume: Any,
) -> tuple[Any, dict[str, Any]]:
    state: dict[str, Any] = {
        "valid_examples": 0,
        "precondition_rejections": 0,
        "declared_exception_count": 0,
        "last_reproduction": None,
    }

    def property_check(values: tuple[Any, ...]) -> None:
        state["last_reproduction"] = _reproduction(parameters, values)
        environment = dict(environment_types)
        environment.update(
            dict(zip((parameter.name for parameter in parameters), values, strict=True))
        )
        environment.update(
            {
                name: value
                for name, value in function.__globals__.items()
                if isinstance(value, type)
                and (issubclass(value, BaseException) or issubclass(value, base_model))
            }
        )
        for precondition in preconditions:
            if not _evaluate_expression(precondition["expression"], environment, base_model):
                state["precondition_rejections"] += 1
                assume(False)
        old_values: dict[str, Any] = {}
        for name in snapshot_names:
            value = environment[name]
            if not _is_immutable(value):
                raise UnsupportedConstruct(
                    f"Old-state snapshot of mutable parameter {name!r} is unsupported."
                )
            old_values[name] = value
        try:
            with open(os.devnull, "w", encoding="utf-8") as sink, contextlib.redirect_stdout(sink):
                result = function(
                    *[
                        value
                        for parameter, value in zip(parameters, values, strict=True)
                        if parameter.kind == inspect.Parameter.POSITIONAL_ONLY
                    ],
                    **{
                        parameter.name: value
                        for parameter, value in zip(parameters, values, strict=True)
                        if parameter.kind != inspect.Parameter.POSITIONAL_ONLY
                    },
                )
        except Exception as exc:
            if any(isinstance(exc, expected) for expected in declared_exceptions):
                state["declared_exception_count"] += 1
                assume(False)
            state["valid_examples"] += 1
            raise ContractViolation("target_exception", type(exc).__name__) from exc
        state["valid_examples"] += 1
        post_environment = dict(environment)
        post_environment.update(old_values)
        post_environment["__return__"] = result
        try:
            holds = _evaluate(expression, post_environment, base_model)
        except UnsupportedConstruct:
            raise
        except Exception as exc:
            raise ContractEvaluationError(type(exc).__name__) from exc
        if not holds:
            raise ContractViolation("postcondition_false")

    return property_check, state


def _verify_payload(  # noqa: C901
    payload: dict[str, Any],
) -> dict[str, Any]:
    from hypothesis import Verbosity, assume, given, settings
    from hypothesis import strategies as st
    from hypothesis.errors import FailedHealthCheck, Unsatisfiable

    for module_name in payload["strategy_modules"]:
        importlib.import_module(module_name)
    function = _import_target(payload)
    if inspect.iscoroutinefunction(function):
        raise UnsupportedConstruct("Async targets require a dedicated async harness.")
    signature = inspect.signature(function)
    parameters = list(signature.parameters.values())
    if any(
        parameter.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
        for parameter in parameters
    ):
        raise UnsupportedConstruct("Variadic target signatures are unsupported.")
    hints = typing.get_type_hints(function, globalns=function.__globals__)
    parameter_names = {parameter.name for parameter in parameters}
    side_effect_reason = _target_unsupported(function, parameter_names)
    if side_effect_reason:
        raise UnsupportedConstruct(side_effect_reason)
    base_model = _model_base()
    counters = {"rejected_candidates": 0}
    parameter_strategies: list[Any] = []
    for parameter in parameters:
        annotation = hints.get(parameter.name, parameter.annotation)
        if annotation is inspect.Parameter.empty:
            if parameter.default is inspect.Parameter.empty:
                raise UnsupportedConstruct(
                    f"Required parameter {parameter.name!r} has no type annotation."
                )
            strategy = st.just(parameter.default)
        else:
            strategy = _strategy_for(
                annotation,
                payload["target"],
                parameter.name,
                st,
                counters,
                base_model,
            )
            if parameter.default is not inspect.Parameter.empty:
                strategy = st.one_of(st.just(parameter.default), strategy)
        parameter_strategies.append(strategy)
    argument_strategy = st.tuples(*parameter_strategies)
    environment_types = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "bytes": bytes,
        "dict": dict,
        "float": float,
        "int": int,
        "len": len,
        "list": list,
        "max": max,
        "min": min,
        "set": set,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "type": type,
        "isinstance": isinstance,
    }
    preconditions = payload["preconditions"]
    declared_exceptions = [
        exception_type
        for condition in payload["conditions"]
        for exception_type in [_resolve_exception(condition["expression"], function)]
        if condition["kind"] == "raises" and exception_type is not None
    ]
    results: list[dict[str, Any]] = []
    for condition in payload["conditions"]:
        counters["rejected_candidates"] = 0
        if condition["kind"] == "raises":
            results.append(
                {
                    "id": condition["id"],
                    "status": "unsupported",
                    "diagnostic_code": "raises_semantics_unsupported",
                    "message": (
                        "Declared exception conditions are retained but are not independently "
                        "established by this backend."
                    ),
                    "valid_examples": 0,
                }
            )
            continue
        if condition["kind"] == "inv":
            results.append(
                {
                    "id": condition["id"],
                    "status": "unsupported",
                    "diagnostic_code": "class_invariant_unsupported",
                    "message": (
                        "Class invariants require a class construction and mutation harness."
                    ),
                    "valid_examples": 0,
                }
            )
            continue
        if condition["kind"] != "post" and not condition["kind"].startswith("post["):
            results.append(
                {
                    "id": condition["id"],
                    "status": "unsupported",
                    "diagnostic_code": "unsupported_condition_kind",
                    "message": f"Condition kind {condition['kind']!r} is unsupported.",
                    "valid_examples": 0,
                }
            )
            continue
        snapshot_names: tuple[str, ...] = ()
        if condition["kind"].startswith("post["):
            snapshot_names = tuple(
                name.strip() for name in condition["kind"][5:-1].split(",") if name.strip()
            )
            unknown = set(snapshot_names) - parameter_names
            if unknown:
                results.append(
                    {
                        "id": condition["id"],
                        "status": "unsupported",
                        "diagnostic_code": "unknown_snapshot_parameter",
                        "message": f"Unknown old-state parameter(s): {', '.join(sorted(unknown))}.",
                        "valid_examples": 0,
                    }
                )
                continue
        try:
            expression = ast.parse(condition["expression"], mode="eval").body
            for precondition in preconditions:
                ast.parse(precondition["expression"], mode="eval")
        except (SyntaxError, TypeError):
            results.append(
                {
                    "id": condition["id"],
                    "status": "engine_error",
                    "diagnostic_code": "contract_expression_error",
                    "message": "Contract expression could not be parsed by the concrete evaluator.",
                    "valid_examples": 0,
                }
            )
            continue

        property_check, check_state = _make_property_check(
            parameters,
            function,
            preconditions,
            snapshot_names,
            expression,
            environment_types,
            tuple(declared_exceptions),
            base_model,
            assume,
        )
        test = settings(
            max_examples=payload["max_examples"],
            deadline=None,
            verbosity=Verbosity.quiet,
        )(given(argument_strategy)(property_check))
        rejected_before = counters["rejected_candidates"]
        try:
            test()
        except ContractViolation as exc:
            results.append(
                {
                    "id": condition["id"],
                    "status": "counterexample",
                    "diagnostic_code": exc.code,
                    "error_type": exc.error_type,
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                    "declared_exceptions": check_state["declared_exception_count"],
                    "reproduction": check_state["last_reproduction"],
                }
            )
        except UnsupportedConstruct as exc:
            results.append(
                {
                    "id": condition["id"],
                    "status": "unsupported",
                    "diagnostic_code": "unsupported_contract_semantics",
                    "message": str(exc),
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                }
            )
        except ContractEvaluationError as exc:
            results.append(
                {
                    "id": condition["id"],
                    "status": "engine_error",
                    "diagnostic_code": "contract_expression_error",
                    "error_type": exc.error_type,
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                }
            )
        except (FailedHealthCheck, Unsatisfiable):
            status = (
                "tested"
                if check_state["valid_examples"] >= payload["min_valid_examples"]
                else "inconclusive"
            )
            results.append(
                {
                    "id": condition["id"],
                    "status": status,
                    "diagnostic_code": (
                        "health_check" if status == "inconclusive" else "examples_completed"
                    ),
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                    "declared_exceptions": check_state["declared_exception_count"],
                }
            )
        except Exception as exc:
            results.append(
                {
                    "id": condition["id"],
                    "status": "engine_error",
                    "diagnostic_code": "hypothesis_harness_error",
                    "error_type": type(exc).__name__,
                    "message": str(exc)[:1000],
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                }
            )
        else:
            status = (
                "tested"
                if check_state["valid_examples"] >= payload["min_valid_examples"]
                else "inconclusive"
            )
            results.append(
                {
                    "id": condition["id"],
                    "status": status,
                    "diagnostic_code": (
                        "examples_completed"
                        if status == "tested"
                        else "insufficient_valid_examples"
                    ),
                    "valid_examples": check_state["valid_examples"],
                    "rejected_candidates": counters["rejected_candidates"] - rejected_before,
                    "precondition_rejections": check_state["precondition_rejections"],
                    "declared_exceptions": check_state["declared_exception_count"],
                }
            )
    return {
        "ok": True,
        "version": importlib.metadata.version("hypothesis"),
        "conditions": results,
    }


def main() -> None:
    payload = json.loads(sys.stdin.read())
    output = sys.__stdout__
    with open(os.devnull, "w", encoding="utf-8") as sink, contextlib.redirect_stdout(sink):
        try:
            result = _verify_payload(payload)
        except UnsupportedConstruct as exc:
            result = {
                "ok": True,
                "version": importlib.metadata.version("hypothesis"),
                "conditions": [
                    {
                        "id": condition["id"],
                        "status": "unsupported",
                        "diagnostic_code": "unsupported_target",
                        "message": str(exc),
                        "valid_examples": 0,
                    }
                    for condition in payload["conditions"]
                ],
            }
        except Exception as exc:
            result = {
                "ok": False,
                "version": importlib.metadata.version("hypothesis"),
                "error_type": type(exc).__name__,
                "message": str(exc)[:1000],
                "conditions": [
                    {
                        "id": condition["id"],
                        "status": "engine_error",
                        "diagnostic_code": "worker_error",
                        "error_type": type(exc).__name__,
                        "message": str(exc)[:1000],
                        "valid_examples": 0,
                    }
                    for condition in payload["conditions"]
                ],
            }
    print(json.dumps(result, sort_keys=True), file=output, flush=True)


if __name__ == "__main__":
    main()
