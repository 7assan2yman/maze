"""End-to-end contracts shared by the five maze search algorithms."""

import unittest

from maze.cell import Cell
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost
from maze.search.dfs import DepthFirstSearch
from maze.search.events import SearchEvent, SearchEventType
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch


ALGORITHMS = (
    ("BFS", BreadthFirstSearch),
    ("DFS", DepthFirstSearch),
    ("UCS", UniformCostSearch),
    ("Greedy", GreedyBestFirstSearch),
    ("A*", AStarSearch),
)


def weighted_comparison_maze() -> Maze:
    maze = Maze(2, 3)
    maze.set_endpoints((0, 0), (0, 2))
    maze.set_cost((0, 1), 9)
    return maze


def relocated_weighted_maze() -> Maze:
    maze = Maze(3, 4)
    maze.set_endpoints((0, 1), (2, 2))
    maze.set_wall((1, 1))
    maze.set_cost(maze.start, 9)
    maze.set_cost((0, 2), 6)
    maze.set_cost((2, 1), 3)
    maze.set_cost(maze.goal, 5)
    return maze


class TestSearchAlgorithmsIntegration(unittest.TestCase):
    def assert_result_contract(self, maze: Maze, result: SearchResult) -> None:
        self.assertIsInstance(result, SearchResult)
        self.assertIsInstance(result.statistics, SearchStatistics)
        self.assertIsInstance(result.events, tuple)
        self.assertTrue(result.events)
        self.assertEqual(
            result.events[0], SearchEvent(SearchEventType.DISCOVERED, maze.start)
        )

        discovered = set()
        expanded = set()
        goal_events = 0
        for index, event in enumerate(result.events):
            self.assertIsInstance(event, SearchEvent)
            self.assertFalse(maze.get_cell(event.position).is_wall)
            if event.event_type is SearchEventType.DISCOVERED:
                self.assertNotIn(event.position, discovered)
                discovered.add(event.position)
            elif event.event_type is SearchEventType.EXPANDED:
                self.assertIn(event.position, discovered)
                self.assertNotIn(event.position, expanded)
                self.assertNotEqual(event.position, maze.goal)
                expanded.add(event.position)
            elif event.event_type is SearchEventType.GOAL_FOUND:
                self.assertEqual(event.position, maze.goal)
                self.assertIn(maze.goal, discovered)
                self.assertEqual(index, len(result.events) - 1)
                goal_events += 1
            else:
                self.fail(f"unexpected search event: {event}")

        self.assertEqual(result.statistics.nodes_discovered, len(discovered))
        self.assertEqual(result.statistics.nodes_expanded, len(expanded))
        if result.found:
            self.assertEqual(goal_events, 1)
            self.assertTrue(result.path)
            self.assertEqual(result.path[0], maze.start)
            self.assertEqual(result.path[-1], maze.goal)
            self.assertEqual(len(result.path), len(set(result.path)))
            for position in result.path:
                self.assertFalse(maze.get_cell(position).is_wall)
            for source, destination in zip(result.path, result.path[1:]):
                self.assertIn(destination, maze.get_neighbors(source))
            self.assertEqual(result.statistics.path_length, len(result.path) - 1)
            self.assertEqual(
                result.statistics.path_cost,
                calculate_path_cost(maze, result.path),
            )
        else:
            self.assertEqual(goal_events, 0)
            self.assertNotIn(maze.goal, discovered)
            self.assertEqual(result.path, ())
            self.assertIsNone(result.statistics.path_length)
            self.assertIsNone(result.statistics.path_cost)

    def test_shared_result_contract_on_open_maze(self) -> None:
        maze = Maze(3, 3)
        before = maze.to_json()

        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                algorithm: SearchAlgorithm = algorithm_class()
                result = algorithm.search(maze)

                self.assert_result_contract(maze, result)
                self.assertTrue(result.found)
                self.assertEqual(
                    result.statistics.path_cost, result.statistics.path_length
                )
                if name in ("BFS", "UCS", "A*"):
                    self.assertEqual(result.statistics.path_length, 4)
                    self.assertEqual(result.statistics.path_cost, 4)
                self.assertEqual(maze.to_json(), before)

    def test_weighted_maze_separates_move_and_cost_priorities(self) -> None:
        maze = weighted_comparison_maze()
        results = {}
        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm_class().search(maze)
                self.assert_result_contract(maze, result)
                self.assertTrue(result.found)
                results[name] = result

        for name in ("BFS", "Greedy"):
            self.assertEqual(
                (
                    results[name].statistics.path_length,
                    results[name].statistics.path_cost,
                ),
                (2, 10),
            )
        for name in ("UCS", "A*"):
            self.assertEqual(
                (
                    results[name].statistics.path_length,
                    results[name].statistics.path_cost,
                ),
                (4, 4),
            )
        self.assertLess(
            results["BFS"].statistics.path_length,
            results["UCS"].statistics.path_length,
        )
        self.assertGreater(
            results["Greedy"].statistics.path_cost,
            results["UCS"].statistics.path_cost,
        )
        self.assertEqual(
            results["DFS"].statistics.path_cost,
            calculate_path_cost(maze, results["DFS"].path),
        )

    def test_dfs_can_take_a_longer_branch_and_backtrack(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (1, 0))
        dfs = DepthFirstSearch().search(maze)
        bfs = BreadthFirstSearch().search(maze)
        self.assert_result_contract(maze, dfs)
        self.assert_result_contract(maze, bfs)
        self.assertEqual(
            dfs.path,
            ((0, 0), (0, 1), (0, 2), (1, 2), (1, 1), (1, 0)),
        )
        self.assertEqual(bfs.path, ((0, 0), (1, 0)))
        self.assertEqual(
            (dfs.statistics.path_length, bfs.statistics.path_length), (5, 1)
        )

        dead_end = Maze(3, 3)
        dead_end.set_wall((0, 2))
        dead_end.set_wall((1, 1))
        result = DepthFirstSearch().search(dead_end)
        self.assert_result_contract(dead_end, result)
        self.assertEqual(
            result.path, ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2))
        )
        self.assertIn(SearchEvent(SearchEventType.EXPANDED, (0, 1)), result.events)
        self.assertNotIn((0, 1), result.path)

    def test_ucs_and_astar_match_independent_optimal_costs(self) -> None:
        direct_expensive = weighted_comparison_maze()
        bottom_cheapest = Maze(2, 3)
        bottom_cheapest.set_cost((0, 1), 8)
        bottom_cheapest.set_cost((1, 1), 2)
        wall_detour = Maze(3, 4)
        wall_detour.set_endpoints((0, 0), (0, 3))
        wall_detour.set_wall((0, 1))
        equal_routes = Maze(2, 2)
        relocated = Maze(3, 3)
        relocated.set_endpoints((2, 2), (0, 0))
        relocated.set_cost((1, 2), 9)

        # Four-direction distances, walls, and weighted cells establish these
        # expected minima; each witness attains its listed cost.
        fixtures = (
            (
                "expensive shortcut",
                direct_expensive,
                ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2)),
                4,
            ),
            (
                "cheapest bottom row",
                bottom_cheapest,
                ((0, 0), (1, 0), (1, 1), (1, 2)),
                4,
            ),
            (
                "wall detour",
                wall_detour,
                ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2), (0, 3)),
                5,
            ),
            ("equal routes", equal_routes, ((0, 0), (0, 1), (1, 1)), 2),
            (
                "relocated endpoints",
                relocated,
                ((2, 2), (2, 1), (2, 0), (1, 0), (0, 0)),
                4,
            ),
        )
        for label, maze, witness, expected_cost in fixtures:
            with self.subTest(fixture=label):
                self.assertEqual(calculate_path_cost(maze, witness), expected_cost)
                ucs = UniformCostSearch().search(maze)
                astar = AStarSearch().search(maze)
                for result in (ucs, astar):
                    self.assert_result_contract(maze, result)
                self.assertEqual(ucs.found, astar.found)
                self.assertEqual(ucs.statistics.path_cost, expected_cost)
                self.assertEqual(astar.statistics.path_cost, expected_cost)

    def test_manhattan_guidance_reduces_expansions_on_this_maze(self) -> None:
        maze = Maze(5, 5)
        maze.set_endpoints((0, 0), (0, 4))
        astar = AStarSearch().search(maze)
        ucs = UniformCostSearch().search(maze)

        self.assert_result_contract(maze, astar)
        self.assert_result_contract(maze, ucs)
        self.assertEqual(astar.statistics.path_cost, 4)
        self.assertEqual(ucs.statistics.path_cost, 4)
        self.assertEqual(
            tuple(
                event.position for event in astar.events
                if event.event_type is SearchEventType.EXPANDED
            ),
            tuple((0, column) for column in range(4)),
        )
        self.assertLess(astar.statistics.nodes_expanded, ucs.statistics.nodes_expanded)
        self.assertEqual(astar.events, AStarSearch().search(maze).events)

    def test_identical_endpoints_have_zero_cost_for_every_algorithm(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))
        relocated.set_cost((1, 1), 9)

        for maze in (Maze(1, 1), relocated):
            for name, algorithm_class in ALGORITHMS:
                with self.subTest(dimensions=(maze.rows, maze.cols), algorithm=name):
                    result = algorithm_class().search(maze)
                    self.assert_result_contract(maze, result)
                    self.assertEqual(
                        result,
                        SearchResult(
                            found=True,
                            path=(maze.start,),
                            statistics=SearchStatistics(1, 0, 0, 0),
                            events=(
                                SearchEvent(SearchEventType.DISCOVERED, maze.start),
                                SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
                            ),
                        ),
                    )

    def test_unreachable_goals_keep_accurate_exploration_counts(self) -> None:
        isolated = Maze(3, 3)
        isolated.set_wall((0, 1))
        isolated.set_wall((1, 0))
        larger_region = Maze(4, 4)
        larger_region.set_wall((2, 3))
        larger_region.set_wall((3, 2))

        for maze, count in ((isolated, 1), (larger_region, 13)):
            for name, algorithm_class in ALGORITHMS:
                with self.subTest(region=count, algorithm=name):
                    result = algorithm_class().search(maze)
                    self.assert_result_contract(maze, result)
                    self.assertFalse(result.found)
                    self.assertEqual(
                        result.statistics, SearchStatistics(count, count)
                    )
                    if maze is isolated:
                        self.assertEqual(
                            result.events,
                            (
                                SearchEvent(SearchEventType.DISCOVERED, maze.start),
                                SearchEvent(SearchEventType.EXPANDED, maze.start),
                            ),
                        )

    def test_repeated_searches_are_deterministic_and_independent(self) -> None:
        maze = relocated_weighted_maze()
        other = Maze(1, 3)
        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                algorithm: SearchAlgorithm = algorithm_class()
                first = algorithm.search(maze)
                self.assertEqual(first, algorithm.search(maze))
                self.assert_result_contract(other, algorithm.search(other))
                self.assertEqual(first, algorithm.search(maze))
                self.assertEqual(first, algorithm_class().search(maze))

    def test_all_algorithms_preserve_one_shared_weighted_maze(self) -> None:
        maze = relocated_weighted_maze()
        grid = maze.grid
        rows = tuple(maze.grid)
        cells = maze.snapshot()
        serialized = maze.to_json()
        endpoints = (maze.start, maze.goal)
        dimensions = (maze.rows, maze.cols)

        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm_class().search(maze)
                self.assert_result_contract(maze, result)
                self.assertTrue(result.found)
                self.assertIs(maze.grid, grid)
                for row, original_row, original_cells in zip(maze.grid, rows, cells):
                    self.assertIs(row, original_row)
                    for cell, original_cell in zip(row, original_cells):
                        self.assertIs(cell, original_cell)
                self.assertEqual(maze.snapshot(), cells)
                self.assertEqual(maze.to_json(), serialized)
                self.assertEqual((maze.start, maze.goal), endpoints)
                self.assertEqual((maze.rows, maze.cols), dimensions)

    def test_json_restored_maze_has_equivalent_search_results(self) -> None:
        original = relocated_weighted_maze()
        restored = Maze.from_json(original.to_json())
        self.assertEqual(restored.snapshot(), original.snapshot())

        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                first = algorithm_class().search(original)
                second = algorithm_class().search(restored)
                self.assert_result_contract(original, first)
                self.assert_result_contract(restored, second)
                self.assertTrue(first.found)
                self.assertEqual(first, second)

    def test_timing_accepts_each_public_search_interface(self) -> None:
        maze = weighted_comparison_maze()
        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                algorithm: SearchAlgorithm = algorithm_class()
                result, elapsed = measure_search_execution(algorithm, maze)
                self.assert_result_contract(maze, result)
                self.assertTrue(result.found)
                self.assertIsInstance(elapsed, (int, float))
                self.assertGreaterEqual(elapsed, 0)
                self.assertEqual(result, algorithm.search(maze))

    def test_endpoint_validation_is_consistent(self) -> None:
        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name, invalid="non-Maze"):
                with self.assertRaises(TypeError):
                    algorithm_class().search(object())

            for endpoint in ("start", "goal"):
                with self.subTest(algorithm=name, invalid=f"blocked {endpoint}"):
                    maze = Maze(2, 2)
                    row, column = getattr(maze, endpoint)
                    maze.grid[row][column] = Cell(is_wall=True)
                    with self.assertRaisesRegex(
                        ValueError, f"^{endpoint} position cannot be a wall$"
                    ):
                        algorithm_class().search(maze)

                with self.subTest(algorithm=name, invalid=f"bounds {endpoint}"):
                    maze = Maze(2, 2)
                    setattr(maze, f"_{endpoint}", (2, 0))
                    with self.assertRaises(IndexError):
                        algorithm_class().search(maze)

                with self.subTest(algorithm=name, invalid=f"shape {endpoint}"):
                    maze = Maze(2, 2)
                    setattr(maze, f"_{endpoint}", [0, 0])
                    with self.assertRaises(TypeError):
                        algorithm_class().search(maze)

    def test_long_corridor_is_solved_iteratively_by_all_algorithms(self) -> None:
        maze = Maze(1, 1500)
        for name, algorithm_class in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm_class().search(maze)
                self.assert_result_contract(maze, result)
                self.assertTrue(result.found)
                self.assertEqual(result.path, tuple((0, col) for col in range(1500)))
                self.assertEqual(result.statistics.path_length, 1499)
                self.assertEqual(result.statistics.path_cost, 1499)


if __name__ == "__main__":
    unittest.main()
