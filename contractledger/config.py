from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import tomllib

CONFIG_PATH = Path(".ledger/contractledger/config.toml")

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

[verification]
crosshair_timeout = 10
"""


@dataclass(frozen=True)
class Config:
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    require_public: bool
    crosshair_timeout: int


def init_config(root: Path) -> Path:
    path = root / CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return path


def load_config(root: Path) -> Config:
    path = root / CONFIG_PATH
    if not path.exists():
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
        )
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    analysis = raw.get("analysis", {})
    contracts = raw.get("contracts", {})
    verification = raw.get("verification", {})
    return Config(
        include=tuple(analysis.get("include", [])),
        exclude=tuple(analysis.get("exclude", [])),
        require_public=bool(contracts.get("require_public", False)),
        crosshair_timeout=int(verification.get("crosshair_timeout", 10)),
    )
