# 02 — CQRS queries, value objects instead of validators, int ids, lefthook

## My prompt (spelling corrected)
> validators.py — эту валидацию нужно убрать. Там, где есть общие валидации по типу name и email, всё выносится в value object. Убираем полностью pydantic и validators как таковые, плюс убираем отдельный тип identity — он тоже не имеет смысла. У нас будет обычный инкрементальный id Postgres типа int. Дальше: каждая query должна содержать примерно такое:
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
> Для верификации используй что угодно, но проверь, что код идентичен один в один. Также для query нужно сделать AST-линтер или чекер для агентов, в том числе добавить pre-commit хук: в query у нас импортируется только алхимия. Для референса можешь посмотреть, как это сделано в другом проекте: https://github.com/Krak3nDev/ad-product/blob/main/backend/tests/architecture/analytics_rules.py. Грубо говоря, должен быть подход CQRS.

> Да, и используй lefthook, а не pre-commit хук.

## AI's clarifying questions and my answers (spelling corrected)
- Q: Entities are plain dataclasses mapped imperatively; columns live in
  `infrastructure/persistence/tables`. How do CQRS queries get their columns?
  A: > Императивный query в application — для лучшей модульности. Грубо говоря, вертикальные слои.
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

## Follow-ups during the work (spelling corrected)
> Одно уточнение на потом. «В query импортируется только алхимия» я понимаю как «из внешних библиотек только SQLAlchemy». Внутренние IdProvider, json_shape и исключения разрешены [...] Ты правильно понял. [...] Да, делай.

> `id: int = field(init=False)` — зачем здесь field? Ведь тут после flush всегда будет айдишник.

AI answer: a dataclass makes every field a required `__init__` argument; the id
does not exist before flush, so `init=False` keeps it out of the constructor and
SQLAlchemy fills it in. Alternative `id: int | None = None` makes every use Optional.

> Также любые query должны типизировать, что они возвращают конкретный TypedDict. Нет смысла возвращать json[Any] и так далее. Поставь вообще кастомный хук — напиши его, или, может, в mypy такое есть: если нет типизации, то это запрещено, чтобы LLM не могла протипизировать json[Any] или любой неконкретный тип Any.

Added criteria:
8. Every `*Query.execute()` returns a concrete `TypedDict` (or `list[...]` / `... | None` of one) — AST rule.
9. Explicit `Any` is forbidden by mypy (`disallow_any_explicit`, `disallow_any_decorated`,
   `disallow_any_unimported`); no `dict[str, object]` / `list[dict[...]]` as a query result.

> Также, если где-то есть ошибки из инфраструктуры, которые рейзятся, а мы их ловим в прикладном слое, стоит перевести их на описание ошибок в типе, как в примере ad-product. Там есть два типа ошибок: те, которые ловятся в exception handler, и те, которые мы обрабатываем в бизнес-логике через match/case. Плюс там, где нужно, используй sum types — тоже посмотри, как это реализовано в ad-product. Плюс заспавни агентов (подумай, как правильно: по логическим модулям или как-то иначе), чтобы мы проверили принцип «invalid states should not be representable». Заспавни сколько нужно агентов на Sonnet 5.5, и пусть они придут ко мне с анализом: что нашли и где есть проблемы.

AI: 5 read-only reviewers (Sonnet), one per module (users/auth, sellers, catalog, orders,
cross-cutting incl. the ad-product error pattern). Consolidated result:
`docs/audit/2026-11-28-invalid-states.md`.

> Также отправь агенту исправлять эти ошибки: [the 3 order security findings]. Можешь делегировать другому агенту на Opus 5.5.

AI: delegated to one Opus agent in its own worktree, branch `fix/order-security`; its trail is `ai/03-order-security.md` on that branch.
