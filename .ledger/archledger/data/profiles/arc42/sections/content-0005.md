---
schema_version: 4
id: content-0005
kind: content
type: section
section: building_block_view
title: Building Block View
order: 50
status: accepted
version: 4
body_format: markdown
---

- `contractledger/cli.py` orchestrates commands and output.
- `contractledger/contracts.py` discovers declarations and parses clauses.
- `contractledger/exports.py` resolves statically declared public exports.
- `contractledger/signatures.py` records canonical callable signatures.
- `contractledger/effects.py` validates effect metadata and collects conservative purity facts.
- `contractledger/checks.py` validates discovered declarations.
- `contractledger/model.py` defines shared contract and result models.
- `contractledger/config.py` loads repository configuration.
- `contractledger/baseline.py` stores and compares approved contracts.
- `contractledger/scan_cache.py` maintains disposable per-file scan results.
- `contractledger/runners.py` launches optional CrossHair workers.
- `contractledger/verification.py` aggregates condition-level backend evidence.
- `contractledger/hypothesis_backend.py` and `contractledger/hypothesis_worker.py` implement concrete testing.
- `contractledger/view.py` renders the terminal dashboard.
