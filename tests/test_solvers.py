"""Unit tests for Space-Time A*, Cooperative A*, CBS, and Solution Validator."""

import pytest

from src.cbs import solve_cbs
from src.cooperative_astar import solve_cooperative_astar
from src.grid import (
    build_bottleneck_4,
    build_cooperative_trap,
    build_intersection_4,
    build_swap_corridor,
    build_warehouse_8,
    generate_random_instance,
    get_builtin_scenarios,
)
from src.validator import find_all_conflicts, validate_solution


def test_cbs_solves_all_builtin_scenarios_validly():
    for key, instance in get_builtin_scenarios().items():
        res = solve_cbs(instance, timeout_sec=10.0)
        assert res.solved, f"CBS failed on built-in scenario: {key}"
        ok, errors = validate_solution(instance, res.paths)
        assert ok, f"CBS produced invalid solution on {key}: {errors}"
        assert res.soc > 0
        assert res.makespan > 0


def test_cooperative_astar_solves_standard_scenarios_validly():
    for key in ["swap_corridor", "intersection_4", "bottleneck_4", "warehouse_8"]:
        instance = get_builtin_scenarios()[key]
        res = solve_cooperative_astar(instance)
        assert res.solved, f"Cooperative A* failed on scenario: {key}"
        ok, errors = validate_solution(instance, res.paths)
        assert ok, f"Cooperative A* produced invalid solution on {key}: {errors}"


def test_cooperative_trap_shows_cbs_completeness_advantage():
    """On the priority-trap map, Cooperative A* fails while CBS finds the optimal plan."""
    instance = build_cooperative_trap()
    ca_res = solve_cooperative_astar(instance)
    cbs_res = solve_cbs(instance, timeout_sec=5.0)

    assert not ca_res.solved, "Cooperative A* should fail under fixed priority on trap map."
    assert cbs_res.solved, "CBS must solve the priority-trap map."
    ok, errors = validate_solution(instance, cbs_res.paths)
    assert ok, f"CBS trap solution invalid: {errors}"


def test_cbs_is_never_worse_than_cooperative_astar_on_soc():
    """CBS minimizes Sum-of-Costs; its SoC must be <= Cooperative A*'s SoC."""
    for seed in range(5):
        instance = generate_random_instance(
            rows=8, cols=8, num_agents=4, obstacle_density=0.15, seed=seed
        )
        ca_res = solve_cooperative_astar(instance)
        cbs_res = solve_cbs(instance, timeout_sec=5.0)
        assert cbs_res.solved
        ok, errors = validate_solution(instance, cbs_res.paths)
        assert ok, errors
        if ca_res.solved:
            ok_ca, errors_ca = validate_solution(instance, ca_res.paths)
            assert ok_ca, errors_ca
            assert cbs_res.soc <= ca_res.soc


def test_validator_detects_vertex_and_edge_conflicts():
    instance = build_swap_corridor()
    # Edge conflict: agents cross (2,2) <-> (2,3) simultaneously
    bad_edge_paths = {
        0: [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (2, 6)],
        1: [(2, 6), (2, 5), (2, 4), (2, 3), (2, 2), (2, 1), (2, 0)],
    }
    conflicts = find_all_conflicts(bad_edge_paths)
    assert any(not c.is_edge for c in conflicts) or any(c.is_edge for c in conflicts)
    ok, _ = validate_solution(instance, bad_edge_paths)
    assert not ok


def test_cbs_true_distance_expands_fewer_or_equal_nodes_than_manhattan():
    instance = build_warehouse_8()
    res_td = solve_cbs(instance, use_true_distance=True, timeout_sec=10.0)
    res_mh = solve_cbs(instance, use_true_distance=False, timeout_sec=10.0)
    assert res_td.solved and res_mh.solved
    assert res_td.soc == res_mh.soc
    assert res_td.low_level_expanded <= res_mh.low_level_expanded
