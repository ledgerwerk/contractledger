---
schema_version: 4
id: content-0006
kind: content
type: section
section: runtime_view
title: Runtime View
order: 60
status: accepted
version: 2
body_format: markdown
---

A check loads configuration and scans the requested target. For a targeted check it also scans the repository to compare the complete approved baseline. It validates target symbols and reports source, contract and baseline findings. Baseline acceptance is a separate explicit approval action. See `contractledger/cli.py` and `README.md`.
