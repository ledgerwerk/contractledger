from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def run_crosshair(target: Path, timeout: int) -> int:
    executable = shutil.which("crosshair")
    if executable is None:
        print(
            "CrossHair is not installed. "
            "Install with: python -m pip install 'contractledger[verify]'",
            file=sys.stderr,
        )
        return 2
    return subprocess.call(
        [
            executable,
            "check",
            "--analysis_kind=PEP316",
            f"--per_condition_timeout={timeout}",
            str(target),
        ]
    )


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
