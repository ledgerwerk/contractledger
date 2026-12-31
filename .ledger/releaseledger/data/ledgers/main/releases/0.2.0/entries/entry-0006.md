---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0006
release_version: 0.2.0
kind: fixed
summary: Fixed runtime audit observation and evidence storage on Windows
status: accepted
audience: null
scopes: []
source_refs:
- git:cf3112d03ee2604717f91d3dace812fb4e812dd587cb31f11e166ddb96434d34
paths:
- contractledger/runtime.py
- contractledger/evidence.py
- contractledger/verification_cache.py
- tests/test_runtime.py
issues: []
prs: []
sources:
- git:cf3112d03ee2604717f91d3dace812fb4e812dd587cb31f11e166ddb96434d34
contributors:
- '@holgern'
breaking: false
internal: false
order: 6
---
