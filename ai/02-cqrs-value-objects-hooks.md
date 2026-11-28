# 02 — CQRS queries, value objects instead of validators, int ids, lefthook

## My prompt (lightly edited)
> Валидацию из validators.py нужно убрать: общие проверки (name, email) переходят в value objects. Полностью убираем pydantic и validators, а также отдельный тип identity — он не имеет смысла: id будет обычным инкрементальным int из Postgres. Каждая query должна выглядеть примерно так:
>
> ```python
> from typing import TypedDict
>
> from sqlalchemy import select
> from sqlalchemy.ext.asyncio import AsyncSession
>
> from adproduct.application.common.id_provider import IdProvider
> from adproduct.application.common.json_shape import json_object
> from adproduct.common.error_codes import ErrorCode
> from adproduct.common.exceptions import UnauthenticatedException
> from adproduct.domain.identity.models import UserAccount
>
> __all__ = ["GetSessionQuery", "SessionView"]
>
>
> class SessionView(TypedDict):
>     user_id: str
>     email: str
>     role: str
>
>
> SESSION = json_object(shape=SessionView, user_id=UserAccount.id, email=UserAccount.email, role=UserAccount.role)
>
>
> class GetSessionQuery:
>     def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
>         self._session = session
>         self._id_provider = id_provider
>
>     async def execute(self) -> SessionView:
>         user_id = await self._id_provider.current_user_id()
>         view = (await self._session.scalars(select(SESSION).where(UserAccount.id == user_id))).one_or_none()
>         if view is None:
>             raise UnauthenticatedException(code=ErrorCode.APP_AUTH_REQUIRED, message="Sign in to see the session")
>         return view
> ```
>
> \+ json-объект. [`json_shape.py` — pasted in full; committed byte-identical as
> `src/marketplace/application/common/json_shape.py`]
>
> Проверь любым способом, что код идентичен один в один. Для query нужен AST-линтер для агентов, подключённый в pre-commit хук: в query импортируется только SQLAlchemy. Пример из другого проекта: https://github.com/Krak3nDev/ad-product/blob/main/backend/tests/architecture/analytics_rules.py. Подход — CQRS.

> Да, и используй lefthook, а не pre-commit хук.

## AI's clarifying questions and my answers (lightly edited)
- Q: Entities are plain dataclasses mapped imperatively; columns live in
  `infrastructure/persistence/tables`. How do CQRS queries get their columns?
  A: > Императивные query в application — для модульности, вертикальными слоями.
- Q: `json_shape.py` has lines up to ~120 chars; repo uses line-length 79 and
  `ruff format` would rewrite it.
  A: > Перевести репо на 120.

## Acceptance criteria
1. No `domain/validators.py`; shared rules (name, email, phone, …) live in
   value objects in `domain`. No direct `pydantic` import or dependency in our code.
2. No `Identity` type: ids are plain `int` (Postgres autoincrement).
3. Every read is a `*Query` class in `application/<feature>/`: a `TypedDict`
   view, a module-level `json_object` / `json_list` shape, `execute()` returning
   the view, reading only via `session.scalars(select(<shape>))`.
4. `application/common/json_shape.py` is byte-identical to the pasted file
   (checked with `cmp`, also after formatting and a hooked commit).
5. An AST checker enforces the query rules (only SQLAlchemy query building
   blocks + json_shape inside query modules) and runs in lefthook and CI.
6. Refactored queries return the same data as before (characterization tests).
7. Git hooks via lefthook, not pre-commit.

## Follow-ups during the work (lightly edited)
> Одно уточнение на потом. «В query импортируется только алхимия» я понимаю как «из внешних библиотек только SQLAlchemy». Внутренние IdProvider, json_shape и исключения разрешены [...] Ты правильно понял. [...] Да, делай.

> `id: int = field(init=False)` — зачем здесь field? Ведь тут после flush всегда будет айдишник.

AI answer: a dataclass makes every field a required `__init__` argument; the id
does not exist before flush, so `init=False` keeps it out of the constructor and
SQLAlchemy fills it in. Alternative `id: int | None = None` makes every use Optional.

> Любая query должна возвращать конкретный TypedDict, а не json[Any]. Добавь кастомный хук или найди настройку в mypy, которая запрещает отсутствие типизации, чтобы LLM не могла написать json[Any] или любой другой Any.

Added criteria:
8. Every `*Query.execute()` returns a concrete `TypedDict` (or `list[...]` / `... | None` of one) — AST rule.
9. Explicit `Any` is forbidden by mypy (`disallow_any_explicit`, `disallow_any_decorated`,
   `disallow_any_unimported`); no `dict[str, object]` / `list[dict[...]]` as a query result.

> Если инфраструктурные ошибки рейзятся, а мы ловим их в прикладном слое, переведи их на ошибки в типах, как в ad-product. Там два вида ошибок: одни ловит exception handler, другие бизнес-логика обрабатывает через match/case. Где нужно, используй sum types — посмотри, как это сделано в ad-product. И заспавни агентов на Sonnet 5.5 (сколько нужно; подумай, как разделить — например, по логическим модулям), чтобы проверить принцип «invalid states should not be representable». Пусть вернутся с анализом: что нашли и где проблемы.

AI: 5 read-only reviewers (Sonnet), one per module (users/auth, sellers, catalog, orders,
cross-cutting incl. the ad-product error pattern). Consolidated result:
`docs/audit/2026-11-28-invalid-states.md`.

> Отправь агента исправлять эти ошибки: [the 3 order security findings]. Можно делегировать отдельному агенту на Opus 5.5.

AI: delegated to one Opus agent in its own worktree, branch `fix/order-security`; its trail is `ai/03-order-security.md` on that branch.
