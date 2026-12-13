---
schema_version: 4
id: content-0006
kind: content
type: section
section: runtime_view
title: Runtime View
order: 60
status: accepted
version: 3
body_format: markdown
---

A check loads configuration and scans the requested target. For a targeted check it also scans the repository to compare the complete configured baseline snapshot. It validates target symbols and reports source, contract, and baseline findings without changing the snapshot. In manual mode, baseline acceptance is a separate explicit approval action. In managed mode, explicit `baseline sync` validates before writing; check and diff remain read-only. See `contractledger/cli.py` and `README.md`.
