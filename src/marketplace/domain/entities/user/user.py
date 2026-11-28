from dataclasses import dataclass, field
from datetime import datetime

from marketplace.domain.entities.user.value_objects import Phone


@dataclass
class User:
    id: int = field(init=False)
    first_name: str
    last_name: str
    email: str
    hashed_password: str
    phone: Phone
    registered_at: datetime

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
