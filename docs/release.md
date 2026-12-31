# Release checklist

This checklist is version-independent. Do not publish until every applicable gate passes. Build and verify public artifacts from the exact Git release tag so `setuptools-scm` supplies the intended version. Never treat a local or untagged development build as a release artifact.

## Before the release tag

1. Reconcile release history first. A planned release is not a shipped release. Resolve planned, canceled, or drifted records before preparing a successor, and derive its predecessor from shipped tags only.
2. Start from a reviewed candidate commit and a clean tracked worktree. Confirm the intended tag and its predecessor are the actual shipped release tags.
3. Confirm `contractledger check --json` and `contractledger baseline diff --json` pass, self-checks have no errors or warnings, and public contract coverage is 100 percent.
4. Run ArchLedger strict checks and fail-on-unlinked source tracking. Regenerate and compare `docs/architecture.md`.
5. Build the Markdown docs with Sphinx warnings treated as errors and compare CLI documentation with the parser.
6. Review and strictly check the ReleaseLedger release and generated `docs/changelog.md`. Keep it unreleased and do not invent a date until shipment is explicit.
7. Run contract formatting, the full test suite on Python 3.11 and newer supported lanes, Ruff, strict BasedPyright, package tests, and Twine checks.
8. Check artifacts in a fresh temporary output directory. Do not delete or reuse an existing `dist/` directory.

## ReleaseLedger

Use the intended version without a `v` prefix for ReleaseLedger commands. The recorded `previous_version` must be the last shipped release, not an earlier planned release. Resolve planned, canceled, or drifted records before preparing a successor. This repository uses `docs/changelog.md` as its canonical generated changelog.

```bash
: "${VERSION:?set VERSION to the intended release version without the v prefix}"
releaseledger release review "$VERSION" --strict --target-file docs/changelog.md
releaseledger release check "$VERSION" --strict --target-file docs/changelog.md
releaseledger changelog build "$VERSION" --dry-run --strict --unreleased --output docs/changelog.md
```

Inspect the rendered section before building. Preserve existing historical sections and entries. ReleaseLedger git audit evidence is commit-based, so do not claim uncommitted changes are covered by a release snapshot. Reconcile the snapshot after the candidate changes are committed and before tagging.

The 0.1.0 section in the changelog is historical. Its first-release/root syntax applies only because 0.1.0 had no predecessor. Do not reuse that syntax for later releases.

## Reproducible pre-tag checks

Run from the real Git repository:

```bash
git status --short
git diff --check

archledger --json status
archledger --json check --strict
archledger --json source changed --fail-on-unlinked
archledger build --format markdown
git diff --exit-code -- docs/architecture.md

contractledger scan --json
contractledger check --json
contractledger baseline diff --json
contractledger status --json
contractledger view --no-color
contractledger format --check
ruff check .
ruff format --check .
basedpyright contractledger
python -m pytest
python -m sphinx -W -b html docs docs/_build/html
```

The ContractLedger self-check must have no validation errors or warnings for the configured core, 100 percent public contract coverage, and a clean approved baseline. Do not accept or rewrite the baseline as a release shortcut.

## Verify artifacts from the actual tag

Check out the exact release tag before building. Use a fresh output directory so stale artifacts cannot be uploaded:

```bash
: "${VERSION:?set VERSION to the intended release version without the v prefix}"
TAG="v${VERSION}"
OUT=$(mktemp -d)
test "$(git describe --exact-match --tags HEAD)" = "$TAG"
python -m build --outdir "$OUT"
python tools/check_release_artifacts.py --tag "$TAG" --dist-dir "$OUT"
python -m twine check "$OUT"/*
CONTRACTLEDGER_DIST_DIR="$OUT" python -m pytest tests/test_packaging.py
```

The artifact checker requires one wheel and one source distribution, matching filenames and metadata, Python `>=3.11`, and no `.ledger` state or backups. The packaging test installs the wheel outside the checkout and checks metadata, module, CLI, capabilities, and the CLI smoke project. Only upload the exact checked artifacts. The GitHub publish workflow repeats the tag and artifact checks before uploading to PyPI.

Do not publish until the clean-tree, release-history, documentation, test, artifact, and version checks all pass. If any gate is unavailable, state why and leave publication pending.
