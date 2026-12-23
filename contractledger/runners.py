from __future__ import annotations

import importlib.metadata
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import IO, Any


def run_crosshair(
    target: Path,
    timeout: int,
    *,
    targets: tuple[str, ...] | list[str] | None = None,
) -> int:
    executable = shutil.which("crosshair")
    if executable is None:
        print(
            "CrossHair is not installed. "
            "Install with: python -m pip install 'contractledger[verify]'",
            file=sys.stderr,
        )
        return 2
    command = [
        executable,
        "check",
        "--analysis_kind=PEP316",
        f"--per_condition_timeout={timeout}",
    ]
    command.extend(targets if targets is not None else [str(target)])
    return subprocess.call(command)


def run_basedpyright(target: Path) -> int:
    executable = shutil.which("basedpyright")
    if executable is None:
        print(
            "BasedPyright is not installed. "
            "Install with: python -m pip install 'contractledger[verify]'",
            file=sys.stderr,
        )
        return 2
    return subprocess.call([executable, str(target)])


_CROSSHAIR_MESSAGE = re.compile(
    r"^(?P<path>.*):(?P<line>\d+): "
    r"(?P<level>info|error|warning): (?P<message>.*)$"
)


def _drain_bounded(stream: IO[bytes], limit: int, output: bytearray) -> None:
    while chunk := stream.read(4096):
        remaining = limit - len(output)
        if remaining > 0:
            output.extend(chunk[:remaining])


def stop_process(process: subprocess.Popen[bytes]) -> None:
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        process.kill()
    if process.poll() is None:
        process.wait()


def _exception_type(diagnostics: str) -> str | None:
    for line in reversed(diagnostics.splitlines()):
        match = re.match(r"([\w.]+)(?::|$)", line.strip())
        if match and ("Error" in match.group(1) or "Exception" in match.group(1)):
            return match.group(1).rsplit(".", 1)[-1]
    return None


