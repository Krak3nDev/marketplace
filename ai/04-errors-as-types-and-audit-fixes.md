# 04 — Errors as types (ad-product style), sum types, audit bug fixes

## My prompt (spelling corrected; the quoted block is the AI's audit summary I pasted back)
> Аудит «invalid states should not be representable». Полная сводка в docs/audit/2026-11-28-invalid-states.md. Баги из неё я перепроверил вручную по коду, все подтвердились:
> 1. На UnauthorizedError нет обработчика, поэтому любой запрос без сессии или с истёкшей сессией отвечает 500 вместо 401.
> 2. SellerFactory вызывает асинхронные методы без await. Проверки «пользователь существует» и «уже продавец» никогда не срабатывают.
> 3. Таблицы sellers, categories и products не подключены и без миграций. Плюс неверный внешний ключ users.users.id.
> 4. В начальной миграции два uq_users_email с одинаковым именем. Миграцию я не запускал, но по коду, скорее всего, она упадёт.
> 5. server_default="draft" не совпадает с тем, что хранит Enum (DRAFT).
> 6. Класс UpdateSeller лежит в модуле категорий, поэтому эндпоинта обновления категории нет.
> 7. product_repo.remove удаляет класс, а не товар.
>
> Главная проблема с состояниями в заказах: статус, оплата и доставка никак не связаны типами. Можно собрать «оплачен, но paid_at пуст». Агенты предлагают sum type DraftOrder | PendingPaymentOrder | PaidOrder | …. Похожие варианты есть для сессий (Active | Revoked | Expired), продавцов и товаров (Active | Suspended/Archived).
>
> Как сделать ошибки типами, как в ad-product. Агент разобрал этот паттерн:
> - Исключения AppException с ErrorCode остаются только для глобального обработчика: 401, 403, 404, 409, 422 и 500 с логом.
> - Ожидаемые исходы возвращаются sum types из frozen dataclass, например Registered | EmailTaken или Paid | NotPayable. Прикладной слой разбирает их через match и assert_never.
>
> Делай это всё.

## Plan (AI)
- Phase A (now; does not touch what `fix/order-security` is changing): `AppException` + `ErrorCode` +
  problem+json handlers (bug 1); users/auth/sessions as typed outcomes and sum types; bug 4 (migration);
  bugs 6, 7.
- Phase B (after merging `fix/order-security`): orders / sellers / products sum types and typed
  outcomes; bugs 2, 3, 5; remove the legacy `DomainError` / `EntityNotFound`.
- Every bug gets a test that fails before the fix.

## Acceptance criteria
1. Exceptions only for the global handler: `AppException(code: ErrorCode)` subclasses mapped by MRO to
   401/403/404/409/422/502, `InvalidValue` → 422, anything else → 500 + log; RFC 7807 `application/problem+json`.
2. Expected outcomes are returned as unions of frozen dataclasses and handled with `match` + `assert_never`.
3. No `HTTPException` outside `presentation/`.
4. Invalid states from the audit are unrepresentable or derived (e.g. session state from row + `now`).

## Follow-up (spelling corrected)
> `async def execute(self, *, days: int = 30) -> list[DailyRevenueView]:` — на вход всегда должен идти dataclass DTO, как в команде. А на выход — тоже DTO: dataclass или TypedDict. Ну, для query на выход скорее только TypedDict, а в команде — frozen dataclass. Также добавь на это архитектурное линт-правило.

Added criterion 5: every use case is `*Command` / `*Query` with `execute(self, *, request: <Name>Request)`
(a frozen dataclass in the same module); Queries return TypedDicts, Commands frozen dataclasses
(AST rule 7). Order commands and the catalog/seller use cases are on a temporary, explicit
`PENDING_USE_CASE_SHAPE` list until `fix/order-security` is merged (Phase B empties it).

> [PR comment on `class ListMyOrdersRequest` — "No parameters: the orders of the signed-in user."] Где request не нужен, там он и не нужен. Я имел в виду: если есть хотя бы один параметр на вход.

Criterion 5 corrected: `execute(self)` with no input needs no request; any input → exactly one
keyword-only frozen-dataclass `request`. Empty request DTOs removed.

> [question about `PasswordHasher.dummy_hash`] Для чего ты добавил этот метод?
> [after the AI explained the timing oracle and that registration's 409 already reveals taken emails] Второе. Убрать, раз через регистрацию email всё равно перечисляется, и вернуть простой `return InvalidCredentials()`.

## Decisions on the fix/order-security PR — my answers (spelling corrected)
- Merge now or review first? > Сначала сам посмотрю этот PR.
- Stats for a user who is not a seller: zeros or 403? > 403 для не-продавца (Recommended)
- Stock reserved at checkout is held until cancel (no expiry)? > Пока оставить, в спеку как out of scope (Recommended)
