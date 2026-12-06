"""Cooperative A* (Prioritized Space-Time Planning) solver for MAPF."""

from __future__ import annotations

import time
import tracemalloc
from typing import Dict, List, Optional, Set, Tuple

from src.grid import GridMap, MAPFInstance, Position
from src.heuristics import compute_true_distance_table, manhattan_distance
from src.space_time_astar import AgentStepTrace, SolverResult, space_time_astar
from src.validator import Path, compute_metrics, find_all_conflicts


def _build_agent_decision_trace(
    grid: GridMap,
    path: Path,
    goal: Position,
    h_table: Optional[Dict[Position, int]],
    vertex_owner: Dict[Tuple[Position, int], int],
    edge_owner: Dict[Tuple[Position, Position, int], int],
    perm_owner: Dict[Position, Tuple[int, int]],
) -> List[AgentStepTrace]:
    """Explain each timestep of an agent's Cooperative A* path relative to prior reservations."""

    def h_val(p: Position) -> int:
        if h_table is not None:
            return h_table.get(p, grid.rows * grid.cols)
        return manhattan_distance(p, goal)

    def blocking_owner(prev_pos: Position, cand: Position, t: int) -> Optional[int]:
        if (cand, t) in vertex_owner:
            return vertex_owner[(cand, t)]
        if (prev_pos, cand, t) in edge_owner:
            return edge_owner[(prev_pos, cand, t)]
        if cand in perm_owner:
            owner_id, lock_t = perm_owner[cand]
            if t >= lock_t:
                return owner_id
        return None

    trace: List[AgentStepTrace] = []
    if not path:
        return trace

    # t = 0
    trace.append(
        AgentStepTrace(
            time=0,
            pos=path[0],
            action="DÉPART",
            reason=f"Départ en {path[0]} (dist min={h_val(path[0])})",
        )
    )

    last_t = len(path) - 1
    for t in range(1, len(path)):
        prev = path[t - 1]
        curr = path[t]
        hp = h_val(prev)
        hc = h_val(curr)

        # Find shorter neighbors that were blocked by higher-priority agents at time t
        blocked_labels: List[str] = []
        blocked_cells: List[Position] = []
        for nb in grid.neighbors(prev, include_wait=False):
            if h_val(nb) < hp:
                owner = blocking_owner(prev, nb, t)
                if owner is not None:
                    blocked_labels.append(f"A{owner}@{nb}")
                    blocked_cells.append(nb)

        # Check if staying at `prev` itself was blocked (e.g. forced to yield goal)
        stay_owner = blocking_owner(prev, prev, t)

        if t == last_t and curr == goal:
            extra = (
                f" (évité {', '.join(blocked_labels[:2])})"
                if blocked_labels
                else ""
            )
            trace.append(
                AgentStepTrace(
                    time=t,
                    pos=curr,
                    action="CIBLE",
                    reason=f"VERROU CIBLE en {curr} (t>={t}){extra}",
                    blocked_cells=tuple(blocked_cells),
                    is_conflict_event=bool(blocked_labels),
                )
            )
            continue

        if prev == goal and curr != goal and stay_owner is not None:
            trace.append(
                AgentStepTrace(
                    time=t,
                    pos=curr,
                    action="CÉDER",
                    reason=f"Cède sa cible à A{stay_owner} -> va en {curr}",
                    blocked_cells=(prev,),
                    is_conflict_event=True,
                )
            )
        elif curr == prev:
            if blocked_labels:
                reason = f"ATTENTE — bloqué par {', '.join(blocked_labels[:2])}"
            elif curr == goal:
                reason = "ATTENTE sur cible (passage prioritaire)"
            else:
                reason = f"ATTENTE en {curr} (libération voie)"
            trace.append(
                AgentStepTrace(
                    time=t,
                    pos=curr,
                    action="ATTENTE",
                    reason=reason,
                    blocked_cells=tuple(blocked_cells),
                    is_conflict_event=True,
                )
            )
        elif hc >= hp:
            if blocked_labels:
                reason = f"DÉTOUR -> {curr} (évité {', '.join(blocked_labels[:2])})"
            elif stay_owner is not None:
                reason = f"CÉDER -> {curr} (A{stay_owner} entre en {prev})"
                blocked_cells.append(prev)
            else:
                reason = f"DÉTOUR {prev}->{curr} (contournement)"
            trace.append(
                AgentStepTrace(
                    time=t,
                    pos=curr,
                    action="DÉTOUR",
                    reason=reason,
                    blocked_cells=tuple(blocked_cells),
                    is_conflict_event=True,
                )
            )
        else:
            if blocked_labels:
                reason = f"Pas {prev}->{curr} (évité {', '.join(blocked_labels[:2])})"
                is_conf = True
            else:
                reason = f"Pas optimal {prev}->{curr} (h:{hp}->{hc})"
                is_conf = False
            trace.append(
                AgentStepTrace(
                    time=t,
                    pos=curr,
                    action="PAS",
                    reason=reason,
                    blocked_cells=tuple(blocked_cells),
                    is_conflict_event=is_conf,
                )
            )

    return trace