def _run_crosshair_process(
    command: list[str], target_timeout: float, output_limit: int
) -> tuple[int | None, bool, bool, str, str, str | None]:
    stdout = bytearray()
    stderr = bytearray()
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=os.name == "posix",
        )
    except OSError as exc:
        return None, False, False, "", str(exc)[:output_limit], type(exc).__name__

    assert process.stdout is not None
    assert process.stderr is not None
    stream_limit = max(output_limit // 2, 1)
    output_threads = [
        threading.Thread(
            target=_drain_bounded,
            args=(process.stdout, stream_limit, stdout),
        ),
        threading.Thread(
            target=_drain_bounded,
            args=(process.stderr, stream_limit, stderr),
        ),
    ]
    for thread in output_threads:
        thread.start()
    timed_out = False
    try:
        process.wait(timeout=target_timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        stop_process(process)
    for thread in output_threads:
        thread.join(timeout=2)

    truncated = (
        any(thread.is_alive() for thread in output_threads)
        or len(stdout) == stream_limit
        or len(stderr) == stream_limit
    )
    stdout_text = bytes(stdout).decode("utf-8", errors="replace")
    stderr_text = bytes(stderr).decode("utf-8", errors="replace")
    return process.returncode, timed_out, truncated, stdout_text, stderr_text, None


def _crosshair_events(stdout_text: str) -> list[re.Match[str]]:
    return [
        match
        for line in stdout_text.splitlines()
        if (match := _CROSSHAIR_MESSAGE.match(line)) is not None
    ]


def _classify_target_output(
    raw_status: int | None,
    timed_out: bool,
    truncated: bool,
    stdout_text: str,
    events: list[re.Match[str]],
    internal_error: bool,
    exception_type: str | None,
) -> tuple[str, str | None, str | None]:
    if timed_out:
        return "timeout", "target_timeout", None
    if internal_error or exception_type is not None or raw_status not in (0, 1):
        diagnostic_code = "crosshair_internal" if internal_error else "backend_error"
        error_type = exception_type or ("CrossHairInternal" if internal_error else None)
        return "engine_error", diagnostic_code, error_type
    if any(event.group("level") == "error" for event in events):
        return "counterexample", "counterexample", None
    if raw_status == 1:
        return "engine_error", "malformed_or_unclassified_exit", None
    if truncated:
        return "engine_error", "output_truncated", None
    if stdout_text.strip() and not events:
        return "engine_error", "malformed_backend_output", None
    return "completed", None, None


def _classify_condition_output(
    events: list[re.Match[str]],
    has_any_events: bool,
    raw_status: int | None,
    timed_out: bool,
    truncated: bool,
    stdout_text: str,
    internal_error: bool,
    exception_type: str | None,
    start_error_type: str | None,
) -> tuple[str, str]:
    if start_error_type is not None:
        return "engine_error", "backend_start_failed"
    if any(event.group("level") == "error" for event in events):
        return "counterexample", "counterexample"
    if any(event.group("message") == "Confirmed over all paths." for event in events):
        return "confirmed", "crosshair_confirmed"
    if timed_out:
        return "timeout", "target_timeout"
    if internal_error or exception_type is not None or raw_status not in (0, 1):
        diagnostic_code = "crosshair_internal" if internal_error else "backend_error"
        return "engine_error", diagnostic_code
    if events:
        return "inconclusive", "crosshair_inconclusive"
    if raw_status == 1:
        return "engine_error", "malformed_or_unclassified_exit"
    if truncated:
        return "engine_error", "output_truncated"
    if stdout_text.strip() and not has_any_events:
        return "engine_error", "malformed_backend_output"
    return "inconclusive", "condition_not_reported"


def run_crosshair_target(
    target: str,
    conditions: list[dict[str, Any]],
    timeout: int,
    *,
    wall_timeout: float | None = None,
    output_limit: int = 16_384,
) -> dict[str, Any]:
    """Run one CrossHair target and retain condition-local evidence."""
    from .verification import target_conditions_by_line

    started = time.monotonic()
    try:
        version = importlib.metadata.version("crosshair-tool")
    except importlib.metadata.PackageNotFoundError:
        version = "unavailable"
    by_line = target_conditions_by_line(conditions)
    analyzable = sum(len(items) for items in by_line.values())
    if not analyzable:
        return {
            "backend": "crosshair",
            "status": "skipped",
            "diagnostic_code": "no_symbolic_conditions",
            "version": version,
            "duration_seconds": 0.0,
            "conditions": conditions,
        }

    target_timeout = (
        wall_timeout if wall_timeout is not None else max(float(timeout), 1.0) * analyzable + 5.0
    )
    command = [
        sys.executable,
        "-m",
        "crosshair",
        "check",
        "--analysis_kind=PEP316",
        "--report_all",
        f"--per_condition_timeout={timeout}",
        target,
    ]
    (
        raw_status,
        timed_out,
        truncated,
        stdout_text,
        stderr_text,
        start_error_type,
    ) = _run_crosshair_process(command, target_timeout, output_limit)
    diagnostics = f"{stdout_text}\n{stderr_text}"
    exception_type = _exception_type(diagnostics)
    internal_error = "CrossHairInternal" in diagnostics
    events = _crosshair_events(stdout_text)
    if start_error_type is not None:
        status = "engine_error"
        diagnostic_code = "backend_start_failed"
        error_type = start_error_type
    else:
        status, diagnostic_code, error_type = _classify_target_output(
            raw_status,
            timed_out,
            truncated,
            stdout_text,
            events,
            internal_error,
            exception_type,
        )

    event_by_line: dict[int, list[re.Match[str]]] = {}
    for event in events:
        event_by_line.setdefault(int(event.group("line")), []).append(event)
    for line, line_conditions in by_line.items():
        line_events = event_by_line.get(line, [])
        condition_status, condition_code = _classify_condition_output(
            line_events,
            bool(events),
            raw_status,
            timed_out,
            truncated,
            stdout_text,
            internal_error,
            exception_type,
            start_error_type,
        )
        for condition in line_conditions:
            condition["status"] = condition_status
            attempt = {
                "backend": "crosshair",
                "status": condition_status,
                "raw_status": raw_status,
                "diagnostic_code": condition_code,
                "version": version,
                "duration_seconds": round(time.monotonic() - started, 3),
            }
            if start_error_type is not None:
                attempt.update(
                    {
                        "error_type": start_error_type,
                        "stdout": "",
                        "stderr": stderr_text,
                        "output_truncated": False,
                    }
                )
            condition["attempts"].append(attempt)

    return {
        "backend": "crosshair",
        "status": status,
        "raw_status": raw_status,
        "diagnostic_code": diagnostic_code,
        "error_type": error_type,
        "version": version,
        "duration_seconds": round(time.monotonic() - started, 3),
        "per_condition_timeout_seconds": timeout,
        "wall_timeout_seconds": target_timeout,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "output_truncated": truncated,
        "conditions": conditions,
    }
