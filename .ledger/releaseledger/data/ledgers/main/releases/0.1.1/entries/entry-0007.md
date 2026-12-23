---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0007
release_version: 0.1.1
kind: added
summary: Added fault-isolated CrossHair and Hypothesis verification with condition-level
  evidence and explicit assurance policies
status: accepted
audience: null
scopes: []
source_refs:
- tl:task-0005
paths:
- contractledger/verification.py
- contractledger/hypothesis_backend.py
- contractledger/hypothesis_worker.py
- contractledger/cli.py
- docs/verification.md
- docs/verification-migration.md
- tests/test_verification.py
- tests/test_cli.py
issues: []
prs: []
sources: []
contributors: []
breaking: false
internal: false
order: 7
---
Structured reports retain backend attempts and coverage gaps per condition. Concrete Hypothesis results are reported as tested evidence, distinct from symbolic confirmation.
