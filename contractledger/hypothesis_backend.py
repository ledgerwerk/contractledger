from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import IO, Any

from .model import SymbolContract
from .verification import condition_inventory

_TYPE_STRATEGIES: dict[Any, Any] = {}
_PARAMETER_STRATEGIES: dict[tuple[str, str], Any] = {}


def register_strategy(annotation: Any, strategy: Any) -> None:
    """Register a Hypothesis strategy for one exact runtime annotation."""
    if not hasattr(strategy, "do_draw"):
        raise TypeError("strategy must be a Hypothesis SearchStrategy")
    _TYPE_STRATEGIES[annotation] = strategy


def register_target_strategy(target: str, parameter: str, strategy: Any) -> None:
    """Register a strategy for one parameter of a ContractLedger target."""
    if not target or not parameter:
        raise ValueError("target and parameter must be non-empty")
    if not hasattr(strategy, "do_draw"):
        raise TypeError("strategy must be a Hypothesis SearchStrategy")
    _PARAMETER_STRATEGIES[(target, parameter)] = strategy


def registered_target_strategy(target: str, parameter: str) -> Any:
    return _PARAMETER_STRATEGIES.get((target, parameter))


def registered_type_strategy(annotation: Any) -> Any:
    return _TYPE_STRATEGIES.get(annotation)


def _drain_bounded(stream: IO[bytes], limit: int, output: bytearray) -> None:
    while chunk := stream.read(4096):
        remaining = limit - len(output)
        if remaining > 0:
            output.extend(chunk[:remaining])


def _stop_process(process: subprocess.Popen[bytes]) -> None:
    from .runners import stop_process

    stop_process(process)


