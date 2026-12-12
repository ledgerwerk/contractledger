---
schema_version: 4
id: content-0004
kind: content
type: section
section: solution_strategy
title: Solution Strategy
order: 40
status: accepted
version: 2
body_format: markdown
---

Discovery uses Python AST parsing rather than importing inspected modules. Validation checks contract declarations and configured public API requirements. An explicit approval step records the repository-wide contract payload, and subsequent checks report drift. Symbolic and type analysis remain separate opt-in operations. See `README.md`.
