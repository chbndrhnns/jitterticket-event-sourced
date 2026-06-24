from __future__ import annotations

from dataclasses import dataclass
from typing import Self
from uuid import UUID, uuid4


@dataclass(frozen=True)
class EntityId:
    id: UUID

    @classmethod
    def create_random(cls) -> Self:
        return cls(uuid4())

    @classmethod
    def from_str(cls, value: str) -> Self:
        return cls(UUID(value))

    def __str__(self) -> str:
        return str(self.id)


@dataclass(frozen=True)
class ConcertId(EntityId):
    pass


@dataclass(frozen=True)
class CustomerId(EntityId):
    pass


@dataclass(frozen=True)
class TicketOrderId(EntityId):
    pass