def solve_cooperative_astar(
    instance: MAPFInstance,
    use_true_distance: bool = True,
    priority_order: Optional[List[int]] = None,
    max_time: Optional[int] = None,
    track_memory: bool = False,
) -> SolverResult:
    """Solve a MAPF instance using Cooperative A* (decoupled prioritized planning).

    Agents are planned sequentially using Space-Time A*. Each planned agent reserves
    its space-time vertices, reverse edges (to prevent swaps), and its goal cell
    permanently after arrival (stay-at-target).
    """
    if track_memory:
        tracemalloc.start()
    t_start = time.perf_counter()

    # Precompute heuristic tables and unconstrained independent paths (for didactic UI)
    h_tables: Dict[int, Optional[Dict[Position, int]]] = {}
    initial_paths: Dict[int, Path] = {}
    for agent in instance.agents:
        h_tbl = (
            compute_true_distance_table(instance.grid, agent.goal)
            if use_true_distance
            else None
        )
        h_tables[agent.id] = h_tbl
        ind_path, _ = space_time_astar(
            instance.grid,
            agent.start,
            agent.goal,
            h_table=h_tbl,
            max_time=max_time,
        )
        if ind_path is not None:
            initial_paths[agent.id] = ind_path

    initial_conflicts = (
        find_all_conflicts(initial_paths)
        if len(initial_paths) == len(instance.agents)
        else []
    )

    # Determine planning priority
    agent_map = {a.id: a for a in instance.agents}
    order = priority_order if priority_order is not None else [a.id for a in instance.agents]

    vertex_reservations: Set[Tuple[Position, int]] = set()
    edge_reservations: Set[Tuple[Position, Position, int]] = set()
    permanent_reservations: Dict[Position, int] = {}

    # Ownership maps for explainable per-timestep decision traces
    vertex_owner: Dict[Tuple[Position, int], int] = {}
    edge_owner: Dict[Tuple[Position, Position, int], int] = {}
    perm_owner: Dict[Position, Tuple[int, int]] = {}

    paths: Dict[int, Path] = {}
    agent_traces: Dict[int, List[AgentStepTrace]] = {}
    total_low_expanded = 0
    solved = True

    for aid in order:
        agent = agent_map[aid]
        path, expanded = space_time_astar(
            instance.grid,
            agent.start,
            agent.goal,
            vertex_constraints=vertex_reservations,
            edge_constraints=edge_reservations,
            permanent_constraints=permanent_reservations,
            h_table=h_tables[aid],
            max_time=max_time,
        )
        total_low_expanded += expanded

        if path is None:
            solved = False
            agent_traces[aid] = [
                AgentStepTrace(
                    time=0,
                    pos=agent.start,
                    action="BLOQUÉ",
                    reason="Aucun chemin libre face aux réservations prioritaires !",
                    blocked_cells=(agent.start,),
                    is_conflict_event=True,
                )
            ]
            break

        paths[aid] = path
        agent_traces[aid] = _build_agent_decision_trace(
            grid=instance.grid,
            path=path,
            goal=agent.goal,
            h_table=h_tables[aid],
            vertex_owner=vertex_owner,
            edge_owner=edge_owner,
            perm_owner=perm_owner,
        )

        # Reserve space-time vertices and opposite edges
        for t, pos in enumerate(path):
            vertex_reservations.add((pos, t))
            if (pos, t) not in vertex_owner:
                vertex_owner[(pos, t)] = aid
            if t > 0:
                prev = path[t - 1]
                if prev != pos:
                    # Forbid any later agent from moving pos -> prev at t
                    edge_reservations.add((pos, prev, t))
                    if (pos, prev, t) not in edge_owner:
                        edge_owner[(pos, prev, t)] = aid

        # Permanent reservation at goal after arrival (stay-at-target)
        arrival_t = len(path) - 1
        goal_pos = path[-1]
        if goal_pos not in permanent_reservations or arrival_t < permanent_reservations[goal_pos]:
            permanent_reservations[goal_pos] = arrival_t
            perm_owner[goal_pos] = (aid, arrival_t)

    runtime_ms = (time.perf_counter() - t_start) * 1000.0
    peak_kb = 0.0
    if track_memory:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_kb = peak / 1024.0

    soc, makespan = compute_metrics(paths) if solved else (0, 0)
    return SolverResult(
        algorithm="Cooperative A*",
        solved=solved,
        paths=paths if solved else {},
        soc=soc,
        makespan=makespan,
        runtime_ms=runtime_ms,
        peak_memory_kb=peak_kb,
        high_level_expanded=0,
        low_level_expanded=total_low_expanded,
        initial_paths=initial_paths,
        initial_conflicts=initial_conflicts,
        resolved_conflicts=[],
        agent_traces=agent_traces,
        status="solved" if solved else "no_solution",
    )
