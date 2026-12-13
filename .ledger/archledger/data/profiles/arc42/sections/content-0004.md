---
schema_version: 4
id: content-0004
kind: content
type: section
section: solution_strategy
title: Solution Strategy
order: 40
status: accepted
version: 3
body_format: markdown
---

Discovery uses Python AST parsing rather than importing inspected modules. Validation checks contract declarations and configured public API requirements. Baseline behavior is selected explicitly by repository configuration: manual mode requires a human-reviewed acceptance, while managed mode provides validated synchronization of the generated repository-wide snapshot. Scan, check, and diff remain read-only in both modes. Symbolic and type analysis remain separate opt-in operations. See `README.md`.
