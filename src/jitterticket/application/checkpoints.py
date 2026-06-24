from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

StateT = TypeVar("StateT")


@dataclass(frozen=True, order=True)
class Checkpoint:
    value: int

    @classmethod
    def initial(cls) -> Checkpoint:
        return cls(0)

    @classmethod
    def of(cls, value: int | None) -> Checkpoint:
        if value is None:
            return cls.initial()
        if value == 0:
            msg = "Checkpoint value must be 1 or more, or use Checkpoint.initial() for 0."
            raise ValueError(msg)
        if value < 1:
            msg = "Checkpoint value must be 1 or more."
            raise ValueError(msg)
        return cls(value)

    def newer_than(self, other: Checkpoint) -> bool:
        return self.value > other.value


@dataclass(frozen=True)
class Checkpointed(Generic[StateT]):
    state: StateT
    checkpoint: Checkpoint
