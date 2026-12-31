from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from email.parser import Parser
from pathlib import Path

from packaging.utils import parse_wheel_filename

from contractledger.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]


class AgentSkillReferenceTest(unittest.TestCase):
    def test_pydantic_reference_is_bundled_and_command_example_is_parseable(self):
        skill_directory = ROOT / "skills" / "contractledger"
        skill_text = (skill_directory / "SKILL.md").read_text(encoding="utf-8")
        reference_path = skill_directory / "references" / "pydantic-verification.md"
        reference_text = reference_path.read_text(encoding="utf-8")

        package_skill_directory = ROOT / "contractledger" / "skills" / "contractledger"
        self.assertEqual(
            (package_skill_directory / "SKILL.md").read_text(encoding="utf-8"), skill_text
        )
        self.assertEqual(
            (package_skill_directory / "references" / "pydantic-verification.md").read_text(
                encoding="utf-8"
            ),
            reference_text,
        )

        self.assertIn("references/pydantic-verification.md", skill_text)
        self.assertIn("register_target_strategy", reference_text)
        self.assertIn("--strategy-module repro_strategies", reference_text)
        for scenario in (
            "CrossHair internal error during model construction",
            "Counterexample",
            "No valid examples",
            "Mixed module results",
            "strict-symbolic",
            "Fallback passes",
        ):
            self.assertIn(scenario, skill_text)
        arguments = build_parser().parse_args(
            [
                "verify",
                "repro.py",
                "--backend",
                "auto",
                "--policy",
                "tested",
                "--min-valid-examples",
                "1",
                "--strategy-module",
                "repro_strategies",
                "--total-timeout",
                "60",
                "--json",
            ]
        )
        self.assertEqual(arguments.backend, "auto")
        self.assertEqual(arguments.policy, "tested")
        self.assertEqual(arguments.strategy_modules, ["repro_strategies"])


DIST_DIR = Path(os.environ.get("CONTRACTLEDGER_DIST_DIR", ROOT / "dist")).resolve()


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
                "contractledger/hypothesis_backend.py",
                "contractledger/hypothesis_worker.py",
                "contractledger/model.py",
                "contractledger/runners.py",
                "contractledger/py.typed",
                "contractledger/skills/contractledger/SKILL.md",
                "contractledger/skills/contractledger/references/pydantic-verification.md",
                "contractledger/verification.py",
                "contractledger/view.py",
            }
            self.assertTrue(required.issubset(names), required - names)
            self.assertFalse(
                any("/.ledger/" in name or name.endswith("/.ledger") for name in names)
            )
            self.assertFalse(
                any(name.endswith(".bak") or name.endswith("/write.lock") for name in names)
            )
            metadata_path = next(name for name in names if name.endswith(".dist-info/METADATA"))
            metadata = Parser().parsestr(archive.read(metadata_path).decode("utf-8"))
            version = metadata["Version"]
            self.assertEqual(metadata["Name"], "contractledger")
            self.assertEqual(metadata["Requires-Python"], ">=3.11")
            requirements = metadata.get_all("Requires-Dist", [])
            self.assertFalse(any(requirement.startswith("tomli") for requirement in requirements))
            extras = set(metadata.get_all("Provides-Extra") or [])
            self.assertTrue({"verify", "verification"}.issubset(extras))
            self.assertTrue(any("crosshair-tool>=0.0.90" in item for item in requirements))
            self.assertTrue(any("hypothesis>=6.100" in item for item in requirements))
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
            installed_package = Path(probe[2]).parent
            self.assertTrue((installed_package / "skills/contractledger/SKILL.md").is_file())
            self.assertTrue(
                (
                    installed_package / "skills/contractledger/references/pydantic-verification.md"
                ).is_file()
            )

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

            (smoke_root / "sample.py").write_text(
                "def add(left: int, right: int) -> int:\n"
                '    """post[]: __return__ == left + right"""\n'
                "    return left + right\n",
                encoding="utf-8",
            )
            commands = (
                ["init"],
                ["scan", "--summary", "--json"],
                ["check", "--json"],
                ["baseline", "accept"],
                ["baseline", "diff", "--json"],
                ["view", "--no-color"],
            )
            for command in commands:
                result = subprocess.run(
                    [str(executable), *command],
                    cwd=smoke_root,
                    env=clean_env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    result.returncode,
                    0,
                    f"contractledger {' '.join(command)} failed:\n{result.stdout}\n{result.stderr}",
                )

            status = subprocess.run(
                [str(executable), "status", "--json"],
                cwd=smoke_root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(json.loads(status.stdout)["version"], version)

    def test_sdist_excludes_ledger_state_and_backups(self):
        sdists = sorted(DIST_DIR.glob("contractledger-*.tar.gz"))
        if not sdists:
            self.skipTest("build the source distribution first with python -m build")
        self.assertEqual(len(sdists), 1)
        with tarfile.open(sdists[0]) as archive:
            names = archive.getnames()
        self.assertFalse(any("/.ledger/" in name or name.endswith("/.ledger") for name in names))
        self.assertFalse(
            any(name.endswith(".bak") or name.endswith("/write.lock") for name in names)
        )
