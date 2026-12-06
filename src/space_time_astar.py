"""Low-level Space-Time A* search and shared solver data structures."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from src.grid import GridMap, Position
from src.heuristics import manhattan_distance
from src.validator import Conflict, Path, trim_trailing_goal_waits


@dataclass(frozen=True)
class Constraint:
    """Single-agent space-time constraint used by CBS.

    - Vertex constraint (`pos2 is None`): agent cannot be at `pos1` at `time`.
    - Edge constraint (`pos2 is not None`): agent cannot move `pos1 -> pos2` from `time-1` to `time`.
    """

    agent: int
    time: int
    pos1: Position
    pos2: Optional[Position] = None

    @property
    def is_edge(self) -> bool:
        return self.pos2 is not None


@dataclass(frozen=True)
class CTStepRecord:
    """Rich diagnostic record of a single CBS Constraint Tree (CT) node."""

    node_id: int
    parent_id: Optional[int]
    depth: int
    soc: int
    added_constraint: Optional[Constraint]
    conflict: Optional[Conflict]
    is_solution: bool = False
    is_expanded: bool = True
    replanned_agent: Optional[int] = None
    replanned_path: Tuple[Position, ...] = ()


@dataclass(frozen=True)
class AgentStepTrace:
    """Per-timestep decision trace for a single agent (used in Coop. A* expandable summary)."""

    time: int
    pos: Position
    action: str          # "START", "MOVE", "WAIT", "DETOUR", "YIELD", "GOAL", "BLOCKED"
    reason: str
    blocked_cells: Tuple[Position, ...] = ()
    is_conflict_event: bool = False


@dataclass
class SolverResult:
    """Unified result object returned by Cooperative A* and CBS."""

    algorithm: str
    solved: bool
    paths: Dict[int, Path] = field(default_factory=dict)
    soc: int = 0
    makespan: int = 0
    runtime_ms: float = 0.0
    peak_memory_kb: float = 0.0
    high_level_expanded: int = 0
    low_level_expanded: int = 0
    initial_paths: Dict[int, Path] = field(default_factory=dict)
    initial_conflicts: List[Conflict] = field(default_factory=list)
    resolved_conflicts: List[Conflict] = field(default_factory=list)
    all_ct_conflicts: List[Conflict] = field(default_factory=list)
    branch_trace: List[CTStepRecord] = field(default_factory=list)
    ct_trace: List[CTStepRecord] = field(default_factory=list)
    ct_nodes_by_id: Dict[int, CTStepRecord] = field(default_factory=dict)
    ct_children: Dict[int, List[int]] = field(default_factory=dict)
    agent_traces: Dict[int, List[AgentStepTrace]] = field(default_factory=dict)
    status: str = "solved"


def space_time_astar(
    grid: GridMap,
    start: Position,
    goal: Position,
    vertex_constraints: Optional[Set[Tuple[Position, int]]] = None,
    edge_constraints: Optional[Set[Tuple[Position, Position, int]]] = None,
    permanent_constraints: Optional[Dict[Position, int]] = None,
    h_table: Optional[Dict[Position, int]] = None,
    max_time: Optional[int] = None,
    cat_vertices: Optional[Set[Tuple[Position, int]]] = None,
    cat_edges: Optional[Set[Tuple[Position, Position, int]]] = None,
    cat_permanent: Optional[Dict[Position, int]] = None,
) -> Tuple[Optional[Path], int]:
    """Find a minimum-cost space-time path from `start` to `goal` respecting all constraints.

    Optional Conflict Avoidance Table (`cat_vertices`, `cat_edges`, `cat_permanent`)
    is used strictly for tie-breaking among equal-f states, preserving optimality while
    greatly reducing high-level CBS branching.

    Returns:
        `(path, nodes_expanded)` where `path` is `None` if no valid path exists within `max_time`.
    """
    if not grid.is_free(start) or not grid.is_free(goal):
        return None, 0

    v_cons = vertex_constraints or set()
    e_cons = edge_constraints or set()
    p_cons = permanent_constraints or {}

    if (start, 0) in v_cons:
        return None, 0
    if start in p_cons and 0 >= p_cons[start]:
        return None, 0
    # Under stay-at-target semantics, an agent cannot finish on a permanently reserved goal
    if goal in p_cons:
        return None, 0

    if max_time is None:
        max_time = max(grid.rows * grid.cols * 2, 40)

    # Earliest time at which the agent is allowed to permanently stay at `goal`
    min_goal_time = 0
    for pos, t_c in v_cons:
        if pos == goal and t_c + 1 > min_goal_time:
            min_goal_time = t_c + 1

    def heuristic(pos: Position) -> int:
        if h_table is not None:
            return h_table.get(pos, grid.rows * grid.cols)
        return manhattan_distance(pos, goal)

    if h_table is not None and start not in h_table:
        return None, 0

    def cat_penalty(prev_pos: Position, nxt_pos: Position, nxt_t: int) -> int:
        pen = 0
        if cat_vertices and (nxt_pos, nxt_t) in cat_vertices:
            pen += 1
        elif cat_permanent and nxt_pos in cat_permanent and nxt_t >= cat_permanent[nxt_pos]:
            pen += 1
        if cat_edges and (prev_pos, nxt_pos, nxt_t) in cat_edges:
            pen += 1
        return pen

    h0 = heuristic(start)
    # Priority queue items: (f, cat_conflicts, h, t, pos)
    open_heap: List[Tuple[int, int, int, int, Position]] = [(h0, 0, h0, 0, start)]
    came_from: Dict[Tuple[Position, int], Optional[Tuple[Position, int]]] = {
        (start, 0): None
    }
    best_cat: Dict[Tuple[Position, int], int] = {(start, 0): 0}
    closed: Set[Tuple[Position, int]] = set()
    nodes_expanded = 0

    while open_heap:
        f, c_cnt, h, t, pos = heapq.heappop(open_heap)
        state = (pos, t)
        if state in closed:
            continue
        closed.add(state)
        nodes_expanded += 1

        if pos == goal and t >= min_goal_time:
            # Reconstruct path
            path: Path = []
            cur: Optional[Tuple[Position, int]] = state
            while cur is not None:
                path.append(cur[0])
                cur = came_from[cur]
            path.reverse()
            return trim_trailing_goal_waits(path, goal), nodes_expanded

        if t >= max_time:
            continue

        next_t = t + 1
        for nxt in grid.neighbors(pos, include_wait=True):
            if (nxt, next_t) in v_cons:
                continue
            if nxt in p_cons and next_t >= p_cons[nxt]:
                continue
            if (pos, nxt, next_t) in e_cons:
                continue

            nxt_state = (nxt, next_t)
            if nxt_state in closed:
                continue

            if h_table is not None and nxt not in h_table:
                continue

            nxt_cat = c_cnt + cat_penalty(pos, nxt, next_t)
            if nxt_state in best_cat and nxt_cat >= best_cat[nxt_state]:
                continue

            best_cat[nxt_state] = nxt_cat
            came_from[nxt_state] = state
            nxt_h = heuristic(nxt)
            nxt_f = next_t + nxt_h
            heapq.heappush(open_heap, (nxt_f, nxt_cat, nxt_h, next_t, nxt))

    return None, nodes_expanded
