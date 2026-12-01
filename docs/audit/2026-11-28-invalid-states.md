# Audit: "make invalid states unrepresentable" (2026-11-28)

Five read-only AI reviewers (Claude Sonnet), one per logical module, on branch `task1/foundation` at `be515e8`.
Items marked ✔ were re-checked by hand against the code; the rest are the reviewers' findings, not yet verified.

## Bugs (fix first)

| # | Where | What | Status |
|---|---|---|---|
| B1 | `main/web_errors.py` | `UnauthorizedError` (no / expired session, unknown email at login) has no handler → **HTTP 500 instead of 401** | ✔ |
| B2 | `domain/entities/seller/factory.py:28,36` | async repo calls without `await` → "user exists" / "already a seller" checks never fire | ✔ |
| B3 | `tables/sellers.py` | FK `users.users.id` (should be `users.user_id`); sellers/categories/products tables not imported at startup and **no migration** | ✔ |
| B4 | `migrations/versions/098ffa38f75e_init.py:39-40` | two `UniqueConstraint("email")` with the same name `uq_users_email` → upgrade likely fails | ✘ refuted: `alembic upgrade head` on an empty DB succeeds (`test_alembic_upgrade_head_on_empty_database`) |
| B5 | `tables/orders.py:32,38,46` | `server_default=OrderStatus.DRAFT.value` = `"draft"`, but `Enum(native_enum=False)` stores names (`DRAFT`) → a row created by the default can't be loaded | ✔ |
| B6 | `infrastructure/persistence/product_repo.py:53` | `session.delete(self.model)` deletes the class, not the product (unused yet) | ✔ |
| B7 | `application/category/update.py:17` | class named `UpdateSeller` (copy-paste); not wired in DI/router → no category update endpoint | ✔ |
| B8 | `infrastructure/auth.py` | login looks up the raw email (not normalized by `Email`) → `a@Example.com` can't log in; missing user → 500 vs wrong password → 401 (user enumeration); `HTTPException` raised in infrastructure | |
| B9 | sellers / categories / products routers | no authentication/ownership: anyone can update any seller profile, create a seller for another user (`user_id` from body), create/delete categories | |
| B10 | `domain/entities/user/value_objects.py` | `Password` allows 128 chars, bcrypt uses 72 bytes | |
| B11 | orders | no row lock / version on `by_id` → concurrent `/pay` + `/cancel` both pass the status check; `transaction_id` not unique | |
| B12 | everywhere | `IntegrityError` (unique races: email, seller per user) not handled → 500 | ✔ fixed in `f76f8b4` (`tests/integration/test_unique_races.py`) |

Security issues in orders (client price, client-confirmed payment, unscoped stats) are being fixed separately on `fix/order-security`.

## Invalid states the types allow

### Orders (richest)
- `Order.status` is independent of `payment.status`, `paid_at`, `transaction_id`, `delivery.status`, `tracking_number`: e.g. `status=PAID, payment=PENDING, paid_at=None`; `DRAFT` with a tracking number; `FULFILLED` with delivery `PENDING`. No DB CHECKs either.
- `Payment(status=PENDING, transaction_id="x", paid_at=now)`, `Delivery(DELIVERED, delivered_at=None)` are constructible; `FAILED`, `REFUNDED`, `DELIVERED` are dead states (no transition reaches them).
- `OrderItem` defaults `product_id=None, quantity=0, price=0, title=""`; mutable; money is bare `Decimal` (no `Money`, `_money` duplicated, no upper bound vs `Numeric(10,2)`).
- Transitions: `mark_paid` from `DRAFT`, empty order payable, `add_item` allowed in `PENDING_PAYMENT`/`CANCELLED`, fulfil without tracking.
- Proposed model: `Order = DraftOrder | PendingPaymentOrder | PaidOrder | FulfilledOrder | CancelledOrder`, transitions as functions returning the next type (`pay(PendingPaymentOrder, ...) -> PaidOrder`); `Payment = Unpaid | Paid(tx, paid_at)`, `Delivery = NotShipped | Shipped(tracking, at) | Delivered(...)`. Persist as one flat row + `to_domain(row)` via `match row.status`, plus DB CHECKs (`(status='PAID') = (paid_at IS NOT NULL AND transaction_id IS NOT NULL)`).
- Read models: `status: str` → `Literal[...]`; `total_amount`/`revenue: float` lose precision (string or Decimal).

