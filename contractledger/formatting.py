from __future__ import annotations

import ast
import difflib
import io
import os
import stat
import tempfile
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .contracts import discover
from .format_policy import LineLengthPolicy, physical_line_width, resolve_line_length
from .model import Clause, SymbolContract

_IGNORED_TOKEN_TYPES = {
    tokenize.DEDENT,
    tokenize.ENDMARKER,
    tokenize.INDENT,
    tokenize.NEWLINE,
    tokenize.NL,
}


def _significant_tokens(expression: str) -> tuple[tokenize.TokenInfo, ...] | None:
    try:
        tokens = tokenize.generate_tokens(io.StringIO(expression).readline)
        return tuple(token for token in tokens if token.type not in _IGNORED_TOKEN_TYPES)
    except (IndentationError, tokenize.TokenError):
        return None


def _token_signature(tokens: Sequence[tokenize.TokenInfo]) -> tuple[tuple[int, str], ...]:
    return tuple((token.type, token.string) for token in tokens)


def _max_physical_width(text: str) -> int:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return max(physical_line_width(line) for line in normalized.split("\n"))


def _render_tokens(tokens: Sequence[tokenize.TokenInfo]) -> tuple[tokenize.TokenInfo, ...]:
    fstring_start = getattr(tokenize, "FSTRING_START", None)
    fstring_end = getattr(tokenize, "FSTRING_END", None)
    rendered: list[tokenize.TokenInfo] = []
    if fstring_start is None or fstring_end is None:
        rendered.extend(tokens)
    else:
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token.type != fstring_start:
                rendered.append(token)
                index += 1
                continue

            depth = 0
            end = token.end
            parts: list[str] = []
            while index < len(tokens):
                part = tokens[index]
                end = part.end
                if part.type == fstring_start:
                    depth += 1
                elif part.type == fstring_end:
                    depth -= 1
                parts.append(part.string)
                index += 1
                if depth == 0:
                    break
            if depth != 0:
                return tuple(tokens)
            rendered.append(
                tokenize.TokenInfo(tokenize.STRING, "".join(parts), token.start, end, token.line)
            )

    chunks: list[tokenize.TokenInfo] = []
    for token in rendered:
        if chunks and token.type != tokenize.COMMENT:
            previous = chunks[-1]
            if previous.type != tokenize.COMMENT and previous.end[0] == token.start[0]:
                gap = token.line[previous.end[1] : token.start[1]]
                if not gap:
                    chunks[-1] = tokenize.TokenInfo(
                        tokenize.STRING,
                        previous.string + token.string,
                        previous.start,
                        token.end,
                        previous.line,
                    )
                    continue
        chunks.append(token)
    return tuple(chunks)


def _render_expression_lines(
    tokens: Sequence[tokenize.TokenInfo],
    continuation_prefix: str,
    line_length: int,
) -> list[str] | None:
    lines: list[str] = []
    current = ""
    previous: tokenize.TokenInfo | None = None

    for token in _render_tokens(tokens):
        token_text = token.string
        separator = ""
        if current and previous is not None:
            if previous.end[0] == token.start[0]:
                separator = token.line[previous.end[1] : token.start[1]]
            else:
                separator = " "

        if token.type == tokenize.COMMENT:
            same_line = previous is not None and previous.end[0] == token.start[0]
            candidate = current + separator + token_text
            if not same_line or _max_physical_width(continuation_prefix + candidate) > line_length:
                if current:
                    lines.append(current)
                candidate = token_text
            if _max_physical_width(continuation_prefix + candidate) > line_length:
                return None
            lines.append(candidate)
            current = ""
            previous = token
            continue

        candidate = token_text if not current else current + separator + token_text
        if _max_physical_width(continuation_prefix + candidate) <= line_length:
            current = candidate
        elif current:
            if not separator:
                return None
            lines.append(current)
            current = token_text
            if _max_physical_width(continuation_prefix + current) > line_length:
                return None
        else:
            return None
        previous = token

    if current:
        lines.append(current)
    return lines


