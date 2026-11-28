# Architecture decision records

MADR format (`standards/adr-template.md`). Numbers are never reused.

| ADR | Decision |
|---|---|
| [0001](0001-python-fastapi-sqlalchemy.md) | Python, FastAPI, SQLAlchemy 2, dishka |
| [0002](0002-cqrs-in-code.md) | CQRS in code, one database |
| [0003](0003-lefthook.md) | Git hooks with lefthook |
| [0004](0004-imperative-mapping-queries-in-application.md) | Imperative mapping; read queries in `application` |
| 0005 | withdrawn on review: order states as single-table inheritance — an implementation detail, kept in `ai/05` |
| [0006](0006-errors-as-types.md) | Errors as types: exceptions only for the global handler |
| 0007 | withdrawn on review: line length 120 — a formatting setting, kept in `ai/02` |
