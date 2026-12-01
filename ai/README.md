# AI trail

Work in this repository is done **with AI** (Claude Code, agent mode).
Per the course Definition of Done (with AI), this folder keeps my prompts and my answers
to the AI's clarifying questions in the original language. Spelling, punctuation and typos are corrected,
filler words and repetitions removed; the meaning is unchanged. My review feedback is quoted in the files below
(the original PR pages were removed when the repository was recreated).

| File | Topic |
|---|---|
| `00-import.md` | Importing the existing Marketplace project |
| `01-stack-strict-typing.md` | Stack: uv + ruff + strict mypy for the existing code |
| `02-cqrs-value-objects-hooks.md` | CQRS queries, value objects, int ids, lefthook |
| `03-order-security.md` | Order security: catalog prices, provider-confirmed payment, seller-only fulfil and stats |
| `04-errors-as-types-and-audit-fixes.md` | Errors as types, sum types, audit bug fixes |
| `05-order-states-sum-type.md` | Order states as a sum type (single-table inheritance) |
| `06-catalog-value-objects.md` | Catalog: value objects, typed outcomes, CQRS reads |
| `07-task1-standards-adr-audit.md` | Task 1: standards, ADRs, dependency audit, smoke test |
| `08-task2-business-process-logging.md` | Task 2: business-process id logger, critic fixes, static-data prototype |
| `09-task3-mutation-testing.md` | Task 3: mutation testing, E2E, coverage, an honest mutation report |
| `10-task4-ci-cd.md` | Task 4: CI per gate, conventional commits, Render staging, migrations on start |
| `11-task5-performance.md` | Task 5: load scenarios, baseline and profile, the password-hashing library |
