---
schema_version: 4
id: content-0011
kind: content
type: section
section: risks_and_technical_debt
title: Risks and Technical Debt
order: 110
status: accepted
version: 4
body_format: markdown
---

Contract syntax validation and baseline stability do not establish implementation correctness. Effects declarations are metadata; conservative AST checks are limited and do not provide complete effect inference or safety guarantees. CrossHair and Hypothesis execute analyzed code, and Hypothesis may import strategy modules and run Pydantic validators. Use trusted targets or an appropriate external sandbox; worker isolation is not security containment. A missing counterexample or passing concrete examples is not proof. See `README.md`.
