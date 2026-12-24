from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    shutil.which("pre-commit") and shutil.which("contractledger") and shutil.which("git"),
    "pre-commit, ContractLedger, and git are required",
)
class PrecommitFormattingTests(unittest.TestCase):
    def test_check_only_hook_and_safe_write_are_stable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cache = root / ".pre-commit-cache"
            source = root / "module.py"
            original = (
                "def check(value: int) -> int:\n"
                '    """post[]: __return__ >= lower_bound and __return__ <= upper_bound and '
                '__return__ != excluded_value and __return__ > fallback_value"""\n'
                "    return value\n"
            )
            source.write_text(original, encoding="utf-8")
            (root / ".ruff.toml").write_text("line-length = 60\n", encoding="utf-8")
            (root / ".pre-commit-config.yaml").write_text(
                "repos:\n"
                "  - repo: local\n"
                "    hooks:\n"
                "      - id: contractledger-format\n"
                "        name: ContractLedger format\n"
                "        entry: contractledger format --check\n"
                "        language: system\n"
                "        types: [python]\n"
                "        pass_filenames: false\n"
                "        always_run: true\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Format Test"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "user.email", "format@example.invalid"], cwd=root, check=True
            )
            subprocess.run(
                ["git", "add", ".pre-commit-config.yaml", ".ruff.toml", "module.py"],
                cwd=root,
                check=True,
            )
            environment = os.environ.copy()
            environment["PRE_COMMIT_HOME"] = str(cache)

            first = subprocess.run(
                ["pre-commit", "run", "--all-files"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            written = subprocess.run(
                ["contractledger", "format", "--write"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            formatted = source.read_bytes()
            second = subprocess.run(
                ["pre-commit", "run", "--all-files"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            second_bytes = source.read_bytes()
            third = subprocess.run(
                ["pre-commit", "run", "--all-files"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(first.returncode, 1, first.stdout + first.stderr)
        self.assertEqual(written.returncode, 0, written.stdout + written.stderr)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
        self.assertNotEqual(formatted, original.encode("utf-8"))
        self.assertEqual(second_bytes, formatted)
