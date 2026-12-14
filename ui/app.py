"""Interactive Pygame visualization and didactic simulator for MAPF."""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import pygame

from src.cbs import solve_cbs
from src.cooperative_astar import solve_cooperative_astar
from src.grid import (
    AGENT_PALETTE,
    AgentSpec,
    MAPFInstance,
    Position,
    generate_random_instance,
    get_builtin_scenarios,
)
from src.heuristics import compute_true_distance_table
from src.space_time_astar import CTStepRecord, Constraint, SolverResult
from src.validator import Conflict, Path, find_all_conflicts, position_at
from ui.ct_graph_view import CTGraphOverlay

# UI Color Theme (Clean Slate Dark + Crisp Light Grid)
BG_WINDOW = (18, 23, 33)
BG_PANEL = (27, 34, 48)
BG_SIDEBAR = (22, 29, 42)
BG_CARD = (35, 44, 62)
BG_ROW_ALT = (30, 39, 56)
BG_ROW_ACTIVE = (52, 68, 98)
BORDER_CARD = (56, 69, 94)

GRID_BG = (243, 246, 250)
GRID_LINE = (210, 218, 228)
OBSTACLE_COLOR = (44, 53, 69)
OBSTACLE_BORDER = (28, 35, 46)

TEXT_PRIMARY = (238, 242, 248)
TEXT_MUTED = (160, 172, 192)
ACCENT_BLUE = (59, 130, 246)
ACCENT_CYAN = (6, 182, 212)
ACCENT_GREEN = (34, 197, 94)
ACCENT_RED = (239, 68, 68)
ACCENT_AMBER = (245, 158, 11)
BTN_IDLE = (45, 56, 78)
BTN_HOVER = (62, 77, 106)
SCROLL_TRACK = (25, 32, 45)
SCROLL_THUMB = (88, 110, 148)
SCROLL_THUMB_ACTIVE = (120, 148, 196)


@dataclass
class Button:
    """Clickable rectangular UI button."""

    rect: pygame.Rect
    label: Callable[[], str] | str
    on_click: Callable[[], None]
    active: Callable[[], bool] = lambda: False
    accent: Tuple[int, int, int] = ACCENT_BLUE

    def text(self) -> str:
        return self.label() if callable(self.label) else self.label


@dataclass(frozen=True)
class SidebarEntry:
    """Two-line structured entry for the right sidebar (CT Tree / Branch / Coop. A* / Naive)."""

    line1: str
    line2: str
    dot_color: Tuple[int, int, int]
    jump_time: Optional[int]
    highlight_cells: Tuple[Position, ...]
    focus_agents: Tuple[int, ...]
    banner_text: str
    line2_color: Tuple[int, int, int] = TEXT_MUTED
    indent: int = 0
    toggle_key: Optional[Tuple[str, int]] = None
    is_expanded: bool = False


def _blend_color(
    c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float
) -> Tuple[int, int, int]:
    """Blend `c1` towards `c2` by factor `t` in [0, 1]."""
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _format_constraint_short(c: Constraint) -> str:
    p1 = f"({c.pos1[0]},{c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]},{c.pos2[1]})"
        return f"Non A{c.agent} {p1}->{p2}"
    return f"Non A{c.agent}@{p1} t{c.time}"


def _format_constraint_verbose(c: Constraint) -> str:
    p1 = f"({c.pos1[0]},{c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]},{c.pos2[1]})"
        return f"Interdire A{c.agent} {p1}->{p2} à t={c.time}"
    return f"Interdire A{c.agent} en {p1} à t={c.time}"


