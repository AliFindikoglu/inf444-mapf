"""Experimental evaluation, benchmarking, and publication-quality plot generation for INF444 MAPF."""

from __future__ import annotations

import os
import sys
from pathlib import Path as FilePath
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for headless plot generation
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Ensure project root is on sys.path when executed directly
PROJECT_ROOT = FilePath(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.cbs import solve_cbs
from src.cooperative_astar import solve_cooperative_astar
from src.grid import generate_random_instance, get_builtin_scenarios
from src.validator import validate_solution

PLOTS_DIR = PROJECT_ROOT / "experiments" / "plots"
RESULTS_DIR = PROJECT_ROOT / "experiments"

# Clean academic matplotlib styling
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "legend.fontsize": 9,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linestyle": "--",
        "figure.dpi": 220,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    }
)

COLOR_CA = "#E67E22"    # Warm orange for Cooperative A*
COLOR_CBS = "#2563EB"   # Royal blue for CBS (Optimal)
COLOR_MH = "#DC2626"    # Red for Manhattan heuristic
COLOR_TD = "#16A34A"    # Green for True-Distance BFS heuristic


def run_builtin_benchmark() -> pd.DataFrame:
    """Evaluate both solvers on the 5 didactic built-in scenarios."""
    rows: List[Dict] = []
    for key, inst in get_builtin_scenarios().items():
        for algo_name, solver_fn in [
            ("Cooperative A*", lambda x: solve_cooperative_astar(x, track_memory=True)),
            ("CBS", lambda x: solve_cbs(x, timeout_sec=10.0, max_ct_nodes=15000, track_memory=True)),
        ]:
            res = solver_fn(inst)
            violations = 0
            if res.solved:
                ok, errs = validate_solution(inst, res.paths)
                violations = 0 if ok else len(errs)
            rows.append(
                {
                    "scenario_key": key,
                    "scenario_name": inst.name,
                    "agents": len(inst.agents),
                    "algorithm": algo_name,
                    "solved": res.solved,
                    "status": res.status,
                    "violations": violations,
                    "soc": res.soc if res.solved else np.nan,
                    "makespan": res.makespan if res.solved else np.nan,
                    "runtime_ms": round(res.runtime_ms, 3),
                    "hl_nodes": res.high_level_expanded,
                    "ll_states": res.low_level_expanded,
                    "memory_kb": round(res.peak_memory_kb, 1),
                }
            )
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "results_scenarios.csv", index=False)
    return df


def run_scaling_benchmark(
    agent_counts: List[int] = [2, 4, 6, 8, 10, 12, 14],
    trials_per_k: int = 12,
    grid_size: int = 10,
    obstacle_density: float = 0.15,
    cbs_timeout: float = 2.0,
) -> pd.DataFrame:
    """Benchmark Cooperative A* vs CBS as agent density increases."""
    rows: List[Dict] = []
    for k in agent_counts:
        print(f"[Scaling] Running k={k} agents ({trials_per_k} random {grid_size}x{grid_size} grids)...")
        for trial in range(trials_per_k):
            seed = 1000 + k * 100 + trial
            inst = generate_random_instance(
                rows=grid_size,
                cols=grid_size,
                num_agents=k,
                obstacle_density=obstacle_density,
                seed=seed,
                name=f"Rand_{grid_size}x{grid_size}_k{k}_s{trial}",
            )

            # 1. Cooperative A*
            ca_res = solve_cooperative_astar(inst, use_true_distance=True, track_memory=True)
            ca_viol = 0
            if ca_res.solved:
                ok, errs = validate_solution(inst, ca_res.paths)
                ca_viol = 0 if ok else len(errs)

            # 2. CBS (Optimal)
            cbs_res = solve_cbs(
                inst,
                use_true_distance=True,
                timeout_sec=cbs_timeout,
                max_ct_nodes=5000,
                track_memory=True,
            )
            cbs_viol = 0
            if cbs_res.solved:
                ok, errs = validate_solution(inst, cbs_res.paths)
                cbs_viol = 0 if ok else len(errs)

            for algo, res, viol in [
                ("Cooperative A*", ca_res, ca_viol),
                ("CBS", cbs_res, cbs_viol),
            ]:
                rows.append(
                    {
                        "agents": k,
                        "trial": trial,
                        "seed": seed,
                        "algorithm": algo,
                        "solved": res.solved,
                        "status": res.status,
                        "violations": viol,
                        "soc": res.soc if res.solved else np.nan,
                        "makespan": res.makespan if res.solved else np.nan,
                        "runtime_ms": res.runtime_ms,
                        "hl_nodes": res.high_level_expanded,
                        "ll_states": res.low_level_expanded,
                        "memory_kb": res.peak_memory_kb,
                    }
                )

    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "results_scaling.csv", index=False)
    return df


