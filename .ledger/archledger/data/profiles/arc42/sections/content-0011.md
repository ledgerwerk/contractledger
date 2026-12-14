---
schema_version: 4
id: content-0011
kind: content
type: section
section: risks_and_technical_debt
title: Risks and Technical Debt
order: 110
status: accepted
version: 3
body_format: markdown
---

Contract syntax validation and baseline stability do not establish implementation correctness. Effects declarations are metadata; conservative AST checks are limited and do not provide complete effect inference or safety guarantees. CrossHair may execute analyzed code and requires trusted targets or an external sandbox; absence of a counterexample is not proof. See `README.md`.
