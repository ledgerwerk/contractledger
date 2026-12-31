from __future__ import annotations

import argparse
import sys
import tarfile
import zipfile
from email.parser import Parser
from pathlib import Path, PurePosixPath

from packaging.requirements import Requirement
from packaging.utils import parse_sdist_filename, parse_wheel_filename
from packaging.version import Version


def _metadata(message: str, expected: Version, artifact: Path) -> None:
    metadata = Parser().parsestr(message)
    if metadata.get("Name") != "contractledger":
        raise ValueError(f"{artifact.name} has unexpected package name")
    version = metadata.get("Version")
    if version is None or Version(version) != expected:
        raise ValueError(f"{artifact.name} metadata version does not match v{expected}")
    if metadata.get("Requires-Python") != ">=3.11":
        raise ValueError(f"{artifact.name} does not declare Python >=3.11")
    requirements = metadata.get_all("Requires-Dist", []) or []
    if any(Requirement(item).name.lower() == "tomli" for item in requirements):
        raise ValueError(f"{artifact.name} still requires tomli")


def _check_members(names: list[str], artifact: Path) -> None:
    for name in names:
        parts = PurePosixPath(name).parts
        if ".ledger" in parts or "write.lock" in parts or name.endswith(".bak"):
            raise ValueError(f"{artifact.name} contains private or generated member {name}")


def check_artifacts(dist_dir: Path, tag: str) -> tuple[Path, Path]:
    if not tag.startswith("v"):
        raise ValueError("release tag must start with 'v'")
    expected_text = tag[1:]
    expected = Version(expected_text)
    if str(expected) != expected_text:
        raise ValueError(f"release tag version is not canonical: {tag}")

    wheels = sorted(dist_dir.glob("contractledger-*.whl"))
    sdists = sorted(dist_dir.glob("contractledger-*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError(
            "dist must contain exactly one ContractLedger wheel and one source distribution"
        )
    wheel, sdist = wheels[0], sdists[0]
    entries = {path.name for path in dist_dir.iterdir()}
    if entries != {wheel.name, sdist.name}:
        raise ValueError("dist contains files other than the two checked release artifacts")

    if parse_wheel_filename(wheel.name)[1] != expected:
        raise ValueError(f"wheel filename version does not match {tag}")
    if parse_sdist_filename(sdist.name)[1] != expected:
        raise ValueError(f"source distribution filename version does not match {tag}")

    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata_names = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(metadata_names) != 1:
            raise ValueError(f"{wheel.name} must contain exactly one METADATA file")
        _check_members(names, wheel)
        _metadata(archive.read(metadata_names[0]).decode("utf-8"), expected, wheel)

    with tarfile.open(sdist, "r:gz") as archive:
        members = archive.getmembers()
        metadata_members = [
            member
            for member in members
            if len(PurePosixPath(member.name).parts) == 2
            and PurePosixPath(member.name).name == "PKG-INFO"
        ]
        if len(metadata_members) != 1:
            raise ValueError(f"{sdist.name} must contain exactly one PKG-INFO file")
        _check_members([member.name for member in members], sdist)
        metadata_file = archive.extractfile(metadata_members[0])
        if metadata_file is None:
            raise ValueError(f"{sdist.name} PKG-INFO cannot be read")
        _metadata(metadata_file.read().decode("utf-8"), expected, sdist)

    return wheel, sdist


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check release artifacts against a published Git tag."
    )
    parser.add_argument("--tag", required=True, help="published release tag, for example v0.2.0")
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    args = parser.parse_args()
    try:
        wheel, sdist = check_artifacts(args.dist_dir, args.tag)
    except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as exc:
        print(f"release artifact check failed: {exc}", file=sys.stderr)
        return 1
    print(f"verified {wheel.name} and {sdist.name} against {args.tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
