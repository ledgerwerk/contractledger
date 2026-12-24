---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0001
release_version: 0.1.3
kind: added
summary: Added contract formatting with check, diff, and write modes and Ruff-aware
  line limits
status: accepted
audience: null
scopes: []
source_refs:
- git:9c0fb68908d7bc75b3f5a2534f0c01b5eddb460d3d9561a9f127397a0b19514a
paths:
- .github/workflows/pre-commit.yml
- .github/workflows/tests.yml
- .ledger/contractledger/baseline.json
- .ledger/contractledger/config.toml
- .pre-commit-config.yaml
- README.md
- contractledger/baseline.py
- contractledger/checks.py
- contractledger/cli.py
- contractledger/config.py
- contractledger/contracts.py
- contractledger/format_policy.py
- contractledger/formatting.py
- contractledger/model.py
- contractledger/scan_cache.py
- contractledger/skills/contractledger/SKILL.md
- contractledger/verification.py
- contractledger/view.py
- docs/agent-workflow.md
- docs/baselines.md
- docs/cli.md
- docs/configuration.md
- docs/contracts.md
- docs/development.md
- docs/formatting.md
- docs/index.md
- docs/machine-interface.md
- docs/release.md
- docs/verification-migration.md
- docs/verification.md
- pyproject.toml
- skills/contractledger/SKILL.md
- tests/test_baseline.py
- tests/test_cli.py
- tests/test_config.py
- tests/test_contracts.py
- tests/test_format_policy.py
- tests/test_formatting.py
- tests/test_formatting_cli.py
- tests/test_precommit_formatting.py
- tests/test_verification.py
issues: []
prs: []
sources:
- git:9c0fb68908d7bc75b3f5a2534f0c01b5eddb460d3d9561a9f127397a0b19514a
contributors:
- '@holgern'
breaking: false
internal: false
order: 1
---
