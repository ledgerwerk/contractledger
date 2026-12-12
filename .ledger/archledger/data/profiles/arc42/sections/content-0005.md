---
schema_version: 4
id: content-0005
kind: content
type: section
section: building_block_view
title: Building Block View
order: 50
status: accepted
version: 2
body_format: markdown
---

- `contractledger/cli.py` orchestrates commands and output.
- `contractledger/contracts.py` discovers symbols and parses contracts.
- `contractledger/checks.py` validates discovered declarations.
- `contractledger/model.py` defines shared result models.
- `contractledger/config.py` loads repository configuration.
- `contractledger/baseline.py` stores and compares approved contracts.
- `contractledger/runners.py` invokes optional verification tools.
- `contractledger/view.py` renders the terminal dashboard.
