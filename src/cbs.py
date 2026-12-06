"""Conflict-Based Search (CBS) optimal multi-agent pathfinding solver."""

from __future__ import annotations

import heapq
import time
import tracemalloc
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from src.grid import MAPFInstance, Position
from src.heuristics import compute_true_distance_table
from src.space_time_astar import CTStepRecord, Constraint, SolverResult, space_time_astar
from src.validator import (
    Conflict,
    Path,
    compute_metrics,
    find_all_conflicts,
    find_first_conflict,
)


@dataclass
class _CTNode:
    """Constraint Tree (CT) node for high-level CBS search."""

    cost: int
    constraints: List[Constraint]
    paths: Dict[int, Path]
    node_id: int = 0
    parent_id: Optional[int] = None
    depth: int = 0
    added_constraint: Optional[Constraint] = None
    resolved_history: List[Conflict] = field(default_factory=list)
    branch_records: List[CTStepRecord] = field(default_factory=list)


def _build_cat(
    paths: Dict[int, Path], exclude_agent: int
) -> Tuple[Set[Tuple[Position, int]], Set[Tuple[Position, Position, int]], Dict[Position, int]]:
    """Build Conflict Avoidance Table (CAT) from all other agents' current paths."""
    cat_v: Set[Tuple[Position, int]] = set()
    cat_e: Set[Tuple[Position, Position, int]] = set()
    cat_p: Dict[Position, int] = {}
    for aid, path in paths.items():
        if aid == exclude_agent or not path:
            continue
        for t, pos in enumerate(path):
            cat_v.add((pos, t))
            if t > 0:
                prev = path[t - 1]
                if prev != pos:
                    cat_e.add((pos, prev, t))
        end_pos = path[-1]
        end_t = len(path) - 1
        if end_pos not in cat_p or end_t < cat_p[end_pos]:
            cat_p[end_pos] = end_t
    return cat_v, cat_e, cat_p


def _extract_agent_constraints(
    constraints: List[Constraint], agent_id: int
) -> Tuple[Set[Tuple[Position, int]], Set[Tuple[Position, Position, int]]]:
    v_cons: Set[Tuple[Position, int]] = set()
    e_cons: Set[Tuple[Position, Position, int]] = set()
    for c in constraints:
        if c.agent != agent_id:
            continue
        if c.is_edge and c.pos2 is not None:
            e_cons.add((c.pos1, c.pos2, c.time))
        else:
            v_cons.add((c.pos1, c.time))
    return v_cons, e_cons