def wrap_contract_expression(
    expression: str,
    *,
    prefix: str,
    continuation_prefix: str,
    closing_prefix: str,
    line_length: int,
    newline: str = "\n",
) -> str | None:
    if type(line_length) is not int or line_length <= 0:
        raise ValueError("line_length must be a positive integer")
    if newline not in ("\n", "\r\n", "\r"):
        raise ValueError("newline must be LF, CRLF, or CR")
    if any(
        "\n" in value or "\r" in value for value in (prefix, continuation_prefix, closing_prefix)
    ):
        raise ValueError("formatting prefixes must each be a single line")

    try:
        original_ast = ast.parse(expression, mode="eval")
    except SyntaxError:
        return None
    tokens = _significant_tokens(expression)
    if not tokens:
        return None

    original_clause = prefix + expression
    if _max_physical_width(original_clause) <= line_length:
        return original_clause

    if (
        _max_physical_width(prefix + "(") > line_length
        or _max_physical_width(closing_prefix + ")") > line_length
    ):
        return None
    lines = _render_expression_lines(tokens, continuation_prefix, line_length)
    if lines is None:
        return None

    wrapped_expression = (
        "("
        + newline
        + newline.join(continuation_prefix + line for line in lines)
        + newline
        + closing_prefix
        + ")"
    )
    candidate_clause = prefix + wrapped_expression
    if _max_physical_width(candidate_clause) > line_length:
        return None

    try:
        candidate_ast = ast.parse(wrapped_expression, mode="eval")
        candidate_tokens = _significant_tokens(wrapped_expression)
    except SyntaxError:
        return None
    if candidate_tokens is None or len(candidate_tokens) < 2:
        return None
    if candidate_tokens[0].string != "(" or candidate_tokens[-1].string != ")":
        return None
    if _token_signature(candidate_tokens[1:-1]) != _token_signature(tokens):
        return None
    if ast.dump(candidate_ast, include_attributes=False) != ast.dump(
        original_ast, include_attributes=False
    ):
        return None
    return candidate_clause


@dataclass(frozen=True)
class FormatDiagnostic:
    level: str
    code: str
    message: str
    path: str
    line_length: int
    fixable: bool
    symbol: str | None = None
    clause_kind: str | None = None
    source_span: dict[str, int] | None = None
    actual_width: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "path": self.path,
            "file": self.path,
            "symbol": self.symbol,
            "clause_kind": self.clause_kind,
            "source_span": self.source_span,
            "actual_width": self.actual_width,
            "line_length": self.line_length,
            "fixable": self.fixable,
        }


@dataclass(frozen=True)
class FormatFilePlan:
    path: Path
    relative_path: str
    original_bytes: bytes
    candidate_bytes: bytes
    policy: LineLengthPolicy
    diagnostics: tuple[FormatDiagnostic, ...]

    @property
    def changed(self) -> bool:
        return self.original_bytes != self.candidate_bytes

    @property
    def blocking(self) -> bool:
        return any(diagnostic.level == "error" for diagnostic in self.diagnostics)

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.relative_path,
            "file": self.relative_path,
            "changed": self.changed,
            "line_length": self.policy.line_length,
            "line_length_source": self.policy.source,
            "line_length_verified": self.policy.verified,
            "line_length_mismatch": self.policy.mismatch,
            "diagnostics": [diagnostic.to_dict() for diagnostic in self.diagnostics],
        }

    def unified_diff(self) -> str:
        original = self.original_bytes.decode("utf-8").splitlines(keepends=True)
        candidate = self.candidate_bytes.decode("utf-8").splitlines(keepends=True)
        return "".join(
            difflib.unified_diff(
                original,
                candidate,
                fromfile=self.relative_path,
                tofile=f"{self.relative_path} (formatted)",
            )
        )


class FormatSourceChangedError(OSError):
    pass


def _expression_identity(expression: str) -> str:
    try:
        return ast.dump(ast.parse(expression, mode="eval"), include_attributes=False)
    except SyntaxError:
        return expression