class HypothesisBackend:
    name = "hypothesis"

    def verify_target(
        self,
        target: str,
        root: Path,
        symbol: SymbolContract,
        conditions: list[dict[str, Any]],
        timeout: int,
        wall_timeout: float,
        min_valid_examples: int,
        strategy_modules: tuple[str, ...],
    ) -> dict[str, Any]:
        del timeout
        if importlib.util.find_spec("hypothesis") is None:
            return self._unsupported(
                conditions,
                "backend_not_installed",
                "Hypothesis is not installed; install contractledger[verification].",
            )
        if symbol.kind != "function" or (
            symbol.signature is not None and symbol.signature.kind != "function"
        ):
            return self._unsupported(
                conditions,
                "unsupported_callable",
                "Concrete verification currently supports top-level synchronous functions only.",
            )
        if symbol.effects and symbol.effects != ("pure",):
            return self._unsupported(
                conditions,
                "declared_side_effects",
                "Targets with declared non-pure effects require a suitable execution harness.",
            )
        facts = symbol.purity_facts
        if facts is not None and (
            facts.mutates_self or facts.writes_global or facts.known_effectful_calls
        ):
            return self._unsupported(
                conditions,
                "observed_side_effects",
                "Static analysis found mutation or a known effectful call.",
            )

        all_conditions = condition_inventory(root / symbol.path, symbol)
        preconditions = [
            {key: condition[key] for key in ("id", "kind", "expression", "source")}
            for condition in all_conditions
            if condition["kind"] == "pre"
        ]
        payload = {
            "root": str(root),
            "source_path": symbol.path,
            "qualname": symbol.qualname,
            "target": symbol.symbol,
            "conditions": [
                {key: condition[key] for key in ("id", "kind", "expression", "source")}
                for condition in conditions
            ],
            "preconditions": preconditions,
            "min_valid_examples": min_valid_examples,
            "max_examples": max(min_valid_examples, 100),
            "strategy_modules": list(strategy_modules),
        }
        started = time.monotonic()
        try:
            version = importlib.metadata.version("hypothesis")
        except importlib.metadata.PackageNotFoundError:
            version = "unavailable"
        command = [sys.executable, "-m", "contractledger.hypothesis_worker"]
        stdout = bytearray()
        stderr = bytearray()
        output_limit = 32_768
        stream_limit = output_limit // 2
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=root,
                start_new_session=os.name == "posix",
            )
        except OSError as exc:
            return self._attempt_error(
                conditions,
                version,
                "worker_start_failed",
                type(exc).__name__,
                str(exc)[:stream_limit],
                round(time.monotonic() - started, 3),
            )

        assert process.stdin is not None
        assert process.stdout is not None
        assert process.stderr is not None
        threads = [
            threading.Thread(target=_drain_bounded, args=(process.stdout, stream_limit, stdout)),
            threading.Thread(target=_drain_bounded, args=(process.stderr, stream_limit, stderr)),
        ]
        for thread in threads:
            thread.start()
        try:
            process.stdin.write(json.dumps(payload).encode("utf-8"))
            process.stdin.close()
        except BrokenPipeError:
            pass
        timed_out = False
        try:
            process.wait(timeout=wall_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _stop_process(process)
        for thread in threads:
            thread.join(timeout=2)
        stdout_text = bytes(stdout).decode("utf-8", errors="replace")
        stderr_text = bytes(stderr).decode("utf-8", errors="replace")
        truncated = (
            any(thread.is_alive() for thread in threads)
            or len(stdout) == stream_limit
            or len(stderr) == stream_limit
        )
        duration = round(time.monotonic() - started, 3)
        if timed_out:
            return self._attempt_error(
                conditions,
                version,
                "target_timeout",
                None,
                stderr_text,
                duration,
                status="timeout",
                raw_status=process.returncode,
                output_truncated=truncated,
            )
        if process.returncode != 0:
            return self._attempt_error(
                conditions,
                version,
                "worker_exit",
                "WorkerExit",
                stderr_text or stdout_text,
                duration,
                raw_status=process.returncode,
                output_truncated=truncated,
            )
        try:
            worker_report: dict[str, Any] = json.loads(stdout_text)
        except json.JSONDecodeError:
            return self._attempt_error(
                conditions,
                version,
                "malformed_worker_output",
                "JSONDecodeError",
                stderr_text or stdout_text,
                duration,
                raw_status=process.returncode,
                output_truncated=truncated,
            )

        worker_conditions: list[dict[str, Any]] = worker_report.get("conditions", [])
        result_by_id: dict[str, dict[str, Any]] = {
            result["id"]: result for result in worker_conditions
        }
        target_statuses: list[str] = []
        for condition in conditions:
            result: dict[str, Any] | None = result_by_id.get(condition["id"])
            if result is None:
                status = "engine_error"
                diagnostic_code = "missing_condition_result"
                result = {}
            else:
                status = result["status"]
                diagnostic_code = result.get("diagnostic_code")
            attempt: dict[str, Any] = {
                "backend": self.name,
                "status": status,
                "diagnostic_code": diagnostic_code,
                "version": worker_report.get("version", version),
                "duration_seconds": duration,
                "valid_examples": result.get("valid_examples", 0),
                "rejected_candidates": result.get("rejected_candidates", 0),
                "precondition_rejections": result.get("precondition_rejections", 0),
            }
            for key in ("reproduction", "error_type", "message"):
                if key in result:
                    attempt[key] = result[key]
            condition["attempts"].append(attempt)
            condition["status"] = status
            target_statuses.append(status)

        overall = (
            "counterexample"
            if "counterexample" in target_statuses
            else "tested"
            if target_statuses and all(status == "tested" for status in target_statuses)
            else "engine_error"
            if "engine_error" in target_statuses
            else "timeout"
            if "timeout" in target_statuses
            else "unsupported"
            if "unsupported" in target_statuses
            else "inconclusive"
        )
        return {
            "backend": self.name,
            "status": overall,
            "raw_status": process.returncode,
            "version": worker_report.get("version", version),
            "duration_seconds": duration,
            "output_truncated": truncated,
            "stderr": stderr_text,
            "conditions": conditions,
        }

    def _unsupported(
        self, conditions: list[dict[str, Any]], code: str, message: str
    ) -> dict[str, Any]:
        for condition in conditions:
            condition["status"] = "unsupported"
            condition["attempts"].append(
                {
                    "backend": self.name,
                    "status": "unsupported",
                    "diagnostic_code": code,
                    "message": message,
                }
            )
        return {
            "backend": self.name,
            "status": "unsupported",
            "diagnostic_code": code,
            "message": message,
            "conditions": conditions,
        }

    def _attempt_error(
        self,
        conditions: list[dict[str, Any]],
        version: str,
        diagnostic_code: str,
        error_type: str | None,
        diagnostics: str,
        duration: float,
        *,
        status: str = "engine_error",
        raw_status: int | None = None,
        output_truncated: bool = False,
    ) -> dict[str, Any]:
        bounded_diagnostics = diagnostics[:16_384]
        for condition in conditions:
            condition["status"] = status
            condition["attempts"].append(
                {
                    "backend": self.name,
                    "status": status,
                    "diagnostic_code": diagnostic_code,
                    "error_type": error_type,
                    "version": version,
                    "duration_seconds": duration,
                    "output_truncated": output_truncated,
                }
            )
        return {
            "backend": self.name,
            "status": status,
            "raw_status": raw_status,
            "diagnostic_code": diagnostic_code,
            "error_type": error_type,
            "version": version,
            "duration_seconds": duration,
            "diagnostics": bounded_diagnostics,
            "output_truncated": output_truncated,
            "conditions": conditions,
        }
