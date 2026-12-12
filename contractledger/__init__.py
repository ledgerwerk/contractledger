from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("contractledger")
except PackageNotFoundError:
    try:
        from ._version import __version__
    except ImportError:
        __version__ = "0.0.0"

__all__ = ["__version__"]
