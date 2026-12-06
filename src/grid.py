"""2D Grid representation, MAPF instances, and classic didactic scenarios."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

Position = Tuple[int, int]  # (row, col)

# 4 cardinal directions + WAIT
CARDINAL_MOVES: Tuple[Position, ...] = (
    (-1, 0),  # Up
    (1, 0),   # Down
    (0, -1),  # Left
    (0, 1),   # Right
)

AGENT_PALETTE: Tuple[Tuple[int, int, int], ...] = (
    (231, 76, 60),    # Red
    (52, 152, 219),   # Blue
    (46, 204, 113),   # Green
    (241, 196, 15),   # Yellow
    (155, 89, 182),   # Purple
    (230, 126, 34),   # Orange
    (26, 188, 156),   # Turquoise
    (236, 112, 158),  # Pink
    (52, 73, 94),     # Dark Slate
    (127, 140, 141),  # Gray
    (22, 160, 133),   # Dark Teal
    (192, 57, 43),    # Dark Red
    (41, 128, 185),   # Deep Blue
    (39, 174, 96),    # Emerald
    (142, 68, 173),   # Deep Purple
    (211, 84, 0),     # Pumpkin
)


@dataclass(frozen=True)
class AgentSpec:
    """Definition of a single agent with start and goal coordinates."""

    id: int
    start: Position
    goal: Position
    color: Tuple[int, int, int] = (52, 152, 219)


@dataclass
class GridMap:
    """2D discrete grid environment with static obstacles."""

    rows: int
    cols: int
    obstacles: Set[Position] = field(default_factory=set)

    def in_bounds(self, pos: Position) -> bool:
        r, c = pos
        return 0 <= r < self.rows and 0 <= c < self.cols

    def is_free(self, pos: Position) -> bool:
        return self.in_bounds(pos) and pos not in self.obstacles

    def neighbors(self, pos: Position, include_wait: bool = False) -> List[Position]:
        r, c = pos
        result: List[Position] = []
        for dr, dc in CARDINAL_MOVES:
            nxt = (r + dr, c + dc)
            if self.is_free(nxt):
                result.append(nxt)
        if include_wait and self.is_free(pos):
            result.append(pos)
        return result

    def free_cells(self) -> List[Position]:
        return [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if (r, c) not in self.obstacles
        ]

    def copy(self) -> GridMap:
        return GridMap(self.rows, self.cols, set(self.obstacles))


@dataclass
class MAPFInstance:
    """Complete Multi-Agent Pathfinding problem instance."""

    name: str
    grid: GridMap
    agents: List[AgentSpec]
    description: str = ""

    def copy(self) -> MAPFInstance:
        return MAPFInstance(
            name=self.name,
            grid=self.grid.copy(),
            agents=list(self.agents),
            description=self.description,
        )


def _make_agents(pairs: List[Tuple[Position, Position]]) -> List[AgentSpec]:
    agents: List[AgentSpec] = []
    for idx, (start, goal) in enumerate(pairs):
        color = AGENT_PALETTE[idx % len(AGENT_PALETTE)]
        agents.append(AgentSpec(id=idx, start=start, goal=goal, color=color))
    return agents


def build_swap_corridor() -> MAPFInstance:
    """Classic 2-agent narrow corridor with a single side pocket (alcove)."""
    rows, cols = 5, 7
    obstacles: Set[Position] = set()
    for r in range(rows):
        for c in range(cols):
            # Corridor is row 2; single alcove at (1, 4) so either solver can yield
            if r != 2 and (r, c) != (1, 4):
                obstacles.add((r, c))
    grid = GridMap(rows, cols, obstacles)
    agents = _make_agents([
        ((2, 0), (2, 6)),
        ((2, 6), (2, 0)),
    ])
    return MAPFInstance(
        name="Couloir Étroit (Swap)",
        grid=grid,
        agents=agents,
        description="2 agents en sens opposé dans un couloir avec un seul refuge.",
    )


def build_intersection_4() -> MAPFInstance:
    """4 agents crossing a central intersection simultaneously."""
    rows, cols = 7, 7
    obstacles: Set[Position] = set()
    for r in range(rows):
        for c in range(cols):
            in_center_box = 2 <= r <= 4 and 2 <= c <= 4
            if r != 3 and c != 3 and not in_center_box:
                obstacles.add((r, c))
    grid = GridMap(rows, cols, obstacles)
    agents = _make_agents([
        ((3, 0), (3, 6)),
        ((3, 6), (3, 0)),
        ((0, 3), (6, 3)),
        ((6, 3), (0, 3)),
    ])
    return MAPFInstance(
        name="Carrefour (4 Agents)",
        grid=grid,
        agents=agents,
        description="4 agents se croisant simultanément au centre d'un carrefour.",
    )


def build_bottleneck_4() -> MAPFInstance:
    """Two rooms separated by a 1-cell doorway; 4 agents swap sides."""
    rows, cols = 7, 9
    obstacles: Set[Position] = {(r, 4) for r in range(rows) if r != 3}
    grid = GridMap(rows, cols, obstacles)
    agents = _make_agents([
        ((2, 1), (2, 7)),
        ((4, 1), (4, 7)),
        ((2, 7), (2, 1)),
        ((4, 7), (4, 1)),
    ])
    return MAPFInstance(
        name="Goulet d'Étranglement",
        grid=grid,
        agents=agents,
        description="Deux salles séparées par une porte unique ; 4 agents changent de côté.",
    )


def build_cooperative_trap() -> MAPFInstance:
    """Scenario where naive priority ordering fails or becomes suboptimal.

    Agent 0's goal sits directly inside the narrow passage that Agent 1 must use.
    Under fixed priority (0 then 1), Agent 0 reaches its goal and permanently blocks
    Agent 1, causing Cooperative A* to fail, whereas CBS coordinates them optimally.
    """
    rows, cols = 5, 7
    obstacles: Set[Position] = set()
    for r in range(rows):
        for c in range(cols):
            if r != 2 and (r, c) not in {(1, 3), (3, 3)}:
                obstacles.add((r, c))
    grid = GridMap(rows, cols, obstacles)
    agents = _make_agents([
        ((2, 1), (2, 2)),  # Agent 0 stops right in front of the bottleneck
        ((2, 0), (2, 6)),  # Agent 1 must pass through (2, 1) and (2, 2)
    ])
    return MAPFInstance(
        name="Piège Priorité (CA* vs CBS)",
        grid=grid,
        agents=agents,
        description="Cooperative A* échoue à cause de la priorité fixe ; CBS résout optimalement.",
    )


def build_warehouse_8() -> MAPFInstance:
    """Small warehouse layout with shelves and 8 agents."""
    rows, cols = 9, 11
    obstacles: Set[Position] = set()
    # Add 2x2 shelf blocks leaving aisles around them
    shelf_top_lefts = [(1, 2), (1, 5), (1, 8), (5, 2), (5, 5), (5, 8)]
    for sr, sc in shelf_top_lefts:
        for dr in range(2):
            for dc in range(2):
                obstacles.add((sr + dr, sc + dc))
    grid = GridMap(rows, cols, obstacles)
    agents = _make_agents([
        ((0, 0), (8, 10)),
        ((8, 10), (0, 0)),
        ((0, 10), (8, 0)),
        ((8, 0), (0, 10)),
        ((4, 0), (4, 10)),
        ((4, 10), (4, 0)),
        ((0, 4), (8, 7)),
        ((8, 4), (0, 7)),
    ])
    return MAPFInstance(
        name="Entrepôt (8 Agents)",
        grid=grid,
        agents=agents,
        description="Simulation d'un entrepôt logistique avec rayons et 8 robots.",
    )


def get_builtin_scenarios() -> Dict[str, MAPFInstance]:
    """Return all built-in didactic scenarios keyed by short identifier."""
    return {
        "swap_corridor": build_swap_corridor(),
        "cooperative_trap": build_cooperative_trap(),
        "intersection_4": build_intersection_4(),
        "bottleneck_4": build_bottleneck_4(),
        "warehouse_8": build_warehouse_8(),
    }


def _bfs_reachable(grid: GridMap, start: Position) -> Set[Position]:
    visited: Set[Position] = {start}
    queue: List[Position] = [start]
    idx = 0
    while idx < len(queue):
        cur = queue[idx]
        idx += 1
        for nxt in grid.neighbors(cur, include_wait=False):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return visited


def generate_random_instance(
    rows: int,
    cols: int,
    num_agents: int,
    obstacle_density: float = 0.2,
    seed: Optional[int] = None,
    name: str = "Aléatoire",
) -> MAPFInstance:
    """Generate a random connected MAPF instance with distinct starts and goals."""
    rng = random.Random(seed)

    for _ in range(100):
        obstacles: Set[Position] = set()
        for r in range(rows):
            for c in range(cols):
                if rng.random() < obstacle_density:
                    obstacles.add((r, c))

        grid = GridMap(rows, cols, obstacles)
        free = grid.free_cells()
        if len(free) < 2 * num_agents:
            continue

        # Find the largest connected component so every goal is reachable
        unvisited = set(free)
        largest_comp: Set[Position] = set()
        while unvisited:
            root = next(iter(unvisited))
            comp = _bfs_reachable(grid, root)
            unvisited -= comp
            if len(comp) > len(largest_comp):
                largest_comp = comp

        if len(largest_comp) < max(num_agents * 2, num_agents + 1):
            continue

        comp_list = sorted(largest_comp)
        starts = rng.sample(comp_list, num_agents)
        goals = rng.sample(comp_list, num_agents)

        # Avoid trivial start == goal when possible
        for i in range(num_agents):
            if starts[i] == goals[i]:
                swap_idx = (i + 1) % num_agents
                goals[i], goals[swap_idx] = goals[swap_idx], goals[i]

        agents = _make_agents(list(zip(starts, goals)))
        return MAPFInstance(
            name=name,
            grid=grid,
            agents=agents,
            description=(
                f"Grille {rows}x{cols}, {num_agents} agents, "
                f"{int(obstacle_density * 100)}% obstacles."
            ),
        )

    raise ValueError(
        f"Could not generate a valid {rows}x{cols} instance with "
        f"{num_agents} agents and obstacle_density={obstacle_density}."
    )
