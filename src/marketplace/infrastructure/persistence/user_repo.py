from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.user import User
from marketplace.domain.value_objects import Email
from marketplace.infrastructure.persistence.base_repo import Repository
from marketplace.infrastructure.persistence.tables.users import users_table


class SQLUserRepository(Repository[User], UserRepository):
    model = User

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def by_id(self, user_id: int) -> User | None:
        user: User | None = await self._session.get(self.model, user_id)
        return user

    async def by_email(self, email: Email) -> User | None:
        stmt = select(self.model).where(users_table.c.email_value == email.value)
        user: User | None = await self._session.scalar(stmt)
        return user

    async def is_email_unique(self, email: Email) -> bool:
        stmt = select(self.model).where(users_table.c.email_value == email.value)
        return (await self._session.scalar(stmt)) is None
