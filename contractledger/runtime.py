from __future__ import annotations

import inspect
import json
import os
import sys
import threading
from collections import Counter
from contextvars import ContextVar, Token
from pathlib import Path
from typing import Any, cast

_current_test: ContextVar[str | None] = ContextVar("contractledger_current_test", default=None)
_SUPPORT_FILES = {"runtime.py", "runtime_plugin.py", "pytest_plugin.py"}


def _json_object(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    typed_value = cast(dict[object, object], value)
    if all(isinstance(key, str) for key in typed_value):
        return cast(dict[str, Any], typed_value)
    return None


def set_current_test(nodeid: str | None) -> Token[str | None]:
    return _current_test.set(nodeid)


def reset_current_test(token: Token[str | None]) -> None:
    _current_test.reset(token)


class AuditObserver:
    def __init__(self, root: Path, maximum_events: int = 20_000) -> None:
        self.root = os.path.abspath(os.fspath(root))
        self.maximum_events = maximum_events
        self.events: list[tuple[str | None, str, str, str | None, int | None, bool]] = []
        self.infrastructure_events = 0
        self.unattributed_events = 0
        self.overflow = False
        self._lock = threading.Lock()

    def _project_source(self) -> tuple[str, int] | None:
        frame = inspect.currentframe()
        if frame is None or frame.f_back is None or frame.f_back.f_back is None:
            return None
        frame = frame.f_back.f_back
        while frame is not None:
            filename = frame.f_code.co_filename
            if filename and not filename.startswith("<"):
                absolute = os.path.abspath(filename)
                if absolute.startswith(self.root + os.sep):
                    relative_path = os.path.relpath(absolute, self.root)
                    if relative_path not in {
                        "contractledger/runtime.py",
                        "contractledger/runtime_plugin.py",
                        "contractledger/pytest_plugin.py",
                    }:
                        return relative_path, frame.f_lineno
            frame = frame.f_back
        return None

    @staticmethod
    def _classify(event: str, args: tuple[Any, ...]) -> tuple[tuple[str, ...], bool] | None:
        if event == "open":
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 else None
            if isinstance(mode, str):
                if not mode or mode[0] not in "rwax":
                    return ("filesystem-read", "filesystem-write"), True
                reads = mode[0] == "r" or "+" in mode
                writes = mode[0] in "wax" or "+" in mode
                return tuple(
                    effect
                    for effect, enabled in (
                        ("filesystem-read", reads),
                        ("filesystem-write", writes),
                    )
                    if enabled
                ), False
            if isinstance(flags, int):
                access = flags & (os.O_WRONLY | os.O_RDWR)
                reads = access in (os.O_RDONLY, os.O_RDWR)
                writes = access in (os.O_WRONLY, os.O_RDWR)
                return tuple(
                    effect
                    for effect, enabled in (
                        ("filesystem-read", reads),
                        ("filesystem-write", writes),
                    )
                    if enabled
                ), False
            return ("filesystem-read", "filesystem-write"), True
        if event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.chown"}:
            return ("filesystem-write",), False
        if event in {"os.listdir", "os.scandir", "os.stat"}:
            return ("filesystem-read",), False
        if event in {"socket.connect", "socket.create_connection"}:
            return ("network-write",), False
        if event == "socket.getaddrinfo":
            return ("network-read",), False
        if event == "subprocess.Popen":
            return ("process-execution",), False
        if event in {"os.putenv", "os.unsetenv"}:
            return ("environment-write",), False
        if event == "os.getenv":
            return ("environment-read",), False
        return None

    def hook(self, event: str, args: tuple[Any, ...]) -> None:
        classified = self._classify(event, args)
        if classified is None:
            return
        effects, uncertain = classified
        source = self._project_source()
        test_id = _current_test.get()
        if source is None:
            with self._lock:
                self.infrastructure_events += 1
            return
        if test_id is None:
            with self._lock:
                self.unattributed_events += 1
        relative_path, line = source
        with self._lock:
            for effect in effects:
                if len(self.events) >= self.maximum_events:
                    self.overflow = True
                    return
                self.events.append((test_id, effect, event, relative_path, line, uncertain))

    def report(self, pytest_exit_status: int) -> dict[str, Any]:
        counts = Counter(self.events)
        events = [
            {
                "test_id": test_id,
                "effect": effect,
                "event_type": event,
                "source": {"path": path, "line": line},
                "uncertain": uncertain,
                "count": count,
            }
            for (test_id, effect, event, path, line, uncertain), count in sorted(
                counts.items(),
                key=lambda item: tuple("" if part is None else str(part) for part in item[0]),
            )
        ]
        return {
            "schema_version": 1,
            "pytest_exit_status": pytest_exit_status,
            "complete": (
                pytest_exit_status == 0 and not self.overflow and self.unattributed_events == 0
            ),
            "overflow": self.overflow,
            "unattributed_events": self.unattributed_events,
            "infrastructure_events": self.infrastructure_events,
            "events": events,
        }

    def write_report(self, destination: Path, pytest_exit_status: int) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self.report(pytest_exit_status), indent=2, sort_keys=True), encoding="utf-8"
        )
        temporary.replace(destination)


def run_pytest_child() -> int:
    report_value = os.environ.get("CONTRACTLEDGER_RUNTIME_REPORT")
    if report_value is None:
        raise RuntimeError("CONTRACTLEDGER_RUNTIME_REPORT must name the runtime report path")
    observer = AuditObserver(Path.cwd())
    sys.addaudithook(observer.hook)
    import pytest

    from .runtime_plugin import RuntimeContextPlugin

    exit_status = 2
    try:
        exit_status = int(pytest.main(sys.argv[1:], plugins=[RuntimeContextPlugin()]))
    finally:
        observer.write_report(Path(report_value), exit_status)
    return exit_status


def latest_runtime_report(root: Path) -> dict[str, Any] | None:
    directory = root / ".ledger/contractledger/runs"
    try:
        paths = sorted(
            directory.glob("runtime-*.json"), key=lambda path: path.stat().st_mtime, reverse=True
        )
    except OSError:
        return None
    for path in paths:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        report = _json_object(value)
        if report is not None and report.get("schema_version") == 1:
            return report