class MAPFVisualizerApp:
    """Interactive Pygame application for exploring MAPF problems and AI solvers."""

    DEFAULT_W = 1480
    DEFAULT_H = 820
    CONTROL_W = 400
    SIDEBAR_W = 370
    ROW_H = 38

    MODE_NAIVE = "naive"
    MODE_CA = "ca"
    MODE_CBS = "cbs"

    TAB_CBS = "cbs"
    TAB_TREE = "tree"
    TAB_NAIVE = "naive"

    def __init__(self, initial_scenario_key: str = "warehouse_8") -> None:
        pygame.init()
        info = pygame.display.Info()
        if info.current_w and info.current_w > 900:
            self.WINDOW_W = min(self.DEFAULT_W, max(1280, info.current_w - 50))
            self.WINDOW_H = min(self.DEFAULT_H, max(720, info.current_h - 70))
        else:
            self.WINDOW_W = self.DEFAULT_W
            self.WINDOW_H = self.DEFAULT_H

        pygame.display.set_caption(
            "INF444 — Multi-Agent Pathfinding (MAPF) : Cooperative A* vs CBS"
        )
        self.screen = pygame.display.set_mode((self.WINDOW_W, self.WINDOW_H))
        self.clock = pygame.time.Clock()

        # Load clean Unicode-capable system fonts
        font_candidates = ["DejaVu Sans", "Ubuntu", "Liberation Sans", "Arial"]
        self.font_title = pygame.font.SysFont(font_candidates, 20, bold=True)
        self.font_sub = pygame.font.SysFont(font_candidates, 15, bold=True)
        self.font_body = pygame.font.SysFont(font_candidates, 14)
        self.font_small = pygame.font.SysFont(font_candidates, 12)
        self.font_coord = pygame.font.SysFont(font_candidates, 10)
        self.font_mono = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 11
        )
        self.font_mono_bold = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 10, bold=True
        )
        self.font_mono_table = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 13
        )

        self.scenarios = get_builtin_scenarios()
        self.scenario_keys = list(self.scenarios.keys())
        self.current_key = initial_scenario_key
        self.random_seed = 42
        self.instance: MAPFInstance = self.scenarios[self.current_key].copy()

        # Solver outputs
        self.ca_result: Optional[SolverResult] = None
        self.cbs_result: Optional[SolverResult] = None
        self.view_mode: str = self.MODE_CBS

        # Conflict sidebar & scrollbar state
        self.conflict_tab: str = self.TAB_CBS
        self.conflict_scroll_px: float = 0.0
        self.dragging_scrollbar: bool = False
        self.drag_offset_y: float = 0.0
        self.selected_conflict_idx: Optional[int] = None
        self.expanded_ca_agents: set[int] = set()
        self.expanded_ct_nodes: set[int] = {0}
        self.expanded_branch_nodes: set[int] = set()
        self.ct_graph = CTGraphOverlay()

        # Playback state
        self.playing: bool = False
        self.sim_time: float = 0.0
        self.speed_steps_per_sec: float = 2.0
        self.show_paths: bool = True
        self.show_conflict_markers: bool = True

        # Interactive drag/click placement for agent starts (Ai) and goals (Gi)
        self.moving_target: Optional[Tuple[int, str]] = None  # (agent_index, "start" | "goal")
        self.moving_origin: Optional[Position] = None

        self.buttons: List[Button] = []
        self._build_buttons()
        self.recompute_solutions()

    # ------------------------------------------------------------------
    # Region Coordinates
    # ------------------------------------------------------------------
    @property
    def map_area_w(self) -> int:
        return self.WINDOW_W - self.CONTROL_W - self.SIDEBAR_W

    @property
    def control_x(self) -> int:
        return self.map_area_w

    @property
    def sidebar_x(self) -> int:
        return self.WINDOW_W - self.SIDEBAR_W

    def _conflict_list_geometry(self) -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect]:
        """Return `(list_box, up_btn, down_btn, track_rect)` for the conflict sidebar."""
        lx = self.sidebar_x + 14
        ly = 112
        lw = self.SIDEBAR_W - 28
        lh = self.WINDOW_H - ly - 38
        list_box = pygame.Rect(lx, ly, lw, lh)

        bar_w = 14
        bx = lx + lw - bar_w - 3
        up_btn = pygame.Rect(bx, ly + 3, bar_w, 18)
        down_btn = pygame.Rect(bx, ly + lh - 21, bar_w, 18)
        track_rect = pygame.Rect(bx, up_btn.bottom + 2, bar_w, down_btn.top - up_btn.bottom - 4)
        return list_box, up_btn, down_btn, track_rect

    # ------------------------------------------------------------------
    # UI Layout & Actions
    # ------------------------------------------------------------------
    def _build_buttons(self) -> None:
        self.buttons.clear()
        px = self.control_x + 16
        pw = self.CONTROL_W - 32

        # 1. Scenario selector buttons (2 columns)
        scen_labels = [
            ("swap_corridor", "1. Couloir (Swap)"),
            ("cooperative_trap", "2. Piège Priorité"),
            ("intersection_4", "3. Carrefour (4)"),
            ("bottleneck_4", "4. Goulet (4)"),
            ("warehouse_8", "5. Entrepôt (8)"),
        ]
        bw = (pw - 8) // 2
        bh = 28
        sy = 72
        for idx, (key, label) in enumerate(scen_labels):
            col = idx % 2
            row = idx // 2
            rect = pygame.Rect(px + col * (bw + 8), sy + row * (bh + 6), bw, bh)
            self.buttons.append(
                Button(
                    rect=rect,
                    label=label,
                    on_click=lambda k=key: self.load_builtin(k),
                    active=lambda k=key: self.current_key == k,
                )
            )

        # Random scenario button in slot 6
        rand_rect = pygame.Rect(px + bw + 8, sy + 2 * (bh + 6), bw, bh)
        self.buttons.append(
            Button(
                rect=rand_rect,
                label="6. Aléatoire (R)",
                on_click=self.load_random,
                active=lambda: self.current_key == "random",
                accent=ACCENT_AMBER,
            )
        )

        # Add / Remove agent buttons
        ay = sy + 3 * (bh + 6) + 4
        abw = (pw - 8) // 2
        self.buttons.append(
            Button(
                rect=pygame.Rect(px, ay, abw, 26),
                label="- Agent",
                on_click=self.remove_agent,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + abw + 8, ay, abw, 26),
                label="+ Agent",
                on_click=self.add_agent,
            )
        )

        # 2. Algorithm / Didactic View Mode buttons
        my = 248
        mw = (pw - 12) // 3
        self.buttons.append(
            Button(
                rect=pygame.Rect(px, my, mw, 32),
                label="Naïf (Conflits)",
                on_click=lambda: self.set_mode(self.MODE_NAIVE),
                active=lambda: self.view_mode == self.MODE_NAIVE,
                accent=ACCENT_RED,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + mw + 6, my, mw, 32),
                label="Coop. A*",
                on_click=lambda: self.set_mode(self.MODE_CA),
                active=lambda: self.view_mode == self.MODE_CA,
                accent=ACCENT_AMBER,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + 2 * (mw + 6), my, mw, 32),
                label="CBS (Optimal)",
                on_click=lambda: self.set_mode(self.MODE_CBS),
                active=lambda: self.view_mode == self.MODE_CBS,
                accent=ACCENT_GREEN,
            )
        )

        # 3. Playback controls
        cy = 326
        cw = (pw - 18) // 4
        self.buttons.append(
            Button(
                rect=pygame.Rect(px, cy, cw, 30),
                label="|< Début",
                on_click=self.reset_playback,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + cw + 6, cy, cw, 30),
                label="< Pas -1",
                on_click=lambda: self.step_by(-1),
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + 2 * (cw + 6), cy, cw, 30),
                label="Lecture/Pause",
                on_click=self.toggle_play,
                active=lambda: self.playing,
                accent=ACCENT_GREEN,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + 3 * (cw + 6), cy, cw, 30),
                label="Pas +1 >",
                on_click=lambda: self.step_by(1),
            )
        )

        # Speed & visual toggles
        ty = cy + 36
        tw = (pw - 12) // 3
        self.buttons.append(
            Button(
                rect=pygame.Rect(px, ty, tw, 26),
                label="Vitesse x1/x2/x4",
                on_click=self.cycle_speed,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + tw + 6, ty, tw, 26),
                label="Trajectoires",
                on_click=self.toggle_paths,
                active=lambda: self.show_paths,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(px + 2 * (tw + 6), ty, tw, 26),
                label="Marqueurs",
                on_click=self.toggle_conflicts,
                active=lambda: self.show_conflict_markers,
                accent=ACCENT_AMBER,
            )
        )

        # 4. Right Sidebar Filter Tabs (3 tabs — adapts to CBS vs Coop. A*)
        sx = self.sidebar_x + 14
        sw = (self.SIDEBAR_W - 28 - 12) // 3
        self.buttons.append(
            Button(
                rect=pygame.Rect(sx, 72, sw, 30),
                label=lambda: (
                    f"Résumé ({len(self.instance.agents)})"
                    if self.view_mode == self.MODE_CA
                    else f"Branche ({len(self.cbs_result.branch_trace) if self.cbs_result else 0})"
                ),
                on_click=lambda: self.set_conflict_tab(self.TAB_CBS),
                active=lambda: self.conflict_tab == self.TAB_CBS,
                accent=ACCENT_AMBER,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(sx + sw + 6, 72, sw, 30),
                label=lambda: (
                    f"Réservé ({self._ca_reservation_count()})"
                    if self.view_mode == self.MODE_CA
                    else f"Arbre CT ({len(self.cbs_result.ct_trace) if self.cbs_result else 0})"
                ),
                on_click=lambda: self.set_conflict_tab(self.TAB_TREE),
                active=lambda: self.conflict_tab == self.TAB_TREE,
                accent=ACCENT_BLUE,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(sx + 2 * (sw + 6), 72, sw, 30),
                label=lambda: (
                    f"Naïf ({len(self.cbs_result.initial_conflicts) if self.cbs_result else 0})"
                ),
                on_click=lambda: self.set_conflict_tab(self.TAB_NAIVE),
                active=lambda: self.conflict_tab == self.TAB_NAIVE,
                accent=ACCENT_RED,
            )
        )
        # Visual CT & Agent Graph button in sidebar header (top-right)
        self.buttons.append(
            Button(
                rect=pygame.Rect(self.WINDOW_W - 124, 16, 110, 26),
                label="Graphes (G)",
                on_click=lambda: self.ct_graph.toggle(
                    default_algo="ca" if self.view_mode == self.MODE_CA else "cbs"
                ),
                active=lambda: self.ct_graph.visible,
                accent=ACCENT_CYAN,
            )
        )

    def set_conflict_tab(self, tab: str) -> None:
        self.conflict_tab = tab
        self.conflict_scroll_px = 0.0
        self.selected_conflict_idx = None

    def load_builtin(self, key: str) -> None:
        self.current_key = key
        self.instance = get_builtin_scenarios()[key].copy()
        self.recompute_solutions()

    def load_random(self) -> None:
        self.current_key = "random"
        num_agents = max(2, min(10, len(self.instance.agents)))
        self.random_seed += 1
        self.instance = generate_random_instance(
            rows=9,
            cols=10,
            num_agents=num_agents,
            obstacle_density=0.18,
            seed=self.random_seed,
            name=f"Aléatoire #{self.random_seed}",
        )
        self.recompute_solutions()

    def add_agent(self) -> None:
        occupied_starts = {a.start for a in self.instance.agents}
        occupied_goals = {a.goal for a in self.instance.agents}
        free_starts = [
            p for p in self.instance.grid.free_cells() if p not in occupied_starts
        ]
        free_goals = [
            p for p in self.instance.grid.free_cells() if p not in occupied_goals
        ]
        if not free_starts or not free_goals or len(self.instance.agents) >= 14:
            return

        random.shuffle(free_starts)
        chosen: Optional[Tuple[Position, Position]] = None
        for start in free_starts:
            reachable = compute_true_distance_table(self.instance.grid, start)
            candidates = [g for g in free_goals if g != start and g in reachable]
            if candidates:
                chosen = (start, random.choice(candidates))
                break

        if chosen is None:
            return

        start, goal = chosen
        new_id = len(self.instance.agents)
        color = AGENT_PALETTE[new_id % len(AGENT_PALETTE)]
        self.instance.agents.append(
            AgentSpec(id=new_id, start=start, goal=goal, color=color)
        )
        self.recompute_solutions()

    def remove_agent(self) -> None:
        if len(self.instance.agents) <= 2:
            return
        self.instance.agents.pop()
        self.recompute_solutions()

    def set_mode(self, mode: str) -> None:
        self.view_mode = mode
        self.playing = False
        self.sim_time = 0.0
        if mode == self.MODE_NAIVE:
            self.set_conflict_tab(self.TAB_NAIVE)
        else:
            self.set_conflict_tab(self.TAB_CBS)

    def reset_playback(self) -> None:
        self.playing = False
        self.sim_time = 0.0

    def toggle_play(self) -> None:
        if self.sim_time >= self._max_timestep():
            self.sim_time = 0.0
        self.playing = not self.playing

    def step_by(self, delta: int) -> None:
        self.playing = False
        target = int(round(self.sim_time)) + delta
        self.sim_time = float(max(0, min(self._max_timestep(), target)))

    def cycle_speed(self) -> None:
        speeds = [1.0, 2.0, 4.0]
        idx = speeds.index(self.speed_steps_per_sec) if self.speed_steps_per_sec in speeds else 0
        self.speed_steps_per_sec = speeds[(idx + 1) % len(speeds)]

    def toggle_paths(self) -> None:
        self.show_paths = not self.show_paths

    def toggle_conflicts(self) -> None:
        self.show_conflict_markers = not self.show_conflict_markers

    def recompute_solutions(self) -> None:
        self.playing = False
        self.sim_time = 0.0
        self.conflict_scroll_px = 0.0
        self.selected_conflict_idx = None
        self.expanded_ca_agents.clear()
        self.expanded_ct_nodes = {0}
        self.expanded_branch_nodes.clear()
        self.moving_target = None
        self.moving_origin = None
        self.ca_result = solve_cooperative_astar(self.instance, track_memory=True)
        self.cbs_result = solve_cbs(
            self.instance, timeout_sec=10.0, max_ct_nodes=15000, track_memory=True
        )

    # ------------------------------------------------------------------
    # Active Paths & Conflicts Helper
    # ------------------------------------------------------------------
    def _active_paths(self) -> Dict[int, Path]:
        if self.view_mode == self.MODE_NAIVE:
            if self.cbs_result and self.cbs_result.initial_paths:
                return self.cbs_result.initial_paths
            if self.ca_result and self.ca_result.initial_paths:
                return self.ca_result.initial_paths
            return {}
        if self.view_mode == self.MODE_CA:
            return self.ca_result.paths if self.ca_result and self.ca_result.solved else {}
        return self.cbs_result.paths if self.cbs_result and self.cbs_result.solved else {}

    def _displayed_conflicts(self) -> List[Conflict]:
        if not self.cbs_result:
            return []
        if self.conflict_tab == self.TAB_NAIVE:
            return self.cbs_result.initial_conflicts
        if self.conflict_tab == self.TAB_TREE:
            return self.cbs_result.all_ct_conflicts
        return self.cbs_result.resolved_conflicts

    def _ca_reservation_count(self) -> int:
        if not self.ca_result or not self.ca_result.solved:
            return 0
        return sum(len(p) for p in self.ca_result.paths.values())

    def _format_ct_record(
        self,
        rec: CTStepRecord,
        step_num: int = 0,
        parent_soc: Optional[int] = None,
    ) -> SidebarEntry:
        """Format a CBS winning-branch node in plain French + [N#] ID."""
        if rec.parent_id is None:
            head = f"Racine [N{rec.node_id}] | Coût : {rec.soc}"
            cons_banner = f"Racine [N{rec.node_id}] (Coût {rec.soc}) : plus courts chemins indépendants"
        else:
            delta = (rec.soc - parent_soc) if parent_soc is not None else 0
            delta_str = f"(+{delta})" if delta > 0 else ""
            c_txt = (
                _format_constraint_short(rec.added_constraint)
                if rec.added_constraint
                else ""
            )
            c_full = (
                _format_constraint_verbose(rec.added_constraint)
                if rec.added_constraint
                else ""
            )
            head = f"Étape {step_num} [N{rec.node_id}] | {rec.soc}{delta_str} | {c_txt}"
            cons_banner = f"Étape {step_num} [N{rec.node_id}] (Coût {rec.soc}{delta_str}) : {c_full}"

        if rec.is_solution or rec.conflict is None:
            cells: Tuple[Position, ...] = (
                (rec.added_constraint.pos1,) if rec.added_constraint else ()
            )
            focus: Tuple[int, ...] = (
                (rec.added_constraint.agent,) if rec.added_constraint else ()
            )
            j_time = rec.added_constraint.time if rec.added_constraint else self._max_timestep()
            return SidebarEntry(
                line1=head,
                line2="★ SOLUTION OPTIMALE (0 conflit !)",
                dot_color=ACCENT_GREEN,
                jump_time=j_time,
                highlight_cells=cells,
                focus_agents=focus,
                banner_text=f"{cons_banner}  →  SOLUTION OPTIMALE (0 conflit !)",
                line2_color=ACCENT_GREEN,
            )

        conf = rec.conflict
        p1 = f"({conf.pos1[0]},{conf.pos1[1]})"
        if conf.is_edge and conf.pos2 is not None:
            p2 = f"({conf.pos2[0]},{conf.pos2[1]})"
            sub = f"t={conf.time} : A{conf.agent1} & A{conf.agent2} échangent {p1}<->{p2}"
            cells = (conf.pos1, conf.pos2)
            dot = ACCENT_CYAN
        else:
            sub = f"t={conf.time} : A{conf.agent1} & A{conf.agent2} collision en {p1}"
            cells = (conf.pos1,)
            dot = ACCENT_AMBER

        focus_set = [conf.agent1, conf.agent2]
        if rec.added_constraint and rec.added_constraint.agent not in focus_set:
            focus_set.append(rec.added_constraint.agent)

        return SidebarEntry(
            line1=head,
            line2=sub,
            dot_color=dot,
            jump_time=conf.time,
            highlight_cells=cells,
            focus_agents=tuple(focus_set),
            banner_text=f"{cons_banner}  →  {sub}",
            line2_color=TEXT_MUTED,
        )

    def _sidebar_entries(self) -> List[SidebarEntry]:
        """Return structured 2-line sidebar entries for the active mode & tab."""
        entries: List[SidebarEntry] = []

        # Cooperative A* mode: show VS Code-style expandable Priority Summary or Reservation Table
        if self.view_mode == self.MODE_CA and self.conflict_tab != self.TAB_NAIVE:
            if self.conflict_tab == self.TAB_CBS:
                ca = self.ca_result
                for rank, agent in enumerate(self.instance.agents, start=1):
                    is_exp = agent.id in self.expanded_ca_agents
                    arrow = "▼" if is_exp else "▶"
                    if ca and ca.solved and agent.id in ca.paths:
                        path = ca.paths[agent.id]
                        cost = max(0, len(path) - 1)
                        waits = sum(
                            1 for i in range(1, len(path)) if path[i] == path[i - 1]
                        )
                        traces = ca.agent_traces.get(agent.id, [])
                        ev_cnt = sum(1 for tr in traces if tr.is_conflict_event)
                        ev_str = f"  évèn.={ev_cnt}" if ev_cnt else ""
                        entries.append(
                            SidebarEntry(
                                line1=f"{arrow} P{rank:<2} A{agent.id}  {agent.start} -> {agent.goal}",
                                line2=f"coût={cost}  attente={waits}{ev_str}  [OK]",
                                dot_color=agent.color,
                                jump_time=None,
                                highlight_cells=(agent.start, agent.goal),
                                focus_agents=(agent.id,),
                                banner_text=f"Priorité P{rank} — A{agent.id} : {agent.start}->{agent.goal} (coût={cost}, attentes={waits})",
                                line2_color=ACCENT_GREEN,
                                indent=0,
                                toggle_key=("ca", agent.id),
                                is_expanded=is_exp,
                            )
                        )
                    else:
                        traces = ca.agent_traces.get(agent.id, []) if ca else []
                        entries.append(
                            SidebarEntry(
                                line1=f"{arrow} P{rank:<2} A{agent.id}  {agent.start} -> {agent.goal}",
                                line2="BLOQUÉ par un agent prioritaire",
                                dot_color=ACCENT_RED,
                                jump_time=0,
                                highlight_cells=(agent.start,),
                                focus_agents=(agent.id,),
                                banner_text=f"Priorité P{rank} — A{agent.id} bloqué par les réservations précédentes !",
                                line2_color=ACCENT_RED,
                                indent=0,
                                toggle_key=("ca", agent.id),
                                is_expanded=is_exp,
                            )
                        )

                    # Expand per-timestep decision trace directly underneath (VS Code tree style)
                    if is_exp and ca and agent.id in ca.agent_traces:
                        for tr in ca.agent_traces[agent.id]:
                            if tr.action == "CIBLE":
                                dot_c, l2_c = ACCENT_GREEN, ACCENT_GREEN
                            elif tr.action in ("ATTENTE", "CÉDER", "BLOQUÉ"):
                                dot_c, l2_c = ACCENT_RED, ACCENT_AMBER
                            elif tr.action == "DÉTOUR" or tr.is_conflict_event:
                                dot_c, l2_c = ACCENT_CYAN, ACCENT_CYAN
                            else:
                                dot_c, l2_c = agent.color, TEXT_MUTED

                            hl_cells = (tr.pos,) + tuple(
                                bc for bc in tr.blocked_cells if bc != tr.pos
                            )
                            entries.append(
                                SidebarEntry(
                                    line1=f"t={tr.time:<2} {tr.action:<7} {tr.pos}",
                                    line2=tr.reason,
                                    dot_color=dot_c,
                                    jump_time=tr.time,
                                    highlight_cells=hl_cells,
                                    focus_agents=(agent.id,),
                                    banner_text=f"A{agent.id} (P{rank}) à t={tr.time} : {tr.reason}",
                                    line2_color=l2_c,
                                    indent=1,
                                )
                            )
                return entries

            # TAB_TREE -> Chronological Space-Time Reservation Table
            if self.ca_result and self.ca_result.solved:
                max_t = max((len(p) for p in self.ca_result.paths.values()), default=0)
                agent_colors = {a.id: a.color for a in self.instance.agents}
                for t in range(max_t):
                    for rank, agent in enumerate(self.instance.agents, start=1):
                        path = self.ca_result.paths.get(agent.id, [])
                        if t < len(path):
                            pos = path[t]
                            is_goal_lock = t == len(path) - 1
                            status = "VERROU CIBLE (t >= arrivée)" if is_goal_lock else "Cellule réservée"
                            entries.append(
                                SidebarEntry(
                                    line1=f"t={t:<2}  A{agent.id} (P{rank})  en {pos}",
                                    line2=status,
                                    dot_color=agent_colors.get(agent.id, ACCENT_AMBER),
                                    jump_time=t,
                                    highlight_cells=(pos,),
                                    focus_agents=(agent.id,),
                                    banner_text=f"Réservation Coop. A* : A{agent.id} occupe {pos} à t={t}",
                                    line2_color=ACCENT_GREEN if is_goal_lock else TEXT_MUTED,
                                )
                            )
            return entries

        # CBS Branch: Winning optimal branch with VS Code-style expandable per-t replanned path!
        if self.cbs_result and self.conflict_tab == self.TAB_CBS:
            agent_colors = {a.id: a.color for a in self.instance.agents}
            branch_entries: List[SidebarEntry] = []
            prev_soc: Optional[int] = None
            for step_idx, rec in enumerate(self.cbs_result.branch_trace):
                has_detail = bool(rec.replanned_path) or (
                    rec.node_id == 0 and bool(self.cbs_result.initial_conflicts)
                )
                is_exp = rec.node_id in self.expanded_branch_nodes
                arrow = ("▼ " if is_exp else "▶ ") if has_detail else "  "
                base = self._format_ct_record(
                    rec, step_num=step_idx, parent_soc=prev_soc
                )
                prev_soc = rec.soc
                branch_entries.append(
                    SidebarEntry(
                        line1=f"{arrow}{base.line1}",
                        line2=base.line2,
                        dot_color=base.dot_color,
                        jump_time=base.jump_time,
                        highlight_cells=base.highlight_cells,
                        focus_agents=base.focus_agents,
                        banner_text=base.banner_text,
                        line2_color=base.line2_color,
                        indent=0,
                        toggle_key=("branch", rec.node_id) if has_detail else None,
                        is_expanded=is_exp,
                    )
                )
                if is_exp:
                    if rec.node_id == 0:
                        for c_idx, cf in enumerate(self.cbs_result.initial_conflicts):
                            c_cells = (cf.pos1, cf.pos2) if cf.pos2 else (cf.pos1,)
                            c_desc = (
                                f"Arête A{cf.agent1}<->A{cf.agent2} {cf.pos1}<->{cf.pos2}"
                                if cf.is_edge
                                else f"Sommet A{cf.agent1}&A{cf.agent2} en {cf.pos1}"
                            )
                            branch_entries.append(
                                SidebarEntry(
                                    line1=f"t={cf.time:<2} Conflit Racine #{c_idx+1}",
                                    line2=c_desc,
                                    dot_color=ACCENT_RED,
                                    jump_time=cf.time,
                                    highlight_cells=c_cells,
                                    focus_agents=(cf.agent1, cf.agent2),
                                    banner_text=f"Racine N0 à t={cf.time} : {c_desc}",
                                    line2_color=ACCENT_AMBER,
                                    indent=1,
                                )
                            )
                    elif rec.replanned_agent is not None and rec.replanned_path:
                        aid = rec.replanned_agent
                        rpath = rec.replanned_path
                        cons = rec.added_constraint
                        a_col = agent_colors.get(aid, ACCENT_BLUE)
                        for t, pos in enumerate(rpath):
                            if t == 0:
                                act, reason = "DÉPART", f"A{aid} part de {pos}"
                                dcol, l2c = a_col, TEXT_MUTED
                            elif t == len(rpath) - 1:
                                act, reason = "CIBLE", f"A{aid} atteint {pos} (coût={t})"
                                dcol, l2c = ACCENT_GREEN, ACCENT_GREEN
                            elif pos == rpath[t - 1]:
                                act = "ATTENTE"
                                if cons and cons.time == t:
                                    reason = f"ATTENTE (respecte {_format_constraint_short(cons)})"
                                else:
                                    reason = f"ATTENTE en {pos} (évitement)"
                                dcol, l2c = ACCENT_AMBER, ACCENT_AMBER
                            else:
                                act = "PAS"
                                if cons and cons.time == t:
                                    reason = f"DÉTOUR -> {pos} (respecte {_format_constraint_short(cons)})"
                                    dcol, l2c = ACCENT_CYAN, ACCENT_CYAN
                                else:
                                    reason = f"Pas {rpath[t-1]} -> {pos}"
                                    dcol, l2c = a_col, TEXT_MUTED

                            hl = (pos,)
                            if cons and cons.time == t and cons.pos1 != pos:
                                hl = (pos, cons.pos1)
                            branch_entries.append(
                                SidebarEntry(
                                    line1=f"t={t:<2} A{aid} {act:<7} {pos}",
                                    line2=reason,
                                    dot_color=dcol,
                                    jump_time=t,
                                    highlight_cells=hl,
                                    focus_agents=(aid,),
                                    banner_text=f"N{rec.node_id} replanifie A{aid} à t={t} : {reason}",
                                    line2_color=l2c,
                                    indent=1,
                                )
                            )
            return branch_entries

        # CBS CT Tree: Real VS Code-style collapsible binary Constraint Tree!
        if self.cbs_result and self.conflict_tab == self.TAB_TREE:
            nodes = self.cbs_result.ct_nodes_by_id
            children_map = self.cbs_result.ct_children
            win_ids = {rec.node_id for rec in self.cbs_result.branch_trace}
            tree_entries: List[SidebarEntry] = []

            def visit(nid: int, depth: int) -> None:
                if nid not in nodes:
                    return
                rec = nodes[nid]
                ch = [c for c in children_map.get(nid, []) if c in nodes]
                has_ch = bool(ch)
                is_exp = nid in self.expanded_ct_nodes
                arrow = ("▼ " if is_exp else "▶ ") if has_ch else "• "
                star = " ★" if (nid in win_ids and nid != 0) else ""

                if rec.parent_id is None:
                    l1 = f"{arrow}Racine [N0] | Coût : {rec.soc}"
                    banner_prefix = f"Racine [N0] (Coût {rec.soc})"
                else:
                    p_soc = nodes[rec.parent_id].soc if rec.parent_id in nodes else rec.soc
                    delta = rec.soc - p_soc
                    d_str = f"(+{delta})" if delta > 0 else ""
                    c_txt = (
                        _format_constraint_short(rec.added_constraint)
                        if rec.added_constraint
                        else ""
                    )
                    c_full = (
                        _format_constraint_verbose(rec.added_constraint)
                        if rec.added_constraint
                        else ""
                    )
                    l1 = f"{arrow}[N{nid}]{star} | {rec.soc}{d_str} | {c_txt}"
                    banner_prefix = f"[N{nid}] de [N{rec.parent_id}] (Coût {rec.soc}{d_str}) : {c_full}"

                if rec.is_solution:
                    l2 = "★ SOLUTION OPTIMALE (0 conflit !)"
                    dcol, l2c = ACCENT_GREEN, ACCENT_GREEN
                    j_t = rec.added_constraint.time if rec.added_constraint else self._max_timestep()
                    hl_c: Tuple[Position, ...] = (
                        (rec.added_constraint.pos1,) if rec.added_constraint else ()
                    )
                    f_ag: Tuple[int, ...] = (
                        (rec.added_constraint.agent,) if rec.added_constraint else ()
                    )
                    b_txt = f"{banner_prefix}  →  SOLUTION OPTIMALE !"
                elif not rec.is_expanded:
                    l2 = "(non développé — élagué)"
                    dcol, l2c = TEXT_MUTED, TEXT_MUTED
                    j_t = rec.added_constraint.time if rec.added_constraint else None
                    hl_c = (rec.added_constraint.pos1,) if rec.added_constraint else ()
                    f_ag = (rec.added_constraint.agent,) if rec.added_constraint else ()
                    b_txt = f"{banner_prefix}  (non développé — élagué par coût optimal)"
                elif rec.conflict is not None:
                    cf = rec.conflict
                    p1 = f"({cf.pos1[0]},{cf.pos1[1]})"
                    if cf.is_edge and cf.pos2 is not None:
                        p2 = f"({cf.pos2[0]},{cf.pos2[1]})"
                        l2 = f"t={cf.time} : A{cf.agent1} & A{cf.agent2} échangent {p1}<->{p2}"
                        hl_c = (cf.pos1, cf.pos2)
                    else:
                        l2 = f"t={cf.time} : A{cf.agent1} & A{cf.agent2} collision en {p1}"
                        hl_c = (cf.pos1,)
                    dcol = ACCENT_AMBER if nid in win_ids else ACCENT_BLUE
                    l2c = ACCENT_AMBER if nid in win_ids else TEXT_MUTED
                    j_t = cf.time
                    f_ag = (cf.agent1, cf.agent2)
                    b_txt = f"{banner_prefix}  →  {l2}"
                else:
                    l2 = "0 conflit"
                    dcol, l2c, j_t, hl_c, f_ag = ACCENT_BLUE, TEXT_MUTED, None, (), ()
                    b_txt = banner_prefix

                tree_entries.append(
                    SidebarEntry(
                        line1=l1,
                        line2=l2,
                        dot_color=dcol,
                        jump_time=j_t,
                        highlight_cells=hl_c,
                        focus_agents=f_ag,
                        banner_text=b_txt,
                        line2_color=l2c,
                        indent=depth,
                        toggle_key=("ct", nid) if has_ch else None,
                        is_expanded=is_exp,
                    )
                )
                if has_ch and is_exp:
                    for c_id in ch:
                        visit(c_id, depth + 1)

            if 0 in nodes:
                visit(0, 0)
            return tree_entries

        # Naive initial conflicts
        confs = self._displayed_conflicts()
        for idx, c in enumerate(confs):
            if c.is_edge and c.pos2 is not None:
                entries.append(
                    SidebarEntry(
                        line1=f"#{idx+1:<3} t={c.time:<2} Conflit d'Arête (Swap)",
                        line2=f"A{c.agent1} <-> A{c.agent2}  {c.pos1} <-> {c.pos2}",
                        dot_color=ACCENT_CYAN,
                        jump_time=c.time,
                        highlight_cells=(c.pos1, c.pos2),
                        focus_agents=(c.agent1, c.agent2),
                        banner_text=f"Conflit d'arête (Naïf) à t={c.time} : A{c.agent1} & A{c.agent2} échangent {c.pos1}<->{c.pos2}",
                    )
                )
            else:
                entries.append(
                    SidebarEntry(
                        line1=f"#{idx+1:<3} t={c.time:<2} Conflit de Sommet",
                        line2=f"A{c.agent1} & A{c.agent2} collision en {c.pos1}",
                        dot_color=ACCENT_RED,
                        jump_time=c.time,
                        highlight_cells=(c.pos1,),
                        focus_agents=(c.agent1, c.agent2),
                        banner_text=f"Conflit de sommet (Naïf) à t={c.time} : A{c.agent1} & A{c.agent2} en {c.pos1}",
                    )
                )
        return entries

    def _max_scroll_px(self) -> float:
        list_box, _, _, _ = self._conflict_list_geometry()
        content_h = len(self._sidebar_entries()) * self.ROW_H + 8
        return float(max(0, content_h - list_box.h))

    def _scroll_conflicts_by(self, delta_px: float) -> None:
        max_s = self._max_scroll_px()
        self.conflict_scroll_px = max(0.0, min(max_s, self.conflict_scroll_px + delta_px))

    def _scrollbar_thumb_rect(self, track_rect: pygame.Rect) -> pygame.Rect:
        list_box, _, _, _ = self._conflict_list_geometry()
        content_h = max(1, len(self._sidebar_entries()) * self.ROW_H + 8)
        if content_h <= list_box.h:
            return pygame.Rect(track_rect.x, track_rect.y, track_rect.w, track_rect.h)
        ratio = list_box.h / content_h
        thumb_h = max(28, int(track_rect.h * ratio))
        max_s = self._max_scroll_px()
        scroll_frac = (self.conflict_scroll_px / max_s) if max_s > 0 else 0.0
        thumb_y = track_rect.y + int((track_rect.h - thumb_h) * scroll_frac)
        return pygame.Rect(track_rect.x, thumb_y, track_rect.w, thumb_h)

    def _max_timestep(self) -> int:
        paths = self._active_paths()
        if not paths:
            return 0
        return max(max(0, len(p) - 1) for p in paths.values())

    # ------------------------------------------------------------------
    # Grid Geometry & Mouse Interaction
    # ------------------------------------------------------------------
    def _grid_geometry(self) -> Tuple[int, int, int]:
        avail_w = self.map_area_w - 48
        avail_h = self.WINDOW_H - 140
        cell = min(
            avail_w // max(1, self.instance.grid.cols),
            avail_h // max(1, self.instance.grid.rows),
            76,
        )
        grid_w = cell * self.instance.grid.cols
        grid_h = cell * self.instance.grid.rows
        ox = (self.map_area_w - grid_w) // 2
        oy = 88 + (avail_h - grid_h) // 2
        return ox, oy, cell

    def _pixel_to_cell(self, mx: int, my: int) -> Optional[Position]:
        if mx >= self.control_x:
            return None
        ox, oy, cell = self._grid_geometry()
        if mx < ox or my < oy:
            return None
        col = (mx - ox) // cell
        row = (my - oy) // cell
        pos = (row, col)
        return pos if self.instance.grid.in_bounds(pos) else None

    def _find_agent_at_cell(self, pos: Position) -> Optional[int]:
        """Return index of agent currently rendered at `pos` (or starting at `pos`)."""
        paths = self._active_paths()
        t_cur = int(round(self.sim_time))
        for idx, agent in enumerate(self.instance.agents):
            cur_pos = position_at(paths[agent.id], t_cur) if (paths and agent.id in paths) else agent.start
            if cur_pos == pos:
                return idx
        for idx, agent in enumerate(self.instance.agents):
            if agent.start == pos:
                return idx
        return None

    def _find_goal_at_cell(self, pos: Position) -> Optional[int]:
        for idx, agent in enumerate(self.instance.agents):
            if agent.goal == pos:
                return idx
        return None

    def _can_place_moving(self, pos: Position) -> bool:
        if self.moving_target is None or not self.instance.grid.is_free(pos):
            return False
        a_idx, kind = self.moving_target
        for idx, agent in enumerate(self.instance.agents):
            if idx == a_idx:
                continue
            if kind == "start" and agent.start == pos:
                return False
            if kind == "goal" and agent.goal == pos:
                return False
        return True

    def _commit_move(self, pos: Position) -> bool:
        if self.moving_target is None or not self._can_place_moving(pos):
            return False
        a_idx, kind = self.moving_target
        old = self.instance.agents[a_idx]
        if kind == "start":
            if old.start == pos:
                self.moving_target = None
                self.moving_origin = None
                return True
            self.instance.agents[a_idx] = AgentSpec(
                id=old.id, start=pos, goal=old.goal, color=old.color
            )
        else:
            if old.goal == pos:
                self.moving_target = None
                self.moving_origin = None
                return True
            self.instance.agents[a_idx] = AgentSpec(
                id=old.id, start=old.start, goal=pos, color=old.color
            )
        self.recompute_solutions()
        return True

    def _handle_grid_click(self, mx: int, my: int, button: int = 1) -> None:
        pos = self._pixel_to_cell(mx, my)
        if pos is None:
            return

        # Right-click: cancel active move, or pick up a goal (Gi) directly
        if button == 3:
            if self.moving_target is not None:
                self.moving_target = None
                self.moving_origin = None
                return
            g_idx = self._find_goal_at_cell(pos)
            if g_idx is not None:
                self.playing = False
                self.sim_time = 0.0
                self.moving_target = (g_idx, "goal")
                self.moving_origin = pos
            return

        # Left-click while carrying an agent start/goal -> place it here
        if self.moving_target is not None:
            if self._can_place_moving(pos):
                self._commit_move(pos)
            return

        # Left-click on an agent (Ai) -> pick up its start position
        a_idx = self._find_agent_at_cell(pos)
        if a_idx is not None:
            self.playing = False
            self.sim_time = 0.0
            self.moving_target = (a_idx, "start")
            self.moving_origin = pos
            return

        # Left-click on a goal (Gi) (with no agent on top) -> pick up its goal position
        g_idx = self._find_goal_at_cell(pos)
        if g_idx is not None:
            self.playing = False
            self.sim_time = 0.0
            self.moving_target = (g_idx, "goal")
            self.moving_origin = pos
            return

        # Left-click on empty cell or wall -> toggle obstacle
        if pos in self.instance.grid.obstacles:
            self.instance.grid.obstacles.remove(pos)
        else:
            self.instance.grid.obstacles.add(pos)
        self.recompute_solutions()

    def _handle_sidebar_click(self, mx: int, my: int) -> bool:
        """Handle clicks inside the conflict sidebar (rows & scrollbar). Returns True if consumed."""
        if mx < self.sidebar_x:
            return False

        list_box, up_btn, down_btn, track_rect = self._conflict_list_geometry()
        if up_btn.collidepoint((mx, my)):
            self._scroll_conflicts_by(-self.ROW_H * 2)
            return True
        if down_btn.collidepoint((mx, my)):
            self._scroll_conflicts_by(self.ROW_H * 2)
            return True

        thumb_rect = self._scrollbar_thumb_rect(track_rect)
        if thumb_rect.collidepoint((mx, my)):
            self.dragging_scrollbar = True
            self.drag_offset_y = my - thumb_rect.y
            return True

        if track_rect.collidepoint((mx, my)):
            if my < thumb_rect.y:
                self._scroll_conflicts_by(-list_box.h * 0.8)
            else:
                self._scroll_conflicts_by(list_box.h * 0.8)
            return True

        # Clicking a sidebar row expands/collapses agent folders (VS Code style) or jumps to t!
        row_area = pygame.Rect(list_box.x, list_box.y, list_box.w - 20, list_box.h)
        if row_area.collidepoint((mx, my)):
            entries = self._sidebar_entries()
            rel_y = (my - list_box.y - 4) + self.conflict_scroll_px
            idx = int(rel_y // self.ROW_H)
            if 0 <= idx < len(entries):
                clicked = entries[idx]
                if clicked.toggle_key is not None:
                    kind, target_id = clicked.toggle_key
                    if kind == "ca":
                        target_set = self.expanded_ca_agents
                    elif kind == "ct":
                        target_set = self.expanded_ct_nodes
                    else:
                        target_set = self.expanded_branch_nodes

                    if target_id in target_set:
                        target_set.remove(target_id)
                    else:
                        target_set.add(target_id)
                    self.selected_conflict_idx = idx
                    if clicked.jump_time is not None:
                        self.playing = False
                        self.sim_time = float(min(self._max_timestep(), clicked.jump_time))
                elif self.selected_conflict_idx == idx:
                    self.selected_conflict_idx = None
                else:
                    self.selected_conflict_idx = idx
                    jump_t = clicked.jump_time
                    if jump_t is not None:
                        self.playing = False
                        max_t = self._max_timestep()
                        self.sim_time = float(min(max_t, jump_t))
            return True

        return False

    def _handle_scrollbar_drag(self, my: int) -> None:
        if not self.dragging_scrollbar:
            return
        _, _, _, track_rect = self._conflict_list_geometry()
        thumb_rect = self._scrollbar_thumb_rect(track_rect)
        usable = track_rect.h - thumb_rect.h
        if usable <= 0:
            self.conflict_scroll_px = 0.0
            return
        new_thumb_y = max(track_rect.y, min(track_rect.y + usable, my - self.drag_offset_y))
        frac = (new_thumb_y - track_rect.y) / usable
        self.conflict_scroll_px = frac * self._max_scroll_px()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _cell_center(self, pos: Position, ox: int, oy: int, cell: int) -> Tuple[int, int]:
        return ox + pos[1] * cell + cell // 2, oy + pos[0] * cell + cell // 2

    def draw(self) -> None:
        self.screen.fill(BG_WINDOW)
        self._draw_header()
        self._draw_grid_scene()
        self._draw_control_panel()
        self._draw_conflict_sidebar()
        self._draw_buttons()
        self.ct_graph.draw(
            self.screen,
            self.cbs_result,
            ca_result=self.ca_result,
            instance=self.instance,
            view_mode=self.view_mode,
        )

    def _draw_header(self) -> None:
        title = self.font_title.render(
            f"Scénario : {self.instance.name}", True, TEXT_PRIMARY
        )
        self.screen.blit(title, (24, 18))
        desc = self.font_body.render(self.instance.description, True, TEXT_MUTED)
        self.screen.blit(desc, (24, 46))

    def _draw_grid_scene(self) -> None:
        ox, oy, cell = self._grid_geometry()
        rows, cols = self.instance.grid.rows, self.instance.grid.cols
        board_rect = pygame.Rect(ox, oy, cols * cell, rows * cell)
        pygame.draw.rect(self.screen, GRID_BG, board_rect, border_radius=8)

        # Draw cells, obstacles, and bottom-right cell coordinates
        for r in range(rows):
            for c in range(cols):
                rect = pygame.Rect(ox + c * cell, oy + r * cell, cell, cell)
                is_obs = (r, c) in self.instance.grid.obstacles
                if is_obs:
                    pygame.draw.rect(self.screen, OBSTACLE_COLOR, rect)
                    pygame.draw.rect(self.screen, OBSTACLE_BORDER, rect, 1)
                    coord_color = GRID_BG
                else:
                    pygame.draw.rect(self.screen, GRID_LINE, rect, 1)
                    coord_color = OBSTACLE_COLOR

                coord_surf = self.font_coord.render(f"({r},{c})", True, coord_color)
                self.screen.blit(
                    coord_surf,
                    (
                        rect.right - coord_surf.get_width() - 3,
                        rect.bottom - coord_surf.get_height() - 1,
                    ),
                )

        paths = self._active_paths()
        entries_shown = self._sidebar_entries()
        selected_entry: Optional[SidebarEntry] = (
            entries_shown[self.selected_conflict_idx]
            if (
                self.selected_conflict_idx is not None
                and 0 <= self.selected_conflict_idx < len(entries_shown)
            )
            else None
        )
        focus_set = set(selected_entry.focus_agents) if selected_entry else set()

        # Draw planned trajectories (dim non-focused agents when a conflict/node is selected)
        if self.show_paths and paths:
            # Draw dimmed background paths first, then focused paths on top
            for draw_focused in (False, True):
                for agent in self.instance.agents:
                    is_focused = (not focus_set) or (agent.id in focus_set)
                    if is_focused != draw_focused:
                        continue
                    path = paths.get(agent.id, [])
                    if len(path) >= 2:
                        pts = [self._cell_center(p, ox, oy, cell) for p in path]
                        if is_focused:
                            width = 4 if focus_set else 3
                            pygame.draw.lines(self.screen, agent.color, False, pts, width)
                        else:
                            dim_col = _blend_color(agent.color, GRID_BG, 0.72)
                            pygame.draw.lines(self.screen, dim_col, False, pts, 1)

        # Draw goals (colored frame + G_i label)
        for agent in self.instance.agents:
            is_focused = (not focus_set) or (agent.id in focus_set)
            g_col = agent.color if is_focused else _blend_color(agent.color, GRID_BG, 0.65)
            gr, gc = agent.goal
            pad = max(5, cell // 7)
            grect = pygame.Rect(
                ox + gc * cell + pad,
                oy + gr * cell + pad,
                cell - 2 * pad,
                cell - 2 * pad,
            )
            pygame.draw.rect(
                self.screen, g_col, grect, 3 if is_focused else 1, border_radius=6
            )
            g_lbl = self.font_small.render(f"G{agent.id}", True, g_col)
            self.screen.blit(g_lbl, (grect.x + 4, grect.y + 2))

        # Time-aware conflict markers: show only conflicts occurring at current timestep `t`
        # (prevents visual clutter when many conflicts exist across different timesteps)
        t_cur = int(round(self.sim_time))
        show_diamond_conflicts = (
            self.view_mode != self.MODE_CA or self.conflict_tab == self.TAB_NAIVE
        )
        confs_shown = self._displayed_conflicts() if show_diamond_conflicts else []
        if self.show_conflict_markers and confs_shown:
            seen_cells = set()
            for conf in confs_shown:
                if conf.time != t_cur:
                    continue
                if conf.pos1 in seen_cells:
                    continue
                seen_cells.add(conf.pos1)
                cx, cy = self._cell_center(conf.pos1, ox, oy, cell)
                d = max(8, cell // 4)
                diamond = [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)]
                marker_col = (
                    ACCENT_RED if self.conflict_tab == self.TAB_NAIVE else ACCENT_AMBER
                )
                pygame.draw.polygon(self.screen, marker_col, diamond, 3)

        # Highlight specifically selected entry from sidebar
        if selected_entry is not None:
            for cpos in selected_entry.highlight_cells:
                hl_rect = pygame.Rect(
                    ox + cpos[1] * cell + 2,
                    oy + cpos[0] * cell + 2,
                    cell - 4,
                    cell - 4,
                )
                pygame.draw.rect(self.screen, ACCENT_CYAN, hl_rect, 3, border_radius=6)
                cx, cy = self._cell_center(cpos, ox, oy, cell)
                d = max(8, cell // 4)
                diamond = [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)]
                pygame.draw.polygon(self.screen, ACCENT_CYAN, diamond, 2)

        # Draw agents (interpolated smoothly between t_floor and t_ceil; focused agents on top)
        t_floor = int(math.floor(self.sim_time))
        t_ceil = int(math.ceil(self.sim_time))
        alpha = self.sim_time - t_floor
        radius = max(11, int(cell * 0.32))

        for draw_focused in (False, True):
            for agent in self.instance.agents:
                is_focused = (not focus_set) or (agent.id in focus_set)
                if is_focused != draw_focused:
                    continue

                if paths and agent.id in paths:
                    p0 = position_at(paths[agent.id], t_floor)
                    p1 = position_at(paths[agent.id], t_ceil)
                else:
                    p0 = p1 = agent.start

                x0, y0 = self._cell_center(p0, ox, oy, cell)
                x1, y1 = self._cell_center(p1, ox, oy, cell)
                ax = int(x0 + (x1 - x0) * alpha)
                ay = int(y0 + (y1 - y0) * alpha)

                # Arrival halo if agent is at goal
                at_goal = p0 == agent.goal and p1 == agent.goal
                if at_goal and paths and is_focused:
                    pygame.draw.circle(self.screen, ACCENT_GREEN, (ax, ay), radius + 4, 3)

                body_col = (
                    agent.color if is_focused else _blend_color(agent.color, GRID_BG, 0.65)
                )
                pygame.draw.circle(self.screen, body_col, (ax, ay), radius)
                ring_col = ACCENT_CYAN if (focus_set and is_focused) else (255, 255, 255)
                pygame.draw.circle(
                    self.screen, ring_col, (ax, ay), radius, 3 if (focus_set and is_focused) else 2
                )

                lbl = self.font_sub.render(f"A{agent.id}", True, (255, 255, 255))
                self.screen.blit(
                    lbl, (ax - lbl.get_width() // 2, ay - lbl.get_height() // 2)
                )

        # Active collision burst in Naive mode!
        if self.view_mode == self.MODE_NAIVE and paths:
            t_check = int(round(self.sim_time))
            for conf in find_all_conflicts(paths):
                if conf.time == t_check:
                    if conf.is_edge and conf.pos2 is not None:
                        x0, y0 = self._cell_center(conf.pos1, ox, oy, cell)
                        x1, y1 = self._cell_center(conf.pos2, ox, oy, cell)
                        mx, my = (x0 + x1) // 2, (y0 + y1) // 2
                    else:
                        mx, my = self._cell_center(conf.pos1, ox, oy, cell)
                    pygame.draw.circle(self.screen, ACCENT_RED, (mx, my), radius + 10, 4)
                    warn = self.font_sub.render("COLLISION !", True, ACCENT_RED)
                    self.screen.blit(warn, (mx - warn.get_width() // 2, my - radius - 26))

        # Interactive drag/drop placement preview for moving agent start (Ai) or goal (Gi)
        if self.moving_target is not None:
            m_idx, m_kind = self.moving_target
            m_agent = self.instance.agents[m_idx]
            orig_pos = m_agent.start if m_kind == "start" else m_agent.goal
            orig_rect = pygame.Rect(
                ox + orig_pos[1] * cell + 2,
                oy + orig_pos[0] * cell + 2,
                cell - 4,
                cell - 4,
            )
            pygame.draw.rect(self.screen, ACCENT_CYAN, orig_rect, 3, border_radius=6)

            hover_cell = self._pixel_to_cell(*pygame.mouse.get_pos())
            if hover_cell is not None:
                valid = self._can_place_moving(hover_cell)
                hrect = pygame.Rect(
                    ox + hover_cell[1] * cell + 3,
                    oy + hover_cell[0] * cell + 3,
                    cell - 6,
                    cell - 6,
                )
                if valid:
                    pygame.draw.rect(self.screen, ACCENT_GREEN, hrect, 3, border_radius=6)
                    hx, hy = self._cell_center(hover_cell, ox, oy, cell)
                    if m_kind == "start":
                        pygame.draw.circle(self.screen, m_agent.color, (hx, hy), radius, 3)
                        lbl = self.font_small.render(f"A{m_agent.id}", True, m_agent.color)
                    else:
                        lbl = self.font_small.render(f"G{m_agent.id}", True, m_agent.color)
                    self.screen.blit(
                        lbl, (hx - lbl.get_width() // 2, hy - lbl.get_height() // 2)
                    )
                else:
                    pygame.draw.rect(self.screen, ACCENT_RED, hrect, 3, border_radius=6)
                    pygame.draw.line(
                        self.screen, ACCENT_RED, hrect.topleft, hrect.bottomright, 2
                    )
                    pygame.draw.line(
                        self.screen, ACCENT_RED, hrect.topright, hrect.bottomleft, 2
                    )

        # Status / Moving / Selected-Node Inspector banner above the grid
        if self.moving_target is not None:
            m_idx, m_kind = self.moving_target
            m_agent = self.instance.agents[m_idx]
            tag = f"DÉPART A{m_agent.id}" if m_kind == "start" else f"CIBLE G{m_agent.id}"
            self._draw_grid_banner(
                board_rect,
                f"Déplacement {tag} — Cliquez ou déposez sur une case libre (Clic droit / Échap : annuler)",
                ACCENT_CYAN,
            )
        elif self.view_mode == self.MODE_CA and self.ca_result and not self.ca_result.solved:
            self._draw_grid_banner(
                board_rect,
                "ÉCHEC DE COOPERATIVE A* : Blocage dû à l'ordre de priorité fixe !",
                ACCENT_RED,
            )
        elif self.view_mode == self.MODE_CBS and self.cbs_result and not self.cbs_result.solved:
            self._draw_grid_banner(
                board_rect,
                f"CBS : Aucune solution trouvée ({self.cbs_result.status})",
                ACCENT_RED,
            )
        elif selected_entry is not None and selected_entry.banner_text:
            self._draw_grid_banner(
                board_rect,
                selected_entry.banner_text,
                selected_entry.dot_color,
            )

        # Bottom timeline bar
        max_t = self._max_timestep()
        bar_y = self.WINDOW_H - 34
        info_txt = (
            f"t = {self.sim_time:.1f} / {max_t}  |  "
            f"Vitesse x{self.speed_steps_per_sec:.0f}  |  "
            f"[Espace] Lecture  [←/→] Pas  [Clic grille] Mur"
        )
        t_surf = self.font_body.render(info_txt, True, TEXT_MUTED)
        self.screen.blit(t_surf, (24, bar_y))

    def _draw_grid_banner(
        self, board_rect: pygame.Rect, message: str, color: Tuple[int, int, int]
    ) -> None:
        txt = self.font_small.render(message, True, color)
        if txt.get_width() > self.map_area_w - 40:
            txt = self.font_coord.render(message, True, color)
        bw = min(self.map_area_w - 20, max(board_rect.w - 16, txt.get_width() + 24))
        bx = (self.map_area_w - bw) // 2
        by = max(68, board_rect.y - 38)
        banner = pygame.Rect(bx, by, bw, 30)
        pygame.draw.rect(self.screen, (25, 20, 28), banner, border_radius=7)
        pygame.draw.rect(self.screen, color, banner, 2, border_radius=7)
        self.screen.blit(
            txt,
            (
                banner.centerx - txt.get_width() // 2,
                banner.centery - txt.get_height() // 2,
            ),
        )

    def _draw_control_panel(self) -> None:
        cx = self.control_x
        pygame.draw.rect(
            self.screen,
            BG_PANEL,
            pygame.Rect(cx, 0, self.CONTROL_W, self.WINDOW_H),
        )
        pygame.draw.line(self.screen, BORDER_CARD, (cx, 0), (cx, self.WINDOW_H), 2)

        px = cx + 16
        pw = self.CONTROL_W - 32

        hdr = self.font_title.render("Contrôle & Métriques", True, TEXT_PRIMARY)
        self.screen.blit(hdr, (px, 18))
        sub = self.font_small.render(
            f"Agents : {len(self.instance.agents)}   |   Grille : {self.instance.grid.rows}x{self.instance.grid.cols}",
            True,
            TEXT_MUTED,
        )
        self.screen.blit(sub, (px, 45))

        self.screen.blit(
            self.font_sub.render("Mode de Planification / Visualisation", True, TEXT_PRIMARY),
            (px, 224),
        )
        self.screen.blit(
            self.font_sub.render("Contrôle Temporel (Pas-à-Pas)", True, TEXT_PRIMARY),
            (px, 302),
        )

        # Comparison Card: Cooperative A* vs CBS
        card1 = pygame.Rect(px, 404, pw, 206)
        pygame.draw.rect(self.screen, BG_CARD, card1, border_radius=8)
        pygame.draw.rect(self.screen, BORDER_CARD, card1, 1, border_radius=8)
        self.screen.blit(
            self.font_sub.render("Comparaison Directe (Même Carte)", True, TEXT_PRIMARY),
            (px + 12, 414),
        )

        headers = f"{'Métrique':<16} {'Coop. A*':>10} {'CBS (Opt.)':>11}"
        self.screen.blit(
            self.font_mono_table.render(headers, True, ACCENT_BLUE), (px + 12, 442)
        )

        ca = self.ca_result
        cbs = self.cbs_result
        rows_data = [
            (
                "Statut",
                "Résolu" if (ca and ca.solved) else "Échec",
                "Résolu" if (cbs and cbs.solved) else (cbs.status if cbs else "-"),
            ),
            (
                "Sum of Costs",
                str(ca.soc) if (ca and ca.solved) else "-",
                str(cbs.soc) if (cbs and cbs.solved) else "-",
            ),
            (
                "Makespan",
                str(ca.makespan) if (ca and ca.solved) else "-",
                str(cbs.makespan) if (cbs and cbs.solved) else "-",
            ),
            (
                "Temps (ms)",
                f"{ca.runtime_ms:.2f}" if ca else "-",
                f"{cbs.runtime_ms:.2f}" if cbs else "-",
            ),
            (
                "Nœuds CT (HL)",
                "0",
                str(cbs.high_level_expanded) if cbs else "-",
            ),
            (
                "États A* (LL)",
                str(ca.low_level_expanded) if ca else "-",
                str(cbs.low_level_expanded) if cbs else "-",
            ),
            (
                "Mémoire (Ko)",
                f"{ca.peak_memory_kb:.0f}" if ca else "-",
                f"{cbs.peak_memory_kb:.0f}" if cbs else "-",
            ),
        ]
        for idx, (m_name, v_ca, v_cbs) in enumerate(rows_data):
            line = f"{m_name:<16} {v_ca:>10} {v_cbs:>11}"
            self.screen.blit(
                self.font_mono_table.render(line, True, TEXT_PRIMARY),
                (px + 12, 464 + idx * 20),
            )

        # Legend & Interactive Help Card (compact 2-column layout so it fits all screens)
        card_leg = pygame.Rect(px, 618, pw, self.WINDOW_H - 618 - 12)
        pygame.draw.rect(self.screen, BG_CARD, card_leg, border_radius=8)
        pygame.draw.rect(self.screen, BORDER_CARD, card_leg, 1, border_radius=8)
        self.screen.blit(
            self.font_sub.render("Légende & Interaction", True, TEXT_PRIMARY),
            (px + 12, 625),
        )
        legend_pairs = [
            ("• Ai : agent | Gi : cible", "• Glisser Ai/Gi : déplacer"),
            ("• Clic droit Gi : cible", "• Clic vide : mur +/-"),
            ("• Clic ligne : focaliser", "• Molette/Barre : défiler"),
        ]
        for idx, (col1, col2) in enumerate(legend_pairs):
            y_pos = 648 + idx * 19
            if y_pos + 14 < card_leg.bottom:
                self.screen.blit(
                    self.font_small.render(col1, True, TEXT_MUTED), (px + 12, y_pos)
                )
                self.screen.blit(
                    self.font_small.render(col2, True, TEXT_MUTED),
                    (px + pw // 2 + 4, y_pos),
                )

    def _draw_conflict_sidebar(self) -> None:
        """Render the dedicated full-height scrollable right sidebar (CBS CT or Coop. A* Reservations)."""
        sx = self.sidebar_x
        pygame.draw.rect(
            self.screen,
            BG_SIDEBAR,
            pygame.Rect(sx, 0, self.SIDEBAR_W, self.WINDOW_H),
        )
        pygame.draw.line(self.screen, BORDER_CARD, (sx, 0), (sx, self.WINDOW_H), 2)

        px = sx + 14
        is_ca_view = self.view_mode == self.MODE_CA and self.conflict_tab != self.TAB_NAIVE
        title_str = "Journal Coop. A*" if is_ca_view else "Explorateur CBS"
        sub_str = (
            "Cliquer ▶ pour déplier les décisions par t"
            if is_ca_view
            else "Cliquer ▶ pour déplier  |  [G] Graphe CT"
        )
        hdr = self.font_title.render(title_str, True, TEXT_PRIMARY)
        self.screen.blit(hdr, (px, 18))
        sub = self.font_small.render(sub_str, True, TEXT_MUTED)
        self.screen.blit(sub, (px, 45))

        list_box, up_btn, down_btn, track_rect = self._conflict_list_geometry()
        pygame.draw.rect(self.screen, BG_CARD, list_box, border_radius=8)
        pygame.draw.rect(self.screen, BORDER_CARD, list_box, 1, border_radius=8)

        entries = self._sidebar_entries()
        total = len(entries)

        # Clamp scroll in case list shrunk
        self.conflict_scroll_px = max(0.0, min(self._max_scroll_px(), self.conflict_scroll_px))

        # Clip drawing strictly inside the list box (excluding scrollbar strip)
        content_clip = pygame.Rect(
            list_box.x + 2, list_box.y + 2, list_box.w - 22, list_box.h - 4
        )
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(content_clip)

        if total == 0:
            if is_ca_view:
                empty_msg = "Échec de Cooperative A* (aucune réservation)."
            elif self.conflict_tab == self.TAB_NAIVE:
                empty_msg = "Aucun conflit détecté sur cette carte."
            else:
                empty_msg = "Aucun branchement CBS nécessaire (0 conflit)."
            self.screen.blit(
                self.font_body.render(empty_msg, True, TEXT_MUTED),
                (list_box.x + 10, list_box.y + 14),
            )
        else:
            t_cur = int(round(self.sim_time))
            mouse_pos = pygame.mouse.get_pos()

            for idx, entry in enumerate(entries):
                ry = int(list_box.y + 4 + idx * self.ROW_H - self.conflict_scroll_px)
                if ry + self.ROW_H < list_box.y or ry > list_box.bottom:
                    continue

                vis_indent = min(entry.indent, 6)
                indent_px = vis_indent * 12
                row_rect = pygame.Rect(
                    list_box.x + 4 + indent_px,
                    ry,
                    list_box.w - 26 - indent_px,
                    self.ROW_H - 3,
                )
                is_selected = self.selected_conflict_idx == idx
                is_time_match = (
                    entry.jump_time is not None
                    and entry.jump_time == t_cur
                    and (
                        entry.indent > 0
                        or not (is_ca_view and self.conflict_tab == self.TAB_CBS)
                    )
                )
                is_hover = content_clip.collidepoint(mouse_pos) and row_rect.collidepoint(mouse_pos)

                # VS Code-style nested vertical tree guide lines
                if vis_indent > 0:
                    for lvl in range(vis_indent):
                        gx = list_box.x + 10 + lvl * 12
                        pygame.draw.line(
                            self.screen, BORDER_CARD, (gx, ry), (gx, ry + self.ROW_H), 1
                        )
                    last_gx = list_box.x + 10 + (vis_indent - 1) * 12
                    pygame.draw.line(
                        self.screen,
                        BORDER_CARD,
                        (last_gx, row_rect.centery),
                        (row_rect.x - 1, row_rect.centery),
                        1,
                    )

                if is_selected or is_hover:
                    pygame.draw.rect(self.screen, BG_ROW_ACTIVE, row_rect, border_radius=5)
                elif entry.indent > 0:
                    pygame.draw.rect(self.screen, BG_SIDEBAR, row_rect, border_radius=5)
                elif idx % 2 == 1:
                    pygame.draw.rect(self.screen, BG_ROW_ALT, row_rect, border_radius=5)

                if is_selected:
                    pygame.draw.rect(self.screen, ACCENT_CYAN, row_rect, 2, border_radius=5)
                elif is_time_match:
                    pygame.draw.rect(self.screen, ACCENT_AMBER, row_rect, 1, border_radius=5)

                pygame.draw.circle(
                    self.screen, entry.dot_color, (row_rect.x + 8, row_rect.y + 11), 3
                )
                l1 = self.font_mono_bold.render(entry.line1, True, TEXT_PRIMARY)
                l2 = self.font_mono.render(entry.line2, True, entry.line2_color)
                self.screen.blit(l1, (row_rect.x + 16, row_rect.y + 4))
                self.screen.blit(l2, (row_rect.x + 16, row_rect.y + 19))

        self.screen.set_clip(prev_clip)

        # Draw vertical scrollbar (up button, track, draggable thumb, down button)
        pygame.draw.rect(self.screen, SCROLL_TRACK, track_rect, border_radius=5)
        pygame.draw.rect(self.screen, BTN_IDLE, up_btn, border_radius=4)
        pygame.draw.rect(self.screen, BTN_IDLE, down_btn, border_radius=4)

        # Up / Down triangles
        ux, uy = up_btn.centerx, up_btn.centery
        pygame.draw.polygon(
            self.screen, TEXT_PRIMARY, [(ux, uy - 4), (ux - 4, uy + 3), (ux + 4, uy + 3)]
        )
        dx, dy = down_btn.centerx, down_btn.centery
        pygame.draw.polygon(
            self.screen, TEXT_PRIMARY, [(dx, dy + 4), (dx - 4, dy - 3), (dx + 4, dy - 3)]
        )

        thumb_rect = self._scrollbar_thumb_rect(track_rect)
        thumb_col = (
            SCROLL_THUMB_ACTIVE
            if (self.dragging_scrollbar or thumb_rect.collidepoint(pygame.mouse.get_pos()))
            else SCROLL_THUMB
        )
        pygame.draw.rect(self.screen, thumb_col, thumb_rect, border_radius=5)

        # Footer counter showing exact range & total
        unit = "entrée(s)" if is_ca_view else "élément(s)"
        if total == 0:
            foot_txt = f"Total : 0 {unit}"
        else:
            first_idx = min(total, int(self.conflict_scroll_px // self.ROW_H) + 1)
            vis_rows = max(1, list_box.h // self.ROW_H)
            last_idx = min(total, first_idx + vis_rows - 1)
            foot_txt = f"Affichage : #{first_idx} à #{last_idx} sur {total} {unit}"
        self.screen.blit(
            self.font_small.render(foot_txt, True, TEXT_MUTED),
            (px, self.WINDOW_H - 28),
        )

    def _draw_buttons(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        for btn in self.buttons:
            is_act = btn.active()
            is_hov = btn.rect.collidepoint(mouse_pos)
            fill = btn.accent if is_act else (BTN_HOVER if is_hov else BTN_IDLE)
            pygame.draw.rect(self.screen, fill, btn.rect, border_radius=6)
            pygame.draw.rect(
                self.screen,
                btn.accent if is_act else BORDER_CARD,
                btn.rect,
                1,
                border_radius=6,
            )
            lbl = self.font_small.render(btn.text(), True, TEXT_PRIMARY)
            self.screen.blit(
                lbl,
                (
                    btn.rect.centerx - lbl.get_width() // 2,
                    btn.rect.centery - lbl.get_height() // 2,
                ),
            )

    # ------------------------------------------------------------------
    # Event Loop & Screenshot Export
    # ------------------------------------------------------------------
    def save_screenshot(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.draw()
        pygame.display.flip()
        pygame.image.save(self.screen, path)

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif self.ct_graph.handle_event(event):
                    continue
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.dragging_scrollbar = False
                    if self.moving_target is not None:
                        drop_cell = self._pixel_to_cell(*event.pos)
                        if drop_cell is not None and drop_cell != self.moving_origin:
                            self._commit_move(drop_cell)
                elif event.type == pygame.MOUSEMOTION and self.dragging_scrollbar:
                    self._handle_scrollbar_drag(event.pos[1])
                elif event.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    list_box, _, _, _ = self._conflict_list_geometry()
                    if mx >= self.sidebar_x or list_box.collidepoint((mx, my)):
                        self._scroll_conflicts_by(-event.y * self.ROW_H * 2)
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    mx, my = event.pos
                    # Support legacy Linux mouse wheel buttons 4/5 as well
                    if event.button == 4 and mx >= self.sidebar_x:
                        self._scroll_conflicts_by(-self.ROW_H * 2)
                    elif event.button == 5 and mx >= self.sidebar_x:
                        self._scroll_conflicts_by(self.ROW_H * 2)
                    elif event.button == 3:
                        self._handle_grid_click(mx, my, button=3)
                    elif event.button == 1:
                        clicked_btn = False
                        for btn in self.buttons:
                            if btn.rect.collidepoint((mx, my)):
                                self.moving_target = None
                                self.moving_origin = None
                                btn.on_click()
                                clicked_btn = True
                                break
                        if not clicked_btn:
                            if not self._handle_sidebar_click(mx, my):
                                self._handle_grid_click(mx, my, button=1)
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.moving_target is not None:
                            self.moving_target = None
                            self.moving_origin = None
                        else:
                            running = False
                    elif event.key == pygame.K_SPACE:
                        self.toggle_play()
                    elif event.key == pygame.K_RIGHT:
                        self.step_by(1)
                    elif event.key == pygame.K_LEFT:
                        self.step_by(-1)
                    elif event.key == pygame.K_UP:
                        self._scroll_conflicts_by(-self.ROW_H)
                    elif event.key == pygame.K_DOWN:
                        self._scroll_conflicts_by(self.ROW_H)
                    elif event.key == pygame.K_PAGEUP:
                        self._scroll_conflicts_by(-self.ROW_H * 8)
                    elif event.key == pygame.K_PAGEDOWN:
                        self._scroll_conflicts_by(self.ROW_H * 8)
                    elif event.key == pygame.K_0:
                        self.reset_playback()
                    elif event.key == pygame.K_r:
                        self.load_random()
                    elif event.key == pygame.K_g:
                        self.ct_graph.toggle(
                            default_algo="ca" if self.view_mode == self.MODE_CA else "cbs"
                        )
                    elif event.key in (
                        pygame.K_1,
                        pygame.K_2,
                        pygame.K_3,
                        pygame.K_4,
                        pygame.K_5,
                    ):
                        idx = event.key - pygame.K_1
                        if idx < len(self.scenario_keys):
                            self.load_builtin(self.scenario_keys[idx])

            if self.playing:
                max_t = self._max_timestep()
                if max_t == 0:
                    self.playing = False
                else:
                    self.sim_time += dt * self.speed_steps_per_sec
                    if self.sim_time >= max_t:
                        self.sim_time = float(max_t)
                        self.playing = False

            self.draw()
            pygame.display.flip()

        pygame.quit()
