# Development

Install development, optional verification, documentation, and release tools from a source checkout:

```bash
python -m pip install -e '.[dev,verify,docs,release]'
```

Install `pre-commit` separately when you want to run the repository hooks locally. The hook environment must also have the editable `contractledger` command available.

The optional testmon and coverage integrations can be added when exercising incremental selection:

```bash
python -m pip install -e '.[incremental]'
```

## Checks

```bash
python -m pytest
contractledger format --check
ruff check .
ruff format --check .
basedpyright contractledger
contractledger scan --summary --json
contractledger effects scan --json
contractledger check --json
contractledger baseline diff --json
pre-commit run --all-files
python -m sphinx -W -b html docs docs/_build/html
python -m build
twine check dist/*
contractledger view --no-color
```

The ContractLedger formatting hook is check-only. Other pre-commit hooks may modify files. Review any resulting diff and rerun affected checks until a second complete run is clean. Use `contractledger format --write` only as an explicit repair action; it never changes baselines. See [Contract formatting](formatting.md) for its policy and safety behavior.

The packaging smoke test runs only when a wheel already exists in `dist/`. Build the wheel before running pytest when you want that test to execute rather than skip.

Before a clean release build, remove stale artifacts:

```bash
rm -rf build dist *.egg-info
```

On Windows, use the platform equivalent. The release build must be based on the intended Git state so `setuptools-scm` reports the correct version. A metadata fallback from a source reconstruction is not evidence for the public release version.