def _symbol_identity(symbol: SymbolContract) -> tuple[object, ...]:
    signature = symbol.signature.to_dict() if symbol.signature is not None else None
    clauses = tuple(
        (clause.kind, _expression_identity(clause.expression)) for clause in symbol.clauses
    )
    return (
        symbol.symbol,
        symbol.path,
        symbol.qualname,
        symbol.kind,
        symbol.is_public,
        symbol.parameters,
        symbol.annotated_parameters,
        symbol.return_annotated,
        clauses,
        symbol.effects,
        signature,
        symbol.purity_facts,
        symbol.docstring_present,
    )


def _source_lines(source: str) -> list[str]:
    lines: list[str] = []
    start = 0
    index = 0
    while index < len(source):
        if source[index] not in "\r\n":
            index += 1
            continue
        end = index + 1
        if source[index] == "\r" and end < len(source) and source[end] == "\n":
            end += 1
        lines.append(source[start:end])
        start = end
        index = end
    if start < len(source):
        lines.append(source[start:])
    return lines


def _line_starts(source: str) -> list[int]:
    starts = [0]
    for line in _source_lines(source):
        starts.append(starts[-1] + len(line))
    return starts


def _source_newline(source: str) -> str:
    for index, character in enumerate(source):
        if character == "\r":
            return "\r\n" if source[index : index + 2] == "\r\n" else "\r"
        if character == "\n":
            return "\n"
    return "\n"


def _span_width(source_lines: Sequence[str], start_line: int, end_line: int) -> int:
    return max(physical_line_width(line) for line in source_lines[start_line - 1 : end_line])


def _candidate_discovery(
    relative_path: str,
    candidate_source: str,
    config: Config,
) -> tuple[SymbolContract, ...] | None:
    with tempfile.TemporaryDirectory(prefix="contractledger-format-") as temporary:
        root = Path(temporary)
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(candidate_source, encoding="utf-8")
        result = discover(root, path, config)
        if any(finding.level == "error" for finding in result.findings):
            return None
        return result.symbols


def _symbols_preserved(
    original: Sequence[SymbolContract], candidate: Sequence[SymbolContract]
) -> bool:
    return tuple(map(_symbol_identity, original)) == tuple(map(_symbol_identity, candidate))


@dataclass(frozen=True)
class _ClausePlan:
    replacement: tuple[int, int, str] | None = None
    diagnostic: FormatDiagnostic | None = None
    blocking: bool = False


def _clause_diagnostic(
    code: str,
    message: str,
    relative_path: str,
    line_length: int,
    symbol: SymbolContract,
    clause: Clause,
    actual_width: int | None = None,
) -> FormatDiagnostic:
    return FormatDiagnostic(
        "error",
        code,
        message,
        relative_path,
        line_length,
        False,
        symbol.symbol,
        clause.kind,
        clause.source_span.to_dict() if clause.source_span is not None else None,
        actual_width,
    )


