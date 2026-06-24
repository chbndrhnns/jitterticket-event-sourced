import pytest

from jitterticket.application.checkpoints import Checkpoint


def test_initial_checkpoint_is_zero() -> None:
    assert Checkpoint.initial().value == 0


def test_checkpoint_with_positive_value_is_valid() -> None:
    assert Checkpoint.of(1).value == 1


def test_checkpoint_with_negative_value_is_invalid() -> None:
    with pytest.raises(ValueError, match="Checkpoint value must be 1 or more"):
        Checkpoint.of(-1)


def test_checkpoint_zero_must_use_initial_factory() -> None:
    with pytest.raises(ValueError, match="use Checkpoint.initial\\(\\) for 0"):
        Checkpoint.of(0)
