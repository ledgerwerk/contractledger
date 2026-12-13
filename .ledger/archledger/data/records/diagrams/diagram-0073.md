---
schema_version: 4
id: diagram-0073
kind: diagram
type: diagram
title: Native scan, check, and baseline flow
status: accepted
section: cross_cutting_concepts
order: 20
version: 20
diagram_type: text
caption: Non-importing discovery, validation, and policy-controlled baseline synchronization
related_records:
  - block-0053
  - block-0054
  - runtime-0056
  - runtime-0057
  - strategy-0047
tags: []
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: documents
    reason: Shows ordinary check and explicit baseline command routing.
  - path: contractledger/contracts.py
    role: documents
    reason: Shows source decoding and AST discovery.
  - path: contractledger/baseline.py
    role: documents
    reason: Shows comparison and explicit atomic baseline replacement.
links:
  - rel: relates_to
    target: block-0053
    reason: The diagram describes this component or scenario.
  - rel: relates_to
    target: block-0054
    reason: The diagram describes this component or scenario.
  - rel: relates_to
    target: runtime-0056
    reason: The diagram describes this component or scenario.
  - rel: relates_to
    target: runtime-0057
    reason: The diagram describes this component or scenario.
---

```text
check command
    |-- inspect requested source
    |        `-- UTF-8 read -> AST discovery -> declaration validation --.
    `-- scan complete repository contract set --------------------------+
                                                                         v
                                                            compare with baseline
                                                                         |
                                                            report findings/drift
                                                                         |
                                                            human output or JSON

manual mode:
baseline accept -> human review -> atomic baseline replacement

managed mode:
baseline sync -> source and contract validation -> atomic snapshot write
             -> reload and require clean diff

ordinary check / baseline diff -X-> writes to the baseline
```