def run_heuristic_ablation(
    densities: List[float] = [0.10, 0.20, 0.30],
    trials_per_d: int = 12,
    grid_size: int = 12,
    num_agents: int = 6,
) -> pd.DataFrame:
    """Compare Manhattan vs True-Distance (BFS) heuristics inside CBS across obstacle densities."""
    rows: List[Dict] = []
    for d in densities:
        print(f"[Heuristic Ablation] Running obstacle density={int(d*100)}% ({trials_per_d} trials)...")
        for trial in range(trials_per_d):
            seed = 5000 + int(d * 100) * 100 + trial
            inst = generate_random_instance(
                rows=grid_size,
                cols=grid_size,
                num_agents=num_agents,
                obstacle_density=d,
                seed=seed,
            )
            for h_name, use_td in [("Manhattan", False), ("True-Distance (BFS)", True)]:
                res = solve_cbs(
                    inst,
                    use_true_distance=use_td,
                    timeout_sec=2.0,
                    max_ct_nodes=4000,
                    track_memory=False,
                )
                rows.append(
                    {
                        "obstacle_pct": int(d * 100),
                        "trial": trial,
                        "heuristic": h_name,
                        "solved": res.solved,
                        "runtime_ms": res.runtime_ms,
                        "ll_states": res.low_level_expanded,
                        "hl_nodes": res.high_level_expanded,
                    }
                )
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "results_heuristics.csv", index=False)
    return df


