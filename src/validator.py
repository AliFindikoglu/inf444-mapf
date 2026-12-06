"""Conflict detection, solution validation, and MAPF quality metrics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from src.grid import MAPFInstance, Position

Path = List[Position]


@dataclass(frozen=True)
class Conflict:
    """Represents a vertex or edge (swap) conflict between two agents.

    - Vertex conflict: `pos2 is None`, both `agent1` and `agent2` occupy `pos1` at `time`.
    - Edge conflict: `pos2 is not None`, `agent1` moves `pos1 -> pos2` from `time-1` to `time`
      while `agent2` simultaneously moves `pos2 -> pos1`.
    """

    agent1: int
    agent2: int
    time: int
    pos1: Position
    pos2: Optional[Position] = None

    @property
    def is_edge(self) -> bool:
        return self.pos2 is not None

    @property
    def kind(self) -> str:
        return "edge" if self.is_edge else "vertex"


def position_at(path: Path, t: int) -> Position:
    """Return agent position at time `t` under stay-at-target semantics."""
    if t < len(path):
        return path[t]
    return path[-1]


def trim_trailing_goal_waits(path: Path, goal: Position) -> Path:
    """Trim redundant WAIT actions after the agent permanently reaches `goal`."""
    if not path:
        return path
    end = len(path) - 1
    while end > 0 and path[end] == goal and path[end - 1] == goal:
        end -= 1
    return path[: end + 1]


def find_first_conflict(paths: Dict[int, Path]) -> Optional[Conflict]:
    """Find the earliest vertex or edge conflict among a set of agent paths."""
    if len(paths) < 2:
        return None

    agent_ids = sorted(paths.keys())
    max_len = max(len(p) for p in paths.values())

    for t in range(max_len):
        # 1. Vertex conflicts at time t
        occupied: Dict[Position, int] = {}
        for aid in agent_ids:
            pos = position_at(paths[aid], t)
            if pos in occupied:
                return Conflict(
                    agent1=occupied[pos],
                    agent2=aid,
                    time=t,
                    pos1=pos,
                    pos2=None,
                )
            occupied[pos] = aid

        # 2. Edge (swap) conflicts between t-1 and t
        if t > 0:
            for i in range(len(agent_ids)):
                a1 = agent_ids[i]
                prev1 = position_at(paths[a1], t - 1)
                curr1 = position_at(paths[a1], t)
                if prev1 == curr1:
                    continue
                for j in range(i + 1, len(agent_ids)):
                    a2 = agent_ids[j]
                    prev2 = position_at(paths[a2], t - 1)
                    curr2 = position_at(paths[a2], t)
                    if prev1 == curr2 and curr1 == prev2:
                        return Conflict(
                            agent1=a1,
                            agent2=a2,
                            time=t,
                            pos1=prev1,
                            pos2=curr1,
                        )

    return None


def find_all_conflicts(paths: Dict[int, Path]) -> List[Conflict]:
    """Return all vertex and edge conflicts across all timesteps."""
    conflicts: List[Conflict] = []
    if len(paths) < 2:
        return conflicts

    agent_ids = sorted(paths.keys())
    max_len = max(len(p) for p in paths.values())

    for t in range(max_len):
        for i in range(len(agent_ids)):
            a1 = agent_ids[i]
            curr1 = position_at(paths[a1], t)
            for j in range(i + 1, len(agent_ids)):
                a2 = agent_ids[j]
                curr2 = position_at(paths[a2], t)
                if curr1 == curr2:
                    conflicts.append(
                        Conflict(agent1=a1, agent2=a2, time=t, pos1=curr1, pos2=None)
                    )
                elif t > 0:
                    prev1 = position_at(paths[a1], t - 1)
                    prev2 = position_at(paths[a2], t - 1)
                    if prev1 == curr2 and curr1 == prev2:
                        conflicts.append(
                            Conflict(agent1=a1, agent2=a2, time=t, pos1=prev1, pos2=curr1)
                        )
    return conflicts


def compute_metrics(paths: Dict[int, Path]) -> Tuple[int, int]:
    """Return `(sum_of_costs, makespan)` for a valid path dictionary."""
    if not paths:
        return 0, 0
    costs = [max(0, len(p) - 1) for p in paths.values()]
    return sum(costs), max(costs)


def validate_solution(
    instance: MAPFInstance, paths: Dict[int, Path]
) -> Tuple[bool, List[str]]:
    """Independently verify that `paths` is a valid collision-free MAPF solution."""
    errors: List[str] = []

    if len(paths) != len(instance.agents):
        errors.append(
            f"Expected {len(instance.agents)} paths, got {len(paths)}."
        )

    for agent in instance.agents:
        if agent.id not in paths:
            errors.append(f"Missing path for agent {agent.id}.")
            continue

        path = paths[agent.id]
        if not path:
            errors.append(f"Empty path for agent {agent.id}.")
            continue

        if path[0] != agent.start:
            errors.append(
                f"Agent {agent.id} starts at {path[0]}, expected {agent.start}."
            )
        if path[-1] != agent.goal:
            errors.append(
                f"Agent {agent.id} ends at {path[-1]}, expected {agent.goal}."
            )

        for t, pos in enumerate(path):
            if not instance.grid.is_free(pos):
                errors.append(
                    f"Agent {agent.id} occupies invalid/obstacle cell {pos} at t={t}."
                )
            if t > 0:
                prev = path[t - 1]
                dist = abs(pos[0] - prev[0]) + abs(pos[1] - prev[1])
                if dist > 1:
                    errors.append(
                        f"Agent {agent.id} makes illegal jump {prev} -> {pos} at t={t}."
                    )

    conflicts = find_all_conflicts(paths)
    for c in conflicts:
        if c.is_edge:
            errors.append(
                f"Edge conflict at t={c.time} between agents {c.agent1} and {c.agent2} "
                f"on {c.pos1} <-> {c.pos2}."
            )
        else:
            errors.append(
                f"Vertex conflict at t={c.time} between agents {c.agent1} and {c.agent2} "
                f"at {c.pos1}."
            )

    return len(errors) == 0, errors
