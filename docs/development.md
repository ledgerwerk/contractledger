# Development

Install development, optional verification, documentation, and release tools from a source checkout:

```bash
python -m pip install -e '.[dev,verify,docs,release]'
```

## Checks

```bash
python -m pytest
ruff check .
basedpyright contractledger
contractledger scan --summary --json
contractledger check --json
contractledger baseline diff --json
python -m sphinx -W -b html docs docs/_build/html
python -m build
twine check dist/*
contractledger view --no-color
```

The packaging smoke test runs only when a wheel already exists in `dist/`. Build the wheel before running pytest when you want that test to execute rather than skip.

Before a clean release build, remove stale artifacts:

```bash
rm -rf build dist *.egg-info
```

On Windows, use the platform equivalent. The release build must be based on the intended Git state so `setuptools-scm` reports the correct version. A metadata fallback from a source reconstruction is not evidence for the public release version.
