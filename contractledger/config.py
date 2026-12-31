from __future__ import annotations

import re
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
PublicMode = Literal["names", "exports"]
EffectsMode = Literal["strict", "warn"]
EffectsVocabulary = Literal["standard"]
FormatLineLength = int | Literal["auto"]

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
public_mode = "names"
public_modules = []
protect_signatures = false

[effects]
mode = "warn"
vocabulary = "standard"
allow = []
require_declarations = false

[baseline]
mode = "manual"

[formatting]
line_length = "auto"
strict = false

[verification]
crosshair_timeout = 10
"""


@dataclass(frozen=True)
class Config:
    """inv: (
        self.crosshair_timeout > 0 and self.baseline_mode in ("manual", "managed") and
        self.public_mode in ("names", "exports") and self.effects_mode in ("strict", "warn") and
        self.effects_vocabulary == "standard" and (self.public_mode != "exports" or
        bool(self.public_modules))
    )

    Effects:
    pure"""  # noqa: E501

    include: tuple[str, ...]
    exclude: tuple[str, ...]
    require_public: bool
    crosshair_timeout: int
    baseline_mode: BaselineMode = "manual"

    public_mode: PublicMode = "names"
    public_modules: tuple[str, ...] = ()

    protect_signatures: bool = False
    effects_mode: EffectsMode = "warn"
    effects_vocabulary: EffectsVocabulary = "standard"
    effects_allow: tuple[str, ...] = ()
    effects_require_declarations: bool = False

    format_line_length: FormatLineLength = "auto"
    format_strict: bool = False
    ruff_config_path: str | None = None


class ConfigError(ValueError):
    """inv: self.code == "invalid-config" and bool(self.args) and bool(self.args[0])

    Effects:
    pure"""

    code = "invalid-config"


def init_config(root: Path) -> Path:
    """post[]: __return__ == root / CONFIG_PATH and __return__.exists()

    Effects:
    filesystem-read
    filesystem-write"""
    path = root / CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return path


def _effect_settings(
    effects: dict[str, Any],
) -> tuple[EffectsMode, EffectsVocabulary, tuple[str, ...], bool]:
    mode: object = effects.get("mode", "warn")
    vocabulary: object = effects.get("vocabulary", "standard")
    allow_value: object = effects.get("allow", [])
    require_declarations_value: object = effects.get("require_declarations", False)
    if not isinstance(mode, str) or mode not in ("strict", "warn"):
        raise ConfigError("effects.mode must be either 'strict' or 'warn'")
    if vocabulary != "standard":
        raise ConfigError("effects.vocabulary must be 'standard'")
    if not isinstance(allow_value, list) or not all(
        isinstance(item, str) for item in cast(list[object], allow_value)
    ):
        raise ConfigError("effects.allow must be a list of strings")
    if not isinstance(require_declarations_value, bool):
        raise ConfigError("effects.require_declarations must be a boolean")
    allow = cast(list[str], allow_value)
    if any(re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", item) is None for item in allow):
        raise ConfigError("effects.allow names must use lowercase kebab-case")
    return mode, "standard", tuple(allow), require_declarations_value


def _formatting_settings(
    formatting: dict[str, Any],
) -> tuple[FormatLineLength, bool, str | None]:
    line_length_value: object = formatting.get("line_length", "auto")
    strict_value: object = formatting.get("strict", False)
    ruff_config_value: object = formatting.get("ruff_config")
    if line_length_value != "auto" and (
        type(line_length_value) is not int or line_length_value <= 0
    ):
        raise ConfigError("formatting.line_length must be 'auto' or a positive integer")
    if not isinstance(strict_value, bool):
        raise ConfigError("formatting.strict must be a boolean")
    if ruff_config_value is not None and (
        not isinstance(ruff_config_value, str) or not ruff_config_value.strip()
    ):
        raise ConfigError("formatting.ruff_config must be a non-empty path string")
    return cast(FormatLineLength, line_length_value), strict_value, ruff_config_value


def load_config(root: Path) -> Config:
    """post[]: (
        __return__.crosshair_timeout > 0 and __return__.public_mode in ("names", "exports") and
        __return__.baseline_mode in ("manual", "managed") and (__return__.public_mode != "exports"
        or bool(__return__.public_modules))
    )

    Effects:
    filesystem-read"""  # noqa: E501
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
    effects_value: object = raw.get("effects", {})
    formatting_value: object = raw.get("formatting", {})
    for name, section in (
        ("analysis", analysis_value),
        ("contracts", contracts_value),
        ("baseline", baseline_value),
        ("effects", effects_value),
        ("verification", verification_value),
        ("formatting", formatting_value),
    ):
        if not isinstance(section, dict):
            raise ConfigError(f"[{name}] must be a TOML table")
    analysis = cast(dict[str, Any], analysis_value)
    contracts = cast(dict[str, Any], contracts_value)
    verification = cast(dict[str, Any], verification_value)
    baseline = cast(dict[str, Any], baseline_value)
    effects = cast(dict[str, Any], effects_value)
    formatting = cast(dict[str, Any], formatting_value)
    effects_mode, effects_vocabulary, effects_allow, effects_require_declarations = (
        _effect_settings(effects)
    )
    format_line_length, format_strict, ruff_config_path = _formatting_settings(formatting)

    include_value: object = analysis.get("include", [])
    exclude_value: object = analysis.get("exclude", [])
    require_public_value: object = contracts.get("require_public", False)
    public_mode_value: object = contracts.get("public_mode", "names")
    public_modules_value: object = contracts.get("public_modules", [])
    protect_signatures_value: object = contracts.get(
        "protect_signatures", public_mode_value == "exports"
    )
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
    if not isinstance(public_mode_value, str) or public_mode_value not in ("names", "exports"):
        raise ConfigError("contracts.public_mode must be either 'names' or 'exports'")
    if not isinstance(public_modules_value, list) or not all(
        isinstance(item, str) for item in cast(list[object], public_modules_value)
    ):
        raise ConfigError("contracts.public_modules must be a list of strings")
    if not isinstance(protect_signatures_value, bool):
        raise ConfigError("contracts.protect_signatures must be a boolean")
    if public_mode_value == "exports" and not public_modules_value:
        raise ConfigError(
            "contracts.public_modules must not be empty when public_mode is 'exports'"
        )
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
    public_mode = public_mode_value
    public_modules = cast(list[str], public_modules_value)
    protect_signatures = protect_signatures_value

    return Config(
        include=tuple(include),
        exclude=tuple(exclude),
        require_public=require_public,
        crosshair_timeout=crosshair_timeout,
        baseline_mode=baseline_mode,
        public_mode=public_mode,
        public_modules=tuple(public_modules),
        protect_signatures=protect_signatures,
        effects_mode=effects_mode,
        effects_vocabulary=effects_vocabulary,
        effects_allow=effects_allow,
        effects_require_declarations=effects_require_declarations,
        format_line_length=format_line_length,
        format_strict=format_strict,
        ruff_config_path=ruff_config_path,
    )