def generate_plots(df_scale: pd.DataFrame, df_heur: pd.DataFrame) -> None:
    """Generate 4 clean, French-labeled academic figures for the INF444 report."""
    os.makedirs(PLOTS_DIR, exist_ok=True)
    agent_counts = sorted(df_scale["agents"].unique())

    ca = df_scale[df_scale["algorithm"] == "Cooperative A*"]
    cbs = df_scale[df_scale["algorithm"] == "CBS"]

    # ------------------------------------------------------------------
    # Figure 1: Success Rate (%) and Runtime (ms, log scale)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))

    ca_succ = ca.groupby("agents")["solved"].mean() * 100.0
    cbs_succ = cbs.groupby("agents")["solved"].mean() * 100.0
    ax1.plot(agent_counts, ca_succ, marker="o", linewidth=2.2, color=COLOR_CA, label="Cooperative A*")
    ax1.plot(agent_counts, cbs_succ, marker="s", linewidth=2.2, color=COLOR_CBS, label="CBS (Optimal)")
    ax1.set_title("Taux de succès vs Nombre d'agents")
    ax1.set_xlabel("Nombre d'agents (k) — Grille 10×10, 15% obstacles")
    ax1.set_ylabel("Instances résolues (%)")
    ax1.set_ylim(-5, 108)
    ax1.set_xticks(agent_counts)
    ax1.legend(loc="lower left")

    ca_time = ca.groupby("agents")["runtime_ms"].mean()
    cbs_time = cbs.groupby("agents")["runtime_ms"].mean()
    ax2.plot(agent_counts, ca_time, marker="o", linewidth=2.2, color=COLOR_CA, label="Cooperative A*")
    ax2.plot(agent_counts, cbs_time, marker="s", linewidth=2.2, color=COLOR_CBS, label="CBS (Optimal)")
    ax2.axhline(2000.0, color="#64748B", linestyle=":", linewidth=1.3, label="Timeout CBS (2000 ms)")
    ax2.set_yscale("log")
    ax2.set_title("Temps d'exécution moyen (échelle log)")
    ax2.set_xlabel("Nombre d'agents (k)")
    ax2.set_ylabel("Temps moyen (ms)")
    ax2.set_xticks(agent_counts)
    ax2.legend(loc="upper left")

    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "fig1_scaling_time_success.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 2: Explored States (LL A*) and Peak Memory (KB)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))

    ca_ll = ca.groupby("agents")["ll_states"].mean()
    cbs_ll = cbs.groupby("agents")["ll_states"].mean()
    ax1.plot(agent_counts, ca_ll, marker="o", linewidth=2.2, color=COLOR_CA, label="Cooperative A*")
    ax1.plot(agent_counts, cbs_ll, marker="s", linewidth=2.2, color=COLOR_CBS, label="CBS (Optimal)")
    ax1.set_yscale("log")
    ax1.set_title("États Space-Time A* explorés (échelle log)")
    ax1.set_xlabel("Nombre d'agents (k)")
    ax1.set_ylabel("États explorés moyens")
    ax1.set_xticks(agent_counts)
    ax1.legend(loc="upper left")

    ca_mem = ca.groupby("agents")["memory_kb"].mean()
    cbs_mem = cbs.groupby("agents")["memory_kb"].mean()
    ax2.plot(agent_counts, ca_mem, marker="o", linewidth=2.2, color=COLOR_CA, label="Cooperative A*")
    ax2.plot(agent_counts, cbs_mem, marker="s", linewidth=2.2, color=COLOR_CBS, label="CBS (Optimal)")
    ax2.set_yscale("log")
    ax2.set_title("Complexité spatiale : Mémoire pic (échelle log)")
    ax2.set_xlabel("Nombre d'agents (k)")
    ax2.set_ylabel("Mémoire pic moyenne (Ko)")
    ax2.set_xticks(agent_counts)
    ax2.legend(loc="upper left")

    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "fig2_states_memory.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 3: Solution Quality (SoC and Makespan on mutually solved instances)
    # ------------------------------------------------------------------
    merged = pd.merge(
        ca[ca["solved"]][["agents", "trial", "soc", "makespan"]],
        cbs[cbs["solved"]][["agents", "trial", "soc", "makespan"]],
        on=["agents", "trial"],
        suffixes=("_ca", "_cbs"),
    )
    valid_k = sorted(merged["agents"].unique())

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    x = np.arange(len(valid_k))
    w = 0.36

    soc_ca = merged.groupby("agents")["soc_ca"].mean().reindex(valid_k)
    soc_cbs = merged.groupby("agents")["soc_cbs"].mean().reindex(valid_k)
    ax1.bar(x - w / 2, soc_ca, width=w, color=COLOR_CA, label="Cooperative A*")
    ax1.bar(x + w / 2, soc_cbs, width=w, color=COLOR_CBS, label="CBS (Optimal)")
    ax1.set_title("Qualité : Sum of Costs (SoC) moyen")
    ax1.set_xlabel("Nombre d'agents (k) — Instances résolues par les deux")
    ax1.set_ylabel("Sum of Costs (pas cumulés)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([str(k) for k in valid_k])
    ax1.legend(loc="upper left")

    mk_ca = merged.groupby("agents")["makespan_ca"].mean().reindex(valid_k)
    mk_cbs = merged.groupby("agents")["makespan_cbs"].mean().reindex(valid_k)
    ax2.bar(x - w / 2, mk_ca, width=w, color=COLOR_CA, label="Cooperative A*")
    ax2.bar(x + w / 2, mk_cbs, width=w, color=COLOR_CBS, label="CBS (Optimal)")
    ax2.set_title("Qualité : Makespan moyen")
    ax2.set_xlabel("Nombre d'agents (k)")
    ax2.set_ylabel("Makespan (pas de temps)")
    ax2.set_xticks(x)
    ax2.set_xticklabels([str(k) for k in valid_k])
    ax2.legend(loc="upper left")

    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "fig3_quality_soc_makespan.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 4: Heuristic Ablation (Manhattan vs True-Distance BFS)
    # ------------------------------------------------------------------
    dens_list = sorted(df_heur["obstacle_pct"].unique())
    mh = df_heur[(df_heur["heuristic"] == "Manhattan") & (df_heur["solved"])]
    td = df_heur[(df_heur["heuristic"] == "True-Distance (BFS)") & (df_heur["solved"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    x_d = np.arange(len(dens_list))

    mh_ll = mh.groupby("obstacle_pct")["ll_states"].mean().reindex(dens_list)
    td_ll = td.groupby("obstacle_pct")["ll_states"].mean().reindex(dens_list)
    ax1.bar(x_d - w / 2, mh_ll, width=w, color=COLOR_MH, label="Manhattan")
    ax1.bar(x_d + w / 2, td_ll, width=w, color=COLOR_TD, label="True-Distance (BFS)")
    ax1.set_title("Impact de l'heuristique : États A* explorés")
    ax1.set_xlabel("Densité d'obstacles (%) — Grille 12×12, 6 agents")
    ax1.set_ylabel("États Space-Time A* moyens")
    ax1.set_xticks(x_d)
    ax1.set_xticklabels([f"{d}%" for d in dens_list])
    ax1.legend(loc="upper left")

    mh_t = mh.groupby("obstacle_pct")["runtime_ms"].mean().reindex(dens_list)
    td_t = td.groupby("obstacle_pct")["runtime_ms"].mean().reindex(dens_list)
    ax2.bar(x_d - w / 2, mh_t, width=w, color=COLOR_MH, label="Manhattan")
    ax2.bar(x_d + w / 2, td_t, width=w, color=COLOR_TD, label="True-Distance (BFS)")
    ax2.set_title("Impact de l'heuristique : Temps CBS moyen")
    ax2.set_xlabel("Densité d'obstacles (%)")
    ax2.set_ylabel("Temps moyen (ms)")
    ax2.set_xticks(x_d)
    ax2.set_xticklabels([f"{d}%" for d in dens_list])
    ax2.legend(loc="upper left")

    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "fig4_heuristic_ablation.png")
    plt.close(fig)


def print_summary(df_scen: pd.DataFrame, df_scale: pd.DataFrame, df_heur: pd.DataFrame) -> None:
    print("\n================ BUILT-IN SCENARIOS ================")
    print(df_scen.to_string(index=False))

    print("\n================ VALIDATION CHECK ==================")
    total_viol = int(df_scen["violations"].sum() + df_scale["violations"].sum())
    print(f"Total constraint violations across all solved plans: {total_viol}")

    print("\n================ SCALING SUMMARY ===================")
    summary = (
        df_scale.groupby(["agents", "algorithm"])
        .agg(
            success_pct=("solved", lambda s: round(s.mean() * 100, 1)),
            avg_time_ms=("runtime_ms", lambda s: round(s.mean(), 2)),
            avg_ll=("ll_states", lambda s: round(s.mean(), 1)),
            avg_mem_kb=("memory_kb", lambda s: round(s.mean(), 1)),
        )
        .reset_index()
    )
    print(summary.to_string(index=False))

    print("\n================ HEURISTIC ABLATION ================")
    h_sum = (
        df_heur[df_heur["solved"]]
        .groupby(["obstacle_pct", "heuristic"])
        .agg(
            avg_ll=("ll_states", lambda s: round(s.mean(), 1)),
            avg_time_ms=("runtime_ms", lambda s: round(s.mean(), 2)),
        )
        .reset_index()
    )
    print(h_sum.to_string(index=False))


def main() -> None:
    df_scen = run_builtin_benchmark()
    df_scale = run_scaling_benchmark()
    df_heur = run_heuristic_ablation()
    generate_plots(df_scale, df_heur)
    print_summary(df_scen, df_scale, df_heur)
    print(f"\nPlots saved to: {PLOTS_DIR}")


if __name__ == "__main__":
    main()
