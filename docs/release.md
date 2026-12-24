# Release checklist

This is the maintainer checklist for a ContractLedger release. Do not publish until every applicable gate passes. Build the public artifact from the real Git release tag so `setuptools-scm` produces the intended version.

## Before release

1. Start with a clean Git worktree and reviewed release tag/version.
2. Confirm `contractledger baseline diff --json` is clean and self-checks have no errors or warnings for the configured core.
3. Run ArchLedger strict checks, fail-on-unlinked source tracking, and confirm the generated `docs/architecture.md` is current.
4. Build the Markdown docs with Sphinx warnings treated as errors and review CLI command names/options against the parser.
5. Review and strictly check the ReleaseLedger release and generated `docs/changelog.md`.
6. Run contract formatting, tests, Ruff, strict BasedPyright, package build, and Twine checks.
7. Clean stale build artifacts before producing release artifacts.
8. Install the wheel in an isolated environment, verify all version surfaces, and run the installed CLI smoke project.
9. Publish only after all gates pass.

## ReleaseLedger 0.1.0

The first release has no previous release tag. Use the installed ReleaseLedger's first-release/root syntax; do not fabricate a prior version or release date. Prepare release evidence from the real Git checkout and review entries based on inspected behavior, docs/API impact, changed files, and tests. Do not turn commit subjects into release prose.

For this project, `docs/changelog.md` is the canonical generated changelog. Review and check the release before building it:

```bash
releaseledger release review 0.1.0 --strict --target-file docs/changelog.md
releaseledger release check 0.1.0 --strict --target-file docs/changelog.md
releaseledger changelog build 0.1.0 --dry-run --strict --target-file docs/changelog.md
```

Inspect the rendered section before building the accepted changelog. Do not invent a release date. Keep the 0.1.0 section unreleased until shipment is explicit.

## Reproducible release gate

Run from the real Git repository, not a reconstruction:

```bash
git status --short
git diff --check

archledger --json storage where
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

releaseledger release review 0.1.0 --strict --target-file docs/changelog.md
releaseledger release check 0.1.0 --strict --target-file docs/changelog.md

rm -rf build dist *.egg-info
python -m build
twine check dist/*
```

The ContractLedger self-check must have no validation errors or warnings for the configured core, 100% public contract coverage, and a clean approved baseline.

## Artifact verification

Require exactly one intended `0.1.0` wheel and one source distribution. Install the wheel into a separate virtual environment, outside the source checkout, and check:

```bash
python -m pip install --no-deps dist/contractledger-0.1.0-*.whl
python -c "import importlib.metadata as m, contractledger; print(m.version('contractledger')); print(contractledger.__version__)"
contractledger --version
contractledger capabilities --json
```

Every version probe must report `0.1.0`. In a temporary directory, create a small contracted module and run `init`, `scan --json`, `check --json`, `baseline accept`, `baseline diff --json`, `status --json`, and `view --no-color`. Verify that the installed CLI works without importing the source checkout.

Use optional verification tools only when installed. Run CrossHair only on a trusted, deliberately chosen example. Tag and publish only after the clean-tree and all release gates pass.
