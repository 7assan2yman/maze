"""Properties of a single maze cell."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Cell:
    """A wall flag and the positive cost of entering the cell."""

    is_wall: bool = False
    cost: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.is_wall, bool):
            raise TypeError("is_wall must be a boolean")
        if isinstance(self.cost, bool) or not isinstance(self.cost, int):
            raise TypeError("cost must be an integer")
        if self.cost <= 0:
            raise ValueError("cost must be positive")
