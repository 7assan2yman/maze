"""Final outcomes of maze search algorithms."""

from dataclasses import dataclass

from maze.coordinates import Coordinate


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Whether a search found a path, and its ordered coordinates."""

    found: bool
    path: tuple[Coordinate, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.found, bool):
            raise TypeError("found must be a boolean")
        if not isinstance(self.path, tuple):
            raise TypeError("path must be a tuple")

        for coordinate in self.path:
            if not isinstance(coordinate, tuple) or len(coordinate) != 2:
                raise TypeError("path coordinates must be tuples of two integers")
            if any(
                isinstance(index, bool) or not isinstance(index, int)
                for index in coordinate
            ):
                raise TypeError("path coordinates must be tuples of two integers")

        if self.found and not self.path:
            raise ValueError("a found path must be nonempty")
        if not self.found and self.path:
            raise ValueError("an unsuccessful search must have an empty path")
