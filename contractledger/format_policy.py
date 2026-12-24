from __future__ import annotations

import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .config import Config


@dataclass(frozen=True)
class RuffLineLengths:
    line_length: int
    max_line_length: int | None


@dataclass(frozen=True)
class LineLengthPolicy:
    line_length: int
    source: str
    verified: bool
    ruff_line_length: int | None = None
    e501_line_length: int | None = None
    mismatch: bool = False
    diagnostics: tuple[str, ...] = ()


def physical_line_width(line: str) -> int:
    width = 0
    for character in line.rstrip("\r\n"):
        if character == "\t":
            width += 8 - width % 8
        elif unicodedata.combining(character):
            continue
        elif unicodedata.east_asian_width(character) in ("F", "W"):
            width += 2
        else:
            width += 1
    return width


def parse_ruff_settings(output: str) -> RuffLineLengths:
    values: dict[str, str] = {}
    for line in output.splitlines():
        match = re.fullmatch(r"\s*([a-z0-9_.]+)\s*=\s*(\d+|None)\s*", line)
        if match is not None:
            values[match.group(1)] = match.group(2)

    raw_line_length = values.get("linter.line_length")
    raw_max_line_length = values.get("linter.pycodestyle.max_line_length")
    if raw_line_length is None or raw_max_line_length is None:
        raise ValueError(
            "Ruff --show-settings output did not include linter.line_length and "
            "linter.pycodestyle.max_line_length"
        )
    line_length = int(raw_line_length)
    max_line_length = None if raw_max_line_length == "None" else int(raw_max_line_length)
    if line_length <= 0 or (max_line_length is not None and max_line_length <= 0):
        raise ValueError("Ruff reported a non-positive line-length setting")
    return RuffLineLengths(line_length, max_line_length)


def _ruff_settings(path: Path, root: Path, config_path: Path | None) -> RuffLineLengths:
    executable = shutil.which("ruff")
    if executable is None:
        raise ValueError("Ruff is not installed")

    command = [executable, "check", "--show-settings"]
    if config_path is not None:
        command.extend(("--config", str(config_path)))
    command.append(str(path))
    try:
        result = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Could not query Ruff settings: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f"Ruff settings query failed: {detail or result.returncode}")
    try:
        return parse_ruff_settings(result.stdout)
    except ValueError as exc:
        raise ValueError(f"Could not parse Ruff settings: {exc}") from exc


def resolve_line_length(
    root: Path,
    source_path: Path,
    config: Config,
    *,
    line_length_override: int | None = None,
    ruff_config_override: Path | None = None,
) -> LineLengthPolicy:
    if line_length_override is not None and (
        type(line_length_override) is not int or line_length_override <= 0
    ):
        raise ValueError("line_length_override must be a positive integer")

    root = root.resolve()
    path = source_path if source_path.is_absolute() else root / source_path
    path = path.resolve()
    configured_width = (
        line_length_override
        if line_length_override is not None
        else config.format_line_length
        if type(config.format_line_length) is int
        else None
    )
    config_path = ruff_config_override
    if config_path is None and config.ruff_config_path is not None:
        config_path = Path(config.ruff_config_path)
    if config_path is not None and not config_path.is_absolute():
        config_path = root / config_path
    config_path = config_path.resolve() if config_path is not None else None

    try:
        settings = _ruff_settings(path, root, config_path)
    except ValueError as exc:
        if configured_width is not None:
            return LineLengthPolicy(
                line_length=configured_width,
                source="explicit",
                verified=False,
                diagnostics=(
                    f"Ruff policy is unverified ({exc}); using explicit ContractLedger "
                    f"line length {configured_width}.",
                ),
            )
        return LineLengthPolicy(
            line_length=88,
            source="fallback",
            verified=False,
            diagnostics=(f"Ruff policy is unverified ({exc}); using the fallback line length 88.",),
        )

    limits = [settings.line_length]
    if settings.max_line_length is not None:
        limits.append(settings.max_line_length)
    if configured_width is not None:
        limits.append(configured_width)
    line_length = min(limits)
    mismatch = len(set(limits)) > 1
    diagnostics: list[str] = []
    if settings.max_line_length is not None and settings.line_length != settings.max_line_length:
        diagnostics.append(
            "Ruff line-length and E501 max-line-length differ; using the stricter "
            f"limit {line_length}."
        )
    if configured_width is not None and configured_width not in (
        settings.line_length,
        settings.max_line_length,
    ):
        diagnostics.append(
            f"Explicit ContractLedger line length {configured_width} differs from Ruff; "
            f"using the stricter limit {line_length}."
        )
    return LineLengthPolicy(
        line_length=line_length,
        source="explicit+ruff" if configured_width is not None else "ruff",
        verified=True,
        ruff_line_length=settings.line_length,
        e501_line_length=settings.max_line_length,
        mismatch=mismatch,
        diagnostics=tuple(diagnostics),
    )
