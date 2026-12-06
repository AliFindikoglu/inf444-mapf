"""Admissible heuristics for single-agent Space-Time A* search."""

from __future__ import annotations

from collections import deque
from typing import Dict

from src.grid import GridMap, Position


def manhattan_distance(a: Position, b: Position) -> int:
    """L1 (Manhattan) distance on a 4-connected grid."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def compute_true_distance_table(grid: GridMap, goal: Position) -> Dict[Position, int]:
    """Compute exact obstacle-aware shortest path distances to `goal` via BFS.

    This heuristic is admissible and consistent for Space-Time A* and dramatically
    reduces node expansions in obstacle-rich environments compared to Manhattan.
    """
    if not grid.is_free(goal):
        return {}

    dist: Dict[Position, int] = {goal: 0}
    queue: deque[Position] = deque([goal])

    while queue:
        cur = queue.popleft()
        cur_d = dist[cur]
        for nxt in grid.neighbors(cur, include_wait=False):
            if nxt not in dist:
                dist[nxt] = cur_d + 1
                queue.append(nxt)

    return dist
