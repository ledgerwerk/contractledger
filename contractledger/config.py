from __future__ import annotations

import sys

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

CONFIG_PATH = Path(".ledger/contractledger/config.toml")

BaselineMode = Literal["manual", "managed"]

DEFAULT_CONFIG = """\
schema_version = 1

[analysis]
include = []
exclude = [
  ".git",
  ".ledger",
  ".venv",
  "__pycache__",
  "build",
  "dist",
  "tests",
]

[contracts]
require_public = false

[baseline]
mode = "manual"

[verification]
crosshair_timeout = 10
"""


@dataclass(frozen=True)
class Config:
    """Effects:
    pure"""

    include: tuple[str, ...]
    exclude: tuple[str, ...]
    require_public: bool
    crosshair_timeout: int
    baseline_mode: BaselineMode = "manual"


class ConfigError(ValueError):
    """Effects:
    pure"""

    code = "invalid-config"


def init_config(root: Path) -> Path:
    """Effects:
    filesystem-read
    filesystem-write"""
    path = root / CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return path


def load_config(root: Path) -> Config:
    """Effects:
    filesystem-read"""
    path = root / CONFIG_PATH
    try:
        path.stat()
    except FileNotFoundError:
        return Config(
            include=(),
            exclude=(
                ".git",
                ".ledger",
                ".venv",
                "__pycache__",
                "build",
                "dist",
                "tests",
            ),
            require_public=False,
            crosshair_timeout=10,
            baseline_mode="manual",
        )
    except OSError as exc:
        raise ConfigError(f"Could not inspect config {path}: {exc}") from exc

    try:
        raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Could not read config {path}: {exc}") from exc
    if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise ConfigError(f"Unsupported config schema_version: {raw.get('schema_version')!r}")

    analysis_value: object = raw.get("analysis", {})
    contracts_value: object = raw.get("contracts", {})
    verification_value: object = raw.get("verification", {})
    baseline_value: object = cast(object, raw.get("baseline", {}))
    for name, section in (
        ("analysis", analysis_value),
        ("contracts", contracts_value),
        ("baseline", baseline_value),
        ("verification", verification_value),
    ):
        if not isinstance(section, dict):
            raise ConfigError(f"[{name}] must be a TOML table")
    analysis = cast(dict[str, Any], analysis_value)
    contracts = cast(dict[str, Any], contracts_value)
    verification = cast(dict[str, Any], verification_value)
    baseline = cast(dict[str, Any], baseline_value)

    include_value: object = analysis.get("include", [])
    exclude_value: object = analysis.get("exclude", [])
    require_public_value: object = contracts.get("require_public", False)
    crosshair_timeout_value: object = verification.get("crosshair_timeout", 10)
    baseline_mode_value: object = cast(object, baseline.get("mode", "manual"))
    if not isinstance(include_value, list) or not all(
        isinstance(item, str) for item in cast(list[object], include_value)
    ):
        raise ConfigError("analysis.include must be a list of strings")
    if not isinstance(exclude_value, list) or not all(
        isinstance(item, str) for item in cast(list[object], exclude_value)
    ):
        raise ConfigError("analysis.exclude must be a list of strings")
    if not isinstance(require_public_value, bool):
        raise ConfigError("contracts.require_public must be a boolean")
    if not isinstance(baseline_mode_value, str) or baseline_mode_value not in (
        "manual",
        "managed",
    ):
        raise ConfigError("baseline.mode must be either 'manual' or 'managed'")
    if type(crosshair_timeout_value) is not int:
        raise ConfigError("verification.crosshair_timeout must be a positive integer")
    crosshair_timeout = crosshair_timeout_value
    if crosshair_timeout <= 0:
        raise ConfigError("verification.crosshair_timeout must be a positive integer")

    include = cast(list[str], include_value)
    exclude = cast(list[str], exclude_value)
    require_public = require_public_value
    baseline_mode = baseline_mode_value

    return Config(
        include=tuple(include),
        exclude=tuple(exclude),
        require_public=require_public,
        crosshair_timeout=crosshair_timeout,
        baseline_mode=baseline_mode,
    )
