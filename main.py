"""Entry point for the INF444 Multi-Agent Pathfinding interactive visualizer."""

from __future__ import annotations

import argparse

from ui.app import MAPFVisualizerApp


def main() -> None:
    parser = argparse.ArgumentParser(
        description="INF444 MAPF — Visualisation Interactive (Cooperative A* vs CBS)"
    )
    parser.add_argument(
        "--scenario",
        default="warehouse_8",
        choices=[
            "swap_corridor",
            "cooperative_trap",
            "intersection_4",
            "bottleneck_4",
            "warehouse_8",
        ],
        help="Initial scenario to load.",
    )
    parser.add_argument(
        "--mode",
        default="cbs",
        choices=["naive", "ca", "cbs"],
        help="Initial visualization mode.",
    )
    parser.add_argument(
        "--step",
        type=float,
        default=0.0,
        help="Initial simulation timestep (useful with --screenshot).",
    )
    parser.add_argument(
        "--screenshot",
        type=str,
        default=None,
        help="Render a single frame to the given PNG path and exit.",
    )
    args = parser.parse_args()

    app = MAPFVisualizerApp(initial_scenario_key=args.scenario)
    app.set_mode(args.mode)
    app.sim_time = args.step

    if args.screenshot:
        app.save_screenshot(args.screenshot)
        return

    app.run()


if __name__ == "__main__":
    main()
