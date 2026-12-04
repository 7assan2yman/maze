"""Individual steps performed by maze search algorithms."""

from dataclasses import dataclass
from enum import StrEnum

from maze.coordinates import Coordinate


class SearchEventType(StrEnum):
    DISCOVERED = "discovered"
    EXPANDED = "expanded"
    GOAL_FOUND = "goal_found"


@dataclass(frozen=True, slots=True)
class SearchEvent:
    """A search operation associated with one grid coordinate."""

    event_type: SearchEventType
    position: Coordinate

    def __post_init__(self) -> None:
        if not isinstance(self.event_type, SearchEventType):
            raise TypeError("event_type must be a SearchEventType member")
        if not isinstance(self.position, tuple) or len(self.position) != 2:
            raise TypeError("position must be a tuple of two integers")
        if any(
            isinstance(index, bool) or not isinstance(index, int)
            for index in self.position
        ):
            raise TypeError("position must be a tuple of two integers")