def _plan_clause(
    source: str,
    source_lines: Sequence[str],
    starts: Sequence[int],
    symbol: SymbolContract,
    clause: Clause,
    relative_path: str,
    policy: LineLengthPolicy,
    newline: str,
) -> _ClausePlan:
    span = clause.source_span
    if span is None:
        width = max((physical_line_width(line) for line in clause.raw.splitlines()), default=0)
        if width <= policy.line_length:
            return _ClausePlan()
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "contract-unformattable",
                "Source mapping unavailable; refusing unsafe rewrite.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
                width,
            ),
            blocking=True,
        )

    if span.start_line < 1 or span.end_line > len(source_lines):
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "unsafe-format-rewrite",
                "The discovered source span is outside the current source file.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
            ),
            blocking=True,
        )

    actual_width = _span_width(source_lines, span.start_line, span.end_line)
    if actual_width <= policy.line_length:
        return _ClausePlan()

    start = starts[span.start_line - 1] + span.start_column
    end = starts[span.end_line - 1] + span.end_column
    if start < 0 or end < start or end > len(source):
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "unsafe-format-rewrite",
                "The discovered source span cannot be applied to the current file.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
                actual_width,
            ),
            blocking=True,
        )

    clause_text = source[start:end]
    colon = clause_text.find(":")
    if colon < 0 or clause.kind == "raises":
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "contract-unformattable",
                "This clause kind cannot be safely wrapped as a Python expression.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
                actual_width,
            ),
            blocking=True,
        )

    remainder = clause_text[colon + 1 :]
    whitespace_length = len(remainder) - len(remainder.lstrip(" \t"))
    clause_prefix = clause_text[: colon + 1] + remainder[:whitespace_length]
    expression = remainder[whitespace_length:]
    source_line = source_lines[span.start_line - 1].rstrip("\r\n")
    source_before_span = source_line[: span.start_column]
    line_indent = source_line[: len(source_line) - len(source_line.lstrip(" \t"))]
    candidate = wrap_contract_expression(
        expression,
        prefix=source_before_span + clause_prefix,
        continuation_prefix=line_indent + "    ",
        closing_prefix=line_indent,
        line_length=policy.line_length,
        newline=newline,
    )
    if candidate is None or not candidate.startswith(source_before_span):
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "contract-unformattable",
                "No token-preserving wrapping fits the effective physical line limit.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
                actual_width,
            ),
            blocking=True,
        )

    replacement = candidate[len(source_before_span) :]
    if replacement == clause_text:
        return _ClausePlan(
            diagnostic=_clause_diagnostic(
                "contract-unformattable",
                "The overlong physical line is outside the expression's safe rewrite span.",
                relative_path,
                policy.line_length,
                symbol,
                clause,
                actual_width,
            ),
            blocking=True,
        )
    return _ClausePlan(
        replacement=(start, end, replacement),
        diagnostic=FormatDiagnostic(
            "warning",
            "contract-line-too-long",
            f"Contract clause exceeds the effective line limit {policy.line_length}.",
            relative_path,
            policy.line_length,
            True,
            symbol.symbol,
            clause.kind,
            span.to_dict(),
            actual_width,
        ),
    )


def _validate_candidate_source(
    path: Path,
    relative_path: str,
    candidate_source: str,
    original_symbols: Sequence[SymbolContract],
    config: Config,
    policy: LineLengthPolicy,
) -> tuple[FormatDiagnostic, ...]:
    try:
        ast.parse(candidate_source, filename=str(path))
    except SyntaxError as exc:
        return (
            FormatDiagnostic(
                "error",
                "unsafe-format-rewrite",
                f"Reformatted source does not parse: {exc.msg}",
                relative_path,
                policy.line_length,
                False,
            ),
        )

    candidate_symbols = _candidate_discovery(relative_path, candidate_source, config)
    if candidate_symbols is None or not _symbols_preserved(original_symbols, candidate_symbols):
        return (
            FormatDiagnostic(
                "error",
                "unsafe-format-rewrite",
                "Reparsing changed contract identity or declaration metadata; "
                "no source changes were prepared.",
                relative_path,
                policy.line_length,
                False,
            ),
        )

    candidate_lines = _source_lines(candidate_source)
    for symbol in candidate_symbols:
        for clause in symbol.clauses:
            span = clause.source_span
            if (
                span is not None
                and _span_width(candidate_lines, span.start_line, span.end_line)
                > policy.line_length
            ):
                width = _span_width(candidate_lines, span.start_line, span.end_line)
                return (
                    _clause_diagnostic(
                        "contract-unformattable",
                        "A wrapped clause still exceeds the effective physical line limit.",
                        relative_path,
                        policy.line_length,
                        symbol,
                        clause,
                        width,
                    ),
                )
    return ()


