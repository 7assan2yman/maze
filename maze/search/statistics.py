"""Measurements reported by maze search algorithms."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearchStatistics:
    """Immutable exploration counts and optional solution metrics."""

    nodes_discovered: int = 0
    nodes_expanded: int = 0
    path_length: int | None = None
    path_cost: int | None = None

    def __post_init__(self) -> None:
        for name, value, optional in (
            ("nodes_discovered", self.nodes_discovered, False),
            ("nodes_expanded", self.nodes_expanded, False),
            ("path_length", self.path_length, True),
            ("path_cost", self.path_cost, True),
        ):
            if optional and value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a nonnegative integer")
            if value < 0:
                raise ValueError(f"{name} must be nonnegative")

        if (self.path_length is None) != (self.path_cost is None):
            raise ValueError("path_length and path_cost must be provided together")
