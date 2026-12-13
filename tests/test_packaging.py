from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from email.parser import Parser
from pathlib import Path

from packaging.utils import parse_wheel_filename

ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = Path(os.environ.get("CONTRACTLEDGER_DIST_DIR", ROOT / "dist"))


class WheelSmokeTest(unittest.TestCase):
    def test_built_wheel_contents_and_installed_versions_agree(self):
        wheels = sorted(DIST_DIR.glob("contractledger-*.whl"))
        if not wheels:
            self.skipTest("build the wheel first with python -m build")
        self.assertEqual(len(wheels), 1)
        wheel = wheels[0]
        distribution, wheel_version, _, _ = parse_wheel_filename(wheel.name)
        self.assertEqual(distribution, "contractledger")

        with zipfile.ZipFile(wheel) as archive:
            names = set(archive.namelist())
            required = {
                "contractledger/__init__.py",
                "contractledger/__main__.py",
                "contractledger/baseline.py",
                "contractledger/checks.py",
                "contractledger/cli.py",
                "contractledger/config.py",
                "contractledger/contracts.py",
                "contractledger/model.py",
                "contractledger/runners.py",
                "contractledger/py.typed",
                "contractledger/view.py",
            }
            self.assertTrue(required.issubset(names), required - names)
            metadata_path = next(name for name in names if name.endswith(".dist-info/METADATA"))
            metadata = Parser().parsestr(archive.read(metadata_path).decode("utf-8"))
            version = metadata["Version"]
            self.assertEqual(metadata["Name"], "contractledger")
            self.assertEqual(metadata["Requires-Python"], ">=3.10")
            requirements = metadata.get_all("Requires-Dist", [])
            self.assertTrue(
                any(
                    requirement.startswith("tomli>=2.0; python_version <")
                    for requirement in requirements
                )
            )
            self.assertEqual(metadata["License-Expression"], "Apache-2.0")
            self.assertTrue(any(name.endswith(".dist-info/licenses/LICENSE") for name in names))

        self.assertEqual(str(wheel_version), version)
        with tempfile.TemporaryDirectory() as temporary_directory:
            smoke_root = Path(temporary_directory)
            environment = smoke_root / "venv"
            subprocess.run(
                [sys.executable, "-m", "venv", str(environment)],
                check=True,
            )
            python = environment / "bin" / "python"
            executable = environment / "bin" / "contractledger"
            clean_env = os.environ.copy()
            clean_env.pop("PYTHONPATH", None)
            subprocess.run(
                [str(python), "-m", "pip", "install", str(wheel)],
                cwd=smoke_root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            )
            probe = subprocess.run(
                [
                    str(python),
                    "-c",
                    (
                        "import importlib.metadata as m, contractledger; "
                        "print(m.version('contractledger')); "
                        "print(contractledger.__version__); "
                        "print(contractledger.__file__)"
                    ),
                ],
                cwd=smoke_root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.splitlines()
            self.assertEqual(probe[0], version)
            self.assertEqual(probe[1], version)
            self.assertFalse(Path(probe[2]).is_relative_to(ROOT))

            cli_version = subprocess.run(
                [str(executable), "--version"],
                cwd=smoke_root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertEqual(cli_version, version)
            capabilities = subprocess.run(
                [str(executable), "capabilities", "--json"],
                cwd=smoke_root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            self.assertTrue(json.loads(capabilities)["ok"])