### Users / sessions
- `Session`: `revoked_at` / `expires_at` independent; liveness checked in infrastructure (`revoked_at or expires_at <= now`). → `ActiveSession | RevokedSession | ExpiredSession`; one `now` instead of `created_at` + `now`; `SessionId`, `UserAgent`, `IpAddress` value objects (User-Agent > 256 chars → DB error).
- `hashed_password: str` interchangeable with a plain password → `PasswordHash`; `hash(Password) -> PasswordHash`.
- `IdProvider.get_current_user_id() -> int` really means "int or raises" → `Authenticated(user_id) | Anonymous`.
- `Email` lowercases only the domain; `A@x.com` and `a@x.com` are two users.

### Sellers
- `is_active: bool` + "delete = deactivate": an inactive seller can still be edited and blocks re-creation → `ActiveSeller | SuspendedSeller(reason, at)`.
- `store_name`, `contact_info`, ... are bare `str` (empty passes the domain; only a DB CHECK → 500) → `StoreName`, `ContactInfo`, ...; entity vs table drift (`store_logs` mapped but not in the entity, nullable columns vs required `str`).
- `UpdateSellerRequest` uses `None` for "don't change" → can't clear a field; `DeleteSeller` not wired.

### Catalog
- `Product(price=-5, discount=150, stock_quantity=-1, name="")` constructible; invariants only in `change_*` → `Money`, `DiscountPercent`, `StockQuantity`, `ProductName`, `CategoryName` value objects.
- `is_active: bool` → `ActiveProduct | ArchivedProduct`; archived products are editable, list exposes them with `is_active=false`.
- `Category.parent_category_id: int | None` checks only self-parent, not cycles → `RootCategory | ChildCategory(parent)`; `description: None` vs `""`.
- Raw `int` ids are interchangeable (`owner_id`, `category_id`, `seller_id`) → `NewType` ids.

### Cross-cutting
- `id: int = field(init=False)` is unset before flush (reviewers suggest `NewX` without id vs `X` with id).
- `DbConfig` accepts empty strings / any port; missing env var → raw `KeyError`.
- Flush/commit ownership blurred: domain `UserFactory` imports application `TransactionManager` and flushes; presentation `auth.py` commits; no rollback.
- Dependency direction: domain → application (`user/factory.py:4`), infrastructure → main (`persistence/setup.py`, `migrations/env.py`), presentation → infrastructure (`web/auth.py`), infrastructure → fastapi (`auth.py`). (application → infrastructure tables for `*Query` is allowed by design.)

## Error flow (target, after ad-product)
- Exceptions only for the global handler: an `AppException` hierarchy with `code: ErrorCode` (`NotFound`, `Conflict`, `AccessDenied`, `Unauthenticated`, `Validation`, `Infrastructure`), mapped by MRO in `main/web_errors.py`, RFC 7807 problem responses; `InvalidValue` from value objects; unexpected errors → 500 + log.
- Expected outcomes returned as sum types of frozen `kw_only` dataclasses and handled with `match` + `assert_never`, e.g. `Registered | EmailTaken`, `Authenticated | InvalidCredentials`, `Created | NotASeller | CategoryNotFound`, `Paid | NotPayable | AlreadyPaid`.
- Today: every expected outcome is a raised `DomainError`/`EntityNotFound` distinguished only by message; "not yours" → 409 while "not found" → 404 (existence oracle); validation-ish `DomainError`s → 409.
