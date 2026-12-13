---
schema_version: 4
id: diagram-0072
kind: diagram
type: diagram
title: System context and trust boundaries
status: accepted
section: cross_cutting_concepts
order: 10
version: 21
diagram_type: text
caption:
  ContractLedger actors, repository baseline policy, source, and optional external
  verifiers
related_records:
  - block-0050
  - block-0051
  - block-0055
  - context-0037
  - context-0041
  - context-0042
  - context-0043
tags: []
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: documents
    reason: Shows the CLI entry and command output boundary.
  - path: contractledger/runners.py
    role: documents
    reason: Shows optional external verifier subprocesses.
  - path: docs/security.md
    role: documents
    reason: Shows the target-code execution trust boundary.
links:
  - rel: relates_to
    target: block-0050
    reason: The diagram describes this product boundary or interaction.
  - rel: relates_to
    target: block-0051
    reason: The diagram describes this product boundary or interaction.
  - rel: relates_to
    target: block-0055
    reason: The diagram describes this product boundary or interaction.
  - rel: relates_to
    target: runtime-0058
    reason: The diagram describes this product boundary or interaction.
---

```text
Developer / coding agent ----.                    .----> JSON and exit status
                              \                  /
CI ---------------------------> ContractLedger CLI ----> Human dashboard
                                      |  |  |
                                      |  |  `----> Repository configuration
                                      |  `-------> Repository contract snapshot
                                      `----------> Repository Python source
                                      |
                                      `-- optional external processes
                                          CrossHair (may execute target code)
                                          BasedPyright
```
