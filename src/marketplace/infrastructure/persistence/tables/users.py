from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Table,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import composite

from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import PasswordHash
from marketplace.domain.value_objects import (
    EMAIL_MAX_LENGTH,
    NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    Email,
    PersonName,
    Phone,
)
from marketplace.infrastructure.persistence.tables.base import mapper_registry

HASHED_PASSWORD_LENGTH = 128

users_table = Table(
    "users",
    mapper_registry.metadata,
    Column("user_id", Integer, primary_key=True, autoincrement=True),
    Column("first_name", String(length=NAME_MAX_LENGTH), nullable=False, key="first_name_value"),
    Column("last_name", String(length=NAME_MAX_LENGTH), nullable=False, key="last_name_value"),
    Column("email", String(length=EMAIL_MAX_LENGTH), nullable=False, unique=True, key="email_value"),
    Column("hashed_password", String(HASHED_PASSWORD_LENGTH), nullable=False, key="hashed_password_value"),
    Column(
        "phone",
        String(length=PHONE_MAX_LENGTH),
        nullable=False,
        key="phone_value",
    ),
    Column(
        "registered_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    UniqueConstraint("email_value", name="uq_users_email"),
)

mapper_registry.map_imperatively(
    User,
    users_table,
    properties={
        "id": users_table.c.user_id,
        "first_name": composite(PersonName, users_table.c.first_name_value),
        "last_name": composite(PersonName, users_table.c.last_name_value),
        "email": composite(Email, users_table.c.email_value),
        "hashed_password": composite(PasswordHash, users_table.c.hashed_password_value),
        "phone": composite(Phone, users_table.c.phone_value),
        "registered_at": users_table.c.registered_at,
    },
)
