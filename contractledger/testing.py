from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

TestMode = Literal["all", "learn", "changed"]


@dataclass(frozen=True)
class PytestCommand:
    argv: tuple[str, ...] | None
    uses_testmon: bool
    fallback_reason: str | None = None
    error: str | None = None
    evidence_status: str | None = None


def testmon_available() -> bool:
    try:
        importlib.metadata.version("pytest-testmon")
    except importlib.metadata.PackageNotFoundError:
        return False
    return True


def pytest_cov_available() -> bool:
    try:
        importlib.metadata.version("pytest-cov")
    except importlib.metadata.PackageNotFoundError:
        return False
    return True


def _plugin_load_args(module: str) -> tuple[str, ...]:
    if os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD"):
        return "-p", module
    return ()


def _testmon_plugin_args() -> tuple[str, ...]:
    return _plugin_load_args("testmon.pytest_testmon")


def build_pytest_command(
    root: Path,
    mode: TestMode,
    pytest_args: tuple[str, ...] = (),
    *,
    has_testmon: bool,
    has_testmon_data: bool,
    has_pytest_cov: bool = False,
) -> PytestCommand:
    base = (sys.executable, "-m", "pytest")
    if mode == "all":
        return PytestCommand((*base, *pytest_args), False)
    if mode == "learn":
        if pytest_args:
            return PytestCommand(
                None,
                False,
                error=(
                    "test --learn does not accept pytest selectors because "
                    "learning must cover the full suite"
                ),
            )
        if not has_testmon:
            return PytestCommand(
                base,
                False,
                "pytest-testmon is unavailable; recording full-suite coverage without testmon",
            )
        return PytestCommand(
            (*base, *_testmon_plugin_args(), "--testmon", "--testmon-noselect"), True
        )
    if pytest_args:
        return PytestCommand(
            (*base, *pytest_args),
            False,
            "pytest selectors were supplied; running them without testmon selection",
        )
    if not has_testmon:
        return PytestCommand(
            base,
            False,
            "pytest-testmon is unavailable; running the full suite",
        )
    if not has_testmon_data:
        return PytestCommand(
            (*base, *_testmon_plugin_args(), "--testmon", "--testmon-noselect"),
            True,
            "testmon evidence is absent; running the full suite to learn it",
        )
    args = (*base, *_testmon_plugin_args(), "--testmon")
    if has_pytest_cov:
        args += ("--testmon-nocollect",)
    return PytestCommand(args, True)


def run_pytest(
    root: Path,
    mode: TestMode,
    pytest_args: tuple[str, ...] = (),
    *,
    base: str = "HEAD",
) -> tuple[int, PytestCommand]:
    has_testmon = testmon_available()
    has_pytest_cov = pytest_cov_available()
    command = build_pytest_command(
        root,
        mode,
        pytest_args,
        has_testmon=has_testmon,
        has_testmon_data=(root / ".testmondata").is_file(),
        has_pytest_cov=has_pytest_cov,
    )
    if (
        mode == "changed"
        and command.uses_testmon
        and "--testmon-noselect" not in (command.argv or ())
    ):
        from .impact import plan_impact

        plan = plan_impact(root, base)
        if plan.full_run_required:
            full = build_pytest_command(root, "all", has_testmon=False, has_testmon_data=False)
            reason = "; ".join(plan.fallback_reasons) or "impact planner requires full verification"
            command = replace(full, fallback_reason=f"impact planner: {reason}")
    if command.argv is None:
        return 2, command

    learning_pass = (
        has_pytest_cov
        and command.uses_testmon
        and "--testmon-noselect" in command.argv
        and mode in {"learn", "changed"}
    )
    pytest_argv = (sys.executable, "-m", "pytest") if learning_pass else command.argv
    environment = None
    manifest_path: Path | None = None
    coverage_path: Path | None = None
    run_id: str | None = None
    if mode in {"learn", "changed"}:
        run_id = uuid.uuid4().hex
        artifact_dir = root / ".ledger/contractledger/runs"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = artifact_dir / f"{run_id}.json"
        argv = (*pytest_argv[:3], "-p", "contractledger.pytest_plugin")
        if has_pytest_cov:
            coverage_path = artifact_dir / f".coverage.{run_id}"
            argv += (
                *_plugin_load_args("pytest_cov.plugin"),
                "--cov=.",
                "--cov-context=test",
                "--cov-report=",
            )
        command_for_evidence = (*argv, *pytest_argv[3:])
        environment = os.environ.copy()
        environment["CONTRACTLEDGER_EVIDENCE_RUN"] = str(manifest_path)
        if coverage_path is not None:
            environment["COVERAGE_FILE"] = str(coverage_path)
    else:
        command_for_evidence = pytest_argv

    try:
        if learning_pass:
            learning_status = subprocess.call(command.argv, cwd=root)
            if learning_status != 0:
                status = learning_status if learning_status >= 0 else 128 - learning_status
                if manifest_path is not None:
                    manifest_path.unlink(missing_ok=True)
                if coverage_path is not None:
                    coverage_path.unlink(missing_ok=True)
                return status, command
        if environment is None:
            status = subprocess.call(command_for_evidence, cwd=root)
        else:
            status = subprocess.call(command_for_evidence, cwd=root, env=environment)
    except KeyboardInterrupt:
        return 130, command

    if manifest_path is not None and run_id is not None:
        if manifest_path.is_file():
            from .analysis import analyze_project
            from .evidence import record_test_run

            full_selection = mode == "learn" or (
                mode == "changed"
                and not pytest_args
                and (not command.uses_testmon or "--testmon-noselect" in (command.argv or ()))
            )
            recorded, evidence_status = record_test_run(
                root,
                analyze_project(root),
                manifest_path,
                coverage_path,
                run_id=run_id,
                mode="learn" if full_selection else mode,
                full_selection=full_selection,
            )
            if not recorded:
                evidence_status = f"not-recorded: {evidence_status}"
            command = replace(command, evidence_status=evidence_status)
        else:
            command = replace(
                command, evidence_status="not-recorded: pytest evidence hook did not run"
            )
        manifest_path.unlink(missing_ok=True)
        if coverage_path is not None:
            coverage_path.unlink(missing_ok=True)

    return (status if status >= 0 else 128 - status), command


def run_observed_pytest(
    root: Path, pytest_args: tuple[str, ...], report_path: Path
) -> tuple[int, str, str]:
    environment = os.environ.copy()
    environment["CONTRACTLEDGER_RUNTIME_REPORT"] = str(report_path)
    command = (
        sys.executable,
        "-c",
        "from contractledger.runtime import run_pytest_child; raise SystemExit(run_pytest_child())",
        *pytest_args,
    )
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )
    except KeyboardInterrupt:
        return 130, "", "pytest was interrupted"
    status = completed.returncode if completed.returncode >= 0 else 128 - completed.returncode
    return status, completed.stdout, completed.stderr
