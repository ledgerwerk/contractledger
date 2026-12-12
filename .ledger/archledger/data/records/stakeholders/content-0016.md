---
schema_version: 4
id: content-0016
kind: content
type: stakeholder
title: Contract approver and code reviewer
status: accepted
section: introduction_and_goals
order: 40
version: 6
contact: Repository code review process
expectations:
  - Review the complete contract diff and its rationale
  - Distinguish declaration changes from implementation changes
  - Retain repository review as the baseline trust boundary
body_format: markdown
source_refs:
  - path: docs/baselines.md
    role: documents
    reason: Documents baseline review and trust boundaries.
---

The contract approver reviews whether declaration changes are intentional and whether the complete resulting repository contract set should become the new approved baseline.
