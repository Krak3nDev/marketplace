# Task 1 audit: does the structure match spec.md, which dependencies are wrong

Method: AST rule 9 (`tests/architecture/ast_rules.py`, "dependencies point inwards") was written first and run against
the unfixed code. It failed with exactly these lines (captured then; the rule and the fixes were committed together in
`4372c13`, so the failing run itself cannot be replayed from a commit):

```
infrastructure/payment_provider.py:13: infrastructure imports marketplace.main.config
infrastructure/persistence/migrations/env.py:10: infrastructure imports marketplace.main.config
infrastructure/persistence/setup.py:9: infrastructure imports marketplace.main.config
presentation/web/cookies.py:6: presentation imports marketplace.infrastructure.session_id_provider
```

The fix went through the rule (a new standard, enforced on every commit and in CI), not by hand only.

## Top-3 wrong dependencies

| # | Dependency | Why it is wrong | Fix | My trail |
|---|---|---|---|---|
| 1 | `infrastructure → main.config` (3 modules) | adapters depended on the composition root, so `main` could not be the only place that wires things; migrations imported the app's entry module | adapter settings `DbConfig`, `PaymentConfig` moved to `infrastructure/config.py`; `main/config.py` only composes them (`4372c13`) | `ai/02` (my prompt: AST linter so agents keep the layers) |
| 2 | `presentation → infrastructure` (session cookie) | the cookie name and the code that reads a request cookie lived in infrastructure, so the web layer depended on an adapter | reading the cookie is the web layer's job: `RequestSessionIdSource` + `SESSION_COOKIE` in `presentation/web/cookies.py`; infrastructure depends on the port `application/common/session_id_source.py` (`4372c13`) | `ai/02` (same rule) |
| 3 | `domain → application` (`UserFactory` imported `TransactionManager` and flushed) | the domain decided about transactions | factory removed; `RegisterUserCommand` owns flush/commit (`64fefef`) | `ai/04` (my prompt: errors as types, invalid-states audit) |

Also removed earlier, found by the invalid-states review (`docs/audit/2026-11-28-invalid-states.md`):
`HTTPException` raised in infrastructure (`64fefef`, now AST rule 6); `pydantic` in the domain factory
(`0c3988d`, AST rule 5).

## Structure vs spec.md

| spec.md / docs/architecture.md says | Structure | Status |
|---|---|---|
| vertical modules users / sellers / catalog / orders (+ payments) | `application/{user,seller,product,category,order}`, matching `domain/entities/*`, routers in `presentation/web/*` | ✔ |
| writes are `*Command` with a `*Request`, outcomes matched | rule 7 has no exemptions since `93c8cf7` | ✔ |
| reads are `*Query` → `TypedDict` | rules 1–4 | ✔ |
| `orders` reads catalog prices and stock, `sellers` decides who ships | `checkout_order.py`, `fulfill_order.py` | ✔ |
| payment only from the provider | `PaymentProvider` port + `ConfirmPaymentCommand` | ✔ |
| `users` gives the current user to everyone | `IdProvider` (application) ← `HTTPIdentityProvider` (infrastructure) ← `RequestSessionIdSource` (presentation) | ✔ after fix 2 |
| order state is a sum type, invalid rows refused | `domain/entities/order/order.py`, CHECKs (`b3ea702`) | ✔ |

Known gap, accepted: a `*Query` in `application` imports `infrastructure.persistence.tables` — the deliberate
CQRS choice (ADR 0002, ADR 0004); rule 9 allows it only for query modules.
