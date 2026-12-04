"""Zero-based grid coordinates use (row, column) order.

Rows increase downward, and columns increase rightward.
"""

Coordinate = tuple[int, int]

# Up, right, down, left.
DIRECTIONS: tuple[Coordinate, ...] = (
    (-1, 0),
    (0, 1),
    (1, 0),
    (0, -1),
)
