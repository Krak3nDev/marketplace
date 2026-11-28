# 02 — CQRS queries, value objects instead of validators, int ids, lefthook

## My prompt (verbatim)
> validators.py эту валидацюи нужно убрать. там где есть общие валидации по типу name - email - выносится все в value object. и убираем полностью пайдентик и validators как таковые + убираем отедльрный тип identity - он тоже не имеет смысл. у нас будет постгрес айди инкремментальный обычный int. дальше каждая query  должна содержать примрено такое:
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
> \+ json обьект. [`json_shape.py` — pasted in full; committed byte-identical as
> `src/marketplace/application/common/json_shape.py`]
>
> для верификации исользуй не знаю что но проверь что код 1 в1 идентичный. так же для query нужно сделать аст линтер для агентов или чекер в том числе добавить прекомит хук - то что у нас в query импортируется только алхимия https://github.com/Krak3nDev/ad-product/blob/main/backend/tests/architecture/analytics_rules.py можешь посмотреть как в другом проекте это сделано для референса. грубо говоря должен быть подход cqrs

> да и используй lefthook ан е прекомит хук.

## AI's clarifying questions and my answers (verbatim)
- Q: Entities are plain dataclasses mapped imperatively; columns live in
  `infrastructure/persistence/tables`. How do CQRS queries get their columns?
  A: > императивный query в application- для лучшей модульности.грубо говоря вертикальные слои.
- Q: `json_shape.py` has lines up to ~120 chars; repo uses line-length 79 and
  `ruff format` would rewrite it.
  A: > Перевести репо на 120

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

## Follow-ups during the work (verbatim)
> Одно уточнение на потом. «В query импортируется только алхимия» я понимаю как «из внешних библиотек только SQLAlchemy». Внутренние IdProvider, json_shape и исключения разрешены [...] ты правильно понял. [...] да делай.

> id: int = field(init=False) зачем здесь филд? если тут всегда айдшник будет после флаша.

AI answer: a dataclass makes every field a required `__init__` argument; the id
does not exist before flush, so `init=False` keeps it out of the constructor and
SQLAlchemy fills it in. Alternative `id: int | None = None` makes every use Optional.

> так же любые квери должны типизировать что они возвращают конкретный typeddict. нет смысла возвращать json[any] и так далее. поставь вообще так же хук кастомный напиши или в мупу мб есть если нету тайпинга - то это запрещено чтобы ллм не могла протипизировать json[any] или любой тип any[ не конкретный.

Added criteria:
8. Every `*Query.execute()` returns a concrete `TypedDict` (or `list[...]` / `... | None` of one) — AST rule.
9. Explicit `Any` is forbidden by mypy (`disallow_any_explicit`, `disallow_any_decorated`,
   `disallow_any_unimported`); no `dict[str, object]` / `list[dict[...]]` as a query result.

> так же если есть где-то оишкби из инфраструктуры которые рейзаться и мы их ловим в прикладном слое. стоит перевести на то чтобы ошибки описывались в типе. как вот в примере adproduct. там есть 2 типа ошибок: котоорые ловятся в exception handler + те которые мы обарбатываем и такие ловятся через обработку match case. в бизнес логике. . + там где нужно используй sum types. тоже посмотри как это реализовано в ad product. + заспавни агентов ( подумай как прваильно по логическим модулям или как ). чтобы мы проверили принцип invalid states should not be representable. заспавни сколько нужно агентов на сонет 5.5 и упсть прийдут мне с анализом что они нашли. и где есть проблемы.

AI: 5 read-only reviewers (Sonnet), one per module (users/auth, sellers, catalog, orders,
cross-cutting incl. the ad-product error pattern). Consolidated result:
`docs/audit/2026-11-28-invalid-states.md`.

> так же отпарвь агенту исправлять этио шибки: [the 3 order security findings] можешь другому опус 5.5 делегировать

AI: delegated to one Opus agent in its own worktree, branch `fix/order-security`; its trail is `ai/03-order-security.md` on that branch.
