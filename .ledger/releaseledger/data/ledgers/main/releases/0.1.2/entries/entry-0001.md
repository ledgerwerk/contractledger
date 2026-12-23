---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0001
release_version: 0.1.2
kind: added
summary: Added isolated CrossHair and Hypothesis verification with per-condition evidence,
  fallback, and assurance policies
status: accepted
audience: null
scopes: []
source_refs:
- git:85906ad1328d1170bfff86fcc445a7130cd8c3d95c9e7f45caa42b3cc7f3ffc4
paths:
- .ledger/archledger/data/document-state.json
- .ledger/archledger/data/profiles/arc42/sections/content-0001.md
- .ledger/archledger/data/profiles/arc42/sections/content-0002.md
- .ledger/archledger/data/profiles/arc42/sections/content-0003.md
- .ledger/archledger/data/profiles/arc42/sections/content-0005.md
- .ledger/archledger/data/profiles/arc42/sections/content-0009.md
- .ledger/archledger/data/profiles/arc42/sections/content-0010.md
- .ledger/archledger/data/profiles/arc42/sections/content-0011.md
- .ledger/archledger/data/records/building_blocks/block-0050.md
- .ledger/archledger/data/records/building_blocks/block-0051.md
- .ledger/archledger/data/records/building_blocks/block-0055.md
- .ledger/archledger/data/records/constraints/constraint-0035.md
- .ledger/archledger/data/records/decisions/adr-0061.md
- .ledger/archledger/data/records/diagrams/diagram-0072.md
- .ledger/archledger/data/records/quality_goals/quality-0020.md
- .ledger/archledger/data/records/requirements/content-0028.md
- .ledger/archledger/data/records/risks/risk-0066.md
- .ledger/archledger/data/records/runtime/runtime-0058.md
- .ledger/archledger/data/records/stakeholders/content-0014.md
- .ledger/archledger/data/records/strategy/strategy-0045.md
- .ledger/archledger/data/source-state.json
- .ledger/releaseledger/data/ledgers/main/events/events.jsonl
- .ledger/releaseledger/data/ledgers/main/releases/0.1.1/entries/entry-0007.md
- .ledger/releaseledger/data/ledgers/main/releases/0.1.1/release.md
- README.md
- contractledger/cli.py
- contractledger/hypothesis_backend.py
- contractledger/hypothesis_worker.py
- contractledger/runners.py
- contractledger/skills/contractledger/SKILL.md
- contractledger/skills/contractledger/references/pydantic-verification.md
- contractledger/verification.py
- docs/architecture.md
- docs/changelog.md
- docs/cli.md
- docs/index.md
- docs/machine-interface.md
- docs/security.md
- docs/verification-migration.md
- docs/verification.md
- pyproject.toml
- skills/contractledger/SKILL.md
- skills/contractledger/references/pydantic-verification.md
- tests/test_cli.py
- tests/test_packaging.py
- tests/test_verification.py
issues: []
prs: []
sources:
- git:85906ad1328d1170bfff86fcc445a7130cd8c3d95c9e7f45caa42b3cc7f3ffc4
contributors:
- '@holgern'
breaking: false
internal: false
order: 1
---
