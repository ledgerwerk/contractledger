from __future__ import annotations

import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "tools" / "check_release_artifacts.py"


def _metadata(version: str) -> bytes:
    return (
        "Metadata-Version: 2.4\n"
        "Name: contractledger\n"
        f"Version: {version}\n"
        "Requires-Python: >=3.11\n\n"
    ).encode()


def _write_artifacts(
    root: Path,
    version: str,
    *,
    metadata_version: str | None = None,
    ledger_member: bool = False,
) -> Path:
    metadata_version = version if metadata_version is None else metadata_version
    wheel = root / f"contractledger-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            f"contractledger-{version}.dist-info/METADATA",
            _metadata(metadata_version),
        )

    sdist = root / f"contractledger-{version}.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        payloads = {f"contractledger-{version}/PKG-INFO": _metadata(metadata_version)}
        if ledger_member:
            payloads[f"contractledger-{version}/.ledger/events.json"] = b"private state"
        for name, payload in payloads.items():
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    return root


class ReleaseArtifactCheckerTests(unittest.TestCase):
    def run_checker(self, dist_dir: Path, tag: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CHECKER), "--tag", tag, "--dist-dir", str(dist_dir)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_accepts_exactly_matching_tag_and_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dist = _write_artifacts(Path(temporary_directory), "0.2.0")
            result = self.run_checker(dist, "v0.2.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("verified", result.stdout)

    def test_rejects_artifacts_for_another_version(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dist = _write_artifacts(Path(temporary_directory), "0.2.0")
            result = self.run_checker(dist, "v0.2.1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wheel filename version", result.stderr)

    def test_rejects_metadata_that_disagrees_with_filenames(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dist = _write_artifacts(
                Path(temporary_directory),
                "0.2.0",
                metadata_version="0.2.1",
            )
            result = self.run_checker(dist, "v0.2.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("metadata version", result.stderr)

    def test_rejects_ledger_state_in_source_archive(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dist = _write_artifacts(Path(temporary_directory), "0.2.0", ledger_member=True)
            result = self.run_checker(dist, "v0.2.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".ledger/events.json", result.stderr)

    def test_rejects_extra_files_that_would_be_uploaded(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dist = _write_artifacts(Path(temporary_directory), "0.2.0")
            (dist / "unexpected.whl").touch()
            result = self.run_checker(dist, "v0.2.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("contains files other than", result.stderr)