def solve_cbs(
    instance: MAPFInstance,
    use_true_distance: bool = True,
    timeout_sec: Optional[float] = 10.0,
    max_ct_nodes: Optional[int] = 5000,
    max_time: Optional[int] = None,
    track_memory: bool = False,
) -> SolverResult:
    """Solve a MAPF instance optimally (minimizing Sum-of-Costs) using CBS.

    High-level: Best-First Search over the Constraint Tree (CT) ordered by SoC.
    Low-level: Space-Time A* for the single agent receiving a new constraint.
    """
    if track_memory:
        tracemalloc.start()
    t_start = time.perf_counter()

    agent_map = {a.id: a for a in instance.agents}
    h_tables: Dict[int, Optional[Dict[Position, int]]] = {
        a.id: (
            compute_true_distance_table(instance.grid, a.goal)
            if use_true_distance
            else None
        )
        for a in instance.agents
    }

    total_low_expanded = 0
    root_paths: Dict[int, Path] = {}
    for agent in instance.agents:
        path, expanded = space_time_astar(
            instance.grid,
            agent.start,
            agent.goal,
            h_table=h_tables[agent.id],
            max_time=max_time,
        )
        total_low_expanded += expanded
        if path is None:
            return _finalize_result(
                solved=False,
                status="no_solution",
                t_start=t_start,
                track_memory=track_memory,
                high_expanded=0,
                low_expanded=total_low_expanded,
            )
        root_paths[agent.id] = path

    initial_paths = dict(root_paths)
    initial_conflicts = find_all_conflicts(initial_paths)

    root_soc, _ = compute_metrics(root_paths)
    root = _CTNode(
        cost=root_soc,
        constraints=[],
        paths=root_paths,
        node_id=0,
        parent_id=None,
        depth=0,
        added_constraint=None,
        resolved_history=[],
        branch_records=[],
    )

    # Priority queue items: (cost, conflict_count_tiebreak, node_id, node)
    open_heap: List[Tuple[int, int, int, _CTNode]] = [
        (root.cost, len(initial_conflicts), 0, root)
    ]
    next_node_id = 1
    high_expanded = 0
    all_ct_conflicts: List[Conflict] = []
    ct_trace: List[CTStepRecord] = []
    ct_nodes_by_id: Dict[int, CTStepRecord] = {
        0: CTStepRecord(
            node_id=0,
            parent_id=None,
            depth=0,
            soc=root_soc,
            added_constraint=None,
            conflict=None,
            is_solution=False,
            is_expanded=False,
        )
    }
    ct_children: Dict[int, List[int]] = {}

    while open_heap:
        if timeout_sec is not None and (time.perf_counter() - t_start) > timeout_sec:
            return _finalize_result(
                solved=False,
                status="timeout",
                t_start=t_start,
                track_memory=track_memory,
                high_expanded=high_expanded,
                low_expanded=total_low_expanded,
                initial_paths=initial_paths,
                initial_conflicts=initial_conflicts,
                all_ct_conflicts=all_ct_conflicts,
                ct_trace=ct_trace,
                ct_nodes_by_id=ct_nodes_by_id,
                ct_children=ct_children,
            )

        if max_ct_nodes is not None and high_expanded >= max_ct_nodes:
            return _finalize_result(
                solved=False,
                status="timeout",
                t_start=t_start,
                track_memory=track_memory,
                high_expanded=high_expanded,
                low_expanded=total_low_expanded,
                initial_paths=initial_paths,
                initial_conflicts=initial_conflicts,
                all_ct_conflicts=all_ct_conflicts,
                ct_trace=ct_trace,
                ct_nodes_by_id=ct_nodes_by_id,
                ct_children=ct_children,
            )

        _, _, _, node = heapq.heappop(open_heap)
        high_expanded += 1

        conflict = find_first_conflict(node.paths)
        rep_agent = node.added_constraint.agent if node.added_constraint else None
        rep_path = (
            tuple(node.paths[rep_agent])
            if (rep_agent is not None and rep_agent in node.paths)
            else ()
        )
        step_rec = CTStepRecord(
            node_id=node.node_id,
            parent_id=node.parent_id,
            depth=node.depth,
            soc=node.cost,
            added_constraint=node.added_constraint,
            conflict=conflict,
            is_solution=(conflict is None),
            is_expanded=True,
            replanned_agent=rep_agent,
            replanned_path=rep_path,
        )
        ct_trace.append(step_rec)
        ct_nodes_by_id[node.node_id] = step_rec
        branch_with_cur = node.branch_records + [step_rec]

        if conflict is None:
            return _finalize_result(
                solved=True,
                status="solved",
                t_start=t_start,
                track_memory=track_memory,
                paths=node.paths,
                high_expanded=high_expanded,
                low_expanded=total_low_expanded,
                initial_paths=initial_paths,
                initial_conflicts=initial_conflicts,
                resolved_conflicts=node.resolved_history,
                all_ct_conflicts=all_ct_conflicts,
                branch_trace=branch_with_cur,
                ct_trace=ct_trace,
                ct_nodes_by_id=ct_nodes_by_id,
                ct_children=ct_children,
            )

        all_ct_conflicts.append(conflict)

        # Branch on the conflict by creating two child constraints
        if conflict.is_edge and conflict.pos2 is not None:
            branch_constraints = [
                Constraint(
                    agent=conflict.agent1,
                    time=conflict.time,
                    pos1=conflict.pos1,
                    pos2=conflict.pos2,
                ),
                Constraint(
                    agent=conflict.agent2,
                    time=conflict.time,
                    pos1=conflict.pos2,
                    pos2=conflict.pos1,
                ),
            ]
        else:
            branch_constraints = [
                Constraint(
                    agent=conflict.agent1,
                    time=conflict.time,
                    pos1=conflict.pos1,
                    pos2=None,
                ),
                Constraint(
                    agent=conflict.agent2,
                    time=conflict.time,
                    pos1=conflict.pos1,
                    pos2=None,
                ),
            ]

        for new_constraint in branch_constraints:
            if new_constraint in node.constraints:
                continue

            child_constraints = node.constraints + [new_constraint]
            v_cons, e_cons = _extract_agent_constraints(
                child_constraints, new_constraint.agent
            )

            agent = agent_map[new_constraint.agent]
            cat_v, cat_e, cat_p = _build_cat(node.paths, exclude_agent=agent.id)
            new_path, expanded = space_time_astar(
                instance.grid,
                agent.start,
                agent.goal,
                vertex_constraints=v_cons,
                edge_constraints=e_cons,
                h_table=h_tables[agent.id],
                max_time=max_time,
                cat_vertices=cat_v,
                cat_edges=cat_e,
                cat_permanent=cat_p,
            )
            total_low_expanded += expanded

            if new_path is None:
                continue

            child_paths = dict(node.paths)
            child_paths[agent.id] = new_path
            child_soc, _ = compute_metrics(child_paths)
            child_conflicts = len(find_all_conflicts(child_paths))

            child_node = _CTNode(
                cost=child_soc,
                constraints=child_constraints,
                paths=child_paths,
                node_id=next_node_id,
                parent_id=node.node_id,
                depth=node.depth + 1,
                added_constraint=new_constraint,
                resolved_history=node.resolved_history + [conflict],
                branch_records=branch_with_cur,
            )
            ct_children.setdefault(node.node_id, []).append(next_node_id)
            ct_nodes_by_id[next_node_id] = CTStepRecord(
                node_id=next_node_id,
                parent_id=node.node_id,
                depth=node.depth + 1,
                soc=child_soc,
                added_constraint=new_constraint,
                conflict=None,
                is_solution=False,
                is_expanded=False,
                replanned_agent=agent.id,
                replanned_path=tuple(new_path) if next_node_id <= 400 else (),
            )
            heapq.heappush(
                open_heap, (child_soc, child_conflicts, next_node_id, child_node)
            )
            next_node_id += 1

    return _finalize_result(
        solved=False,
        status="no_solution",
        t_start=t_start,
        track_memory=track_memory,
        high_expanded=high_expanded,
        low_expanded=total_low_expanded,
        initial_paths=initial_paths,
        initial_conflicts=initial_conflicts,
        all_ct_conflicts=all_ct_conflicts,
        ct_trace=ct_trace,
        ct_nodes_by_id=ct_nodes_by_id,
        ct_children=ct_children,
    )


