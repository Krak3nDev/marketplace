from dataclasses import dataclass, field
from datetime import datetime

from marketplace.domain.entities.user.value_objects import PasswordHash
from marketplace.domain.value_objects import Email, PersonName, Phone


@dataclass
class User:
    id: int = field(init=False)
    first_name: PersonName
    last_name: PersonName
    email: Email
    hashed_password: PasswordHash
    phone: Phone
    registered_at: datetime

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