def plan_format_file(
    root: Path,
    source_path: Path,
    symbols: Sequence[SymbolContract],
    config: Config,
    *,
    line_length_override: int | None = None,
    ruff_config_override: Path | None = None,
) -> FormatFilePlan:
    root = root.resolve()
    path = source_path if source_path.is_absolute() else root / source_path
    path = path.parent.resolve() / path.name
    relative_path = path.relative_to(root).as_posix()
    original_bytes = path.read_bytes()
    source = original_bytes.decode("utf-8")
    policy = resolve_line_length(
        root,
        path,
        config,
        line_length_override=line_length_override,
        ruff_config_override=ruff_config_override,
    )
    diagnostics: list[FormatDiagnostic] = []

    if path.is_symlink():
        diagnostics.append(
            FormatDiagnostic(
                "error",
                "format-symlink-unsupported",
                "Refusing to format a symbolic-link source file.",
                relative_path,
                policy.line_length,
                False,
            )
        )
        return FormatFilePlan(
            path, relative_path, original_bytes, original_bytes, policy, tuple(diagnostics)
        )

    for message in policy.diagnostics:
        unresolved = not policy.verified
        diagnostics.append(
            FormatDiagnostic(
                "error" if unresolved and config.format_strict else "warning",
                "format-policy-unresolved" if unresolved else "format-policy-mismatch",
                message,
                relative_path,
                policy.line_length,
                False,
            )
        )
    if not policy.verified and config.format_strict:
        return FormatFilePlan(
            path, relative_path, original_bytes, original_bytes, policy, tuple(diagnostics)
        )

    source_lines = _source_lines(source)
    starts = _line_starts(source)
    replacements: list[tuple[int, int, str]] = []
    blocking_diagnostic = False
    newline = _source_newline(source)
    for symbol in symbols:
        for clause in symbol.clauses:
            clause_plan = _plan_clause(
                source,
                source_lines,
                starts,
                symbol,
                clause,
                relative_path,
                policy,
                newline,
            )
            if clause_plan.diagnostic is not None:
                diagnostics.append(clause_plan.diagnostic)
            if clause_plan.replacement is not None:
                replacements.append(clause_plan.replacement)
            blocking_diagnostic = blocking_diagnostic or clause_plan.blocking
        if symbol.effects_span is not None:
            effects_width = _span_width(
                source_lines, symbol.effects_span.start_line, symbol.effects_span.end_line
            )
            if effects_width > policy.line_length:
                diagnostics.append(
                    FormatDiagnostic(
                        "error",
                        "contract-unformattable",
                        "Effects metadata exceeds the effective physical line limit "
                        "and cannot be rewritten safely.",
                        relative_path,
                        policy.line_length,
                        False,
                        symbol.symbol,
                        "Effects",
                        symbol.effects_span.to_dict(),
                        effects_width,
                    )
                )
                blocking_diagnostic = True

    candidate_source = source
    if replacements and not blocking_diagnostic:
        ordered = sorted(replacements, key=lambda replacement: replacement[0])
        if any(left[1] > right[0] for left, right in zip(ordered, ordered[1:], strict=False)):
            diagnostics.append(
                FormatDiagnostic(
                    "error",
                    "unsafe-format-rewrite",
                    "Discovered clause spans overlap; no source changes were prepared.",
                    relative_path,
                    policy.line_length,
                    False,
                )
            )
            blocking_diagnostic = True
        else:
            for start, end, replacement in reversed(ordered):
                candidate_source = candidate_source[:start] + replacement + candidate_source[end:]
            diagnostics.extend(
                _validate_candidate_source(
                    path, relative_path, candidate_source, symbols, config, policy
                )
            )
            blocking_diagnostic = any(diagnostic.level == "error" for diagnostic in diagnostics)

    if blocking_diagnostic:
        candidate_source = source
    return FormatFilePlan(
        path,
        relative_path,
        original_bytes,
        candidate_source.encode("utf-8"),
        policy,
        tuple(diagnostics),
    )


def write_format_file(plan: FormatFilePlan) -> None:
    if not plan.changed:
        return
    if plan.blocking:
        raise ValueError("cannot write a format plan with blocking diagnostics")
    if plan.path.is_symlink() or plan.path.read_bytes() != plan.original_bytes:
        raise FormatSourceChangedError(f"Source changed during formatting: {plan.relative_path}")

    mode = stat.S_IMODE(plan.path.stat().st_mode)
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{plan.path.name}.", dir=plan.path.parent
    )
    try:
        with os.fdopen(file_descriptor, "wb") as stream:
            stream.write(plan.candidate_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary_name, mode)
        if plan.path.is_symlink() or plan.path.read_bytes() != plan.original_bytes:
            raise FormatSourceChangedError(
                f"Source changed during formatting: {plan.relative_path}"
            )
        os.replace(temporary_name, plan.path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