def _finalize_result(
    *,
    solved: bool,
    status: str,
    t_start: float,
    track_memory: bool,
    high_expanded: int,
    low_expanded: int,
    paths: Optional[Dict[int, Path]] = None,
    initial_paths: Optional[Dict[int, Path]] = None,
    initial_conflicts: Optional[List[Conflict]] = None,
    resolved_conflicts: Optional[List[Conflict]] = None,
    all_ct_conflicts: Optional[List[Conflict]] = None,
    branch_trace: Optional[List[CTStepRecord]] = None,
    ct_trace: Optional[List[CTStepRecord]] = None,
    ct_nodes_by_id: Optional[Dict[int, CTStepRecord]] = None,
    ct_children: Optional[Dict[int, List[int]]] = None,
) -> SolverResult:
    runtime_ms = (time.perf_counter() - t_start) * 1000.0
    peak_kb = 0.0
    if track_memory:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_kb = peak / 1024.0

    final_paths = paths or {}
    soc, makespan = compute_metrics(final_paths) if solved else (0, 0)
    return SolverResult(
        algorithm="CBS",
        solved=solved,
        paths=final_paths,
        soc=soc,
        makespan=makespan,
        runtime_ms=runtime_ms,
        peak_memory_kb=peak_kb,
        high_level_expanded=high_expanded,
        low_level_expanded=low_expanded,
        initial_paths=initial_paths or {},
        initial_conflicts=initial_conflicts or [],
        resolved_conflicts=resolved_conflicts or [],
        all_ct_conflicts=all_ct_conflicts or [],
        branch_trace=branch_trace or [],
        ct_trace=ct_trace or [],
        ct_nodes_by_id=ct_nodes_by_id or {},
        ct_children=ct_children or {},
        status=status,
    )
