"""Visual Binary Constraint Tree (CT) & Per-Agent Space-Time Graph overlay for Pygame."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Set, Tuple, Union

import pygame

from src.grid import MAPFInstance, Position
from src.heuristics import compute_true_distance_table
from src.space_time_astar import AgentStepTrace, CTStepRecord, Constraint, SolverResult

BG_DIM = (8, 12, 20, 215)
MODAL_BG = (20, 26, 38)
MODAL_BORDER = (72, 90, 124)
CARD_BG = (30, 39, 56)

NODE_WIN_BG = (34, 48, 68)
NODE_WIN_BORDER = (245, 158, 11)     # Amber/Gold for winning spine
NODE_SOL_BG = (22, 62, 46)
NODE_SOL_BORDER = (34, 197, 94)      # Green for optimal solution / Goal
NODE_EXP_BG = (30, 42, 64)
NODE_EXP_BORDER = (59, 130, 246)     # Blue for expanded non-winning node / Step
NODE_PRUNED_BG = (26, 31, 43)
NODE_PRUNED_BORDER = (90, 102, 126)  # Muted gray for unexpanded/pruned sibling

NODE_START_BG = (20, 52, 66)
NODE_START_BORDER = (6, 182, 212)    # Cyan for Start
NODE_WAIT_BG = (62, 46, 22)
NODE_WAIT_BORDER = (245, 158, 11)    # Amber for WAIT
NODE_DETOUR_BG = (48, 30, 68)
NODE_DETOUR_BORDER = (168, 85, 247)  # Purple for DETOUR
NODE_YIELD_BG = (66, 32, 36)
NODE_YIELD_BORDER = (249, 115, 22)   # Coral/Orange for YIELD
NODE_BLOCK_BG = (58, 22, 28)
NODE_BLOCK_BORDER = (239, 68, 68)    # Red for CBS constraint / blocked cell

EDGE_WIN = (245, 158, 11)
EDGE_SOL = (34, 197, 94)
EDGE_NORMAL = (100, 118, 148)
EDGE_BLOCK = (239, 68, 68)

TEXT_PRIMARY = (238, 242, 248)
TEXT_MUTED = (160, 174, 196)
ACCENT_CYAN = (6, 182, 212)
ACCENT_RED = (239, 68, 68)
ACCENT_BLUE = (59, 130, 246)
TAB_IDLE = (34, 43, 60)
TAB_ACTIVE = (52, 72, 108)


def _short_constraint(c: Optional[Constraint]) -> str:
    if c is None:
        return "Racine"
    p1 = f"({c.pos1[0]},{c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]},{c.pos2[1]})"
        return f"Non A{c.agent}:{p1}->{p2}"
    return f"Non A{c.agent}@{p1} t{c.time}"


def _edge_badge_constraint(c: Optional[Constraint], compact: bool = False) -> str:
    if c is None:
        return "Racine"
    p1 = f"{c.pos1[0]},{c.pos1[1]}"
    if c.is_edge and c.pos2 is not None:
        p2 = f"{c.pos2[0]},{c.pos2[1]}"
        if compact:
            return f"✕ A{c.agent}:({p1})→({p2})"
        return f"✕ A{c.agent}:({p1})->({p2})"
    if compact:
        return f"✕ A{c.agent}@({p1}) t{c.time}"
    return f"✕ A{c.agent}@({p1}) t{c.time}"


def _constraint_sentence_fr(c: Optional[Constraint]) -> str:
    if c is None:
        return "Nœud racine : aucune contrainte imposée aux agents."
    p1 = f"({c.pos1[0]}, {c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]}, {c.pos2[1]})"
        return (
            f"L'agent A{c.agent} ne peut pas passer de la case {p1} "
            f"vers la case {p2} à l'instant t={c.time}."
        )
    return f"L'agent A{c.agent} ne peut pas se trouver sur la case {p1} à l'instant t={c.time}."


def _short_agent_constraint(c: Constraint) -> str:
    p1 = f"({c.pos1[0]},{c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]},{c.pos2[1]})"
        return f"Non {p1}->{p2}"
    return f"Non @{p1}"


def _short_conflict(rec: CTStepRecord) -> str:
    if rec.is_solution:
        return "★ OPTIMAL !"
    if not rec.is_expanded:
        return "(non développé)"
    if rec.conflict is None:
        return "0 conflit"
    c = rec.conflict
    if c.is_edge:
        return f"t={c.time} Arête A{c.agent1}<->A{c.agent2}"
    return f"t={c.time} A{c.agent1}&A{c.agent2}@({c.pos1[0]},{c.pos1[1]})"


def _move_arrow(prev: Position, curr: Position) -> str:
    dr = curr[0] - prev[0]
    dc = curr[1] - prev[1]
    if dr == 0 and dc == 0:
        return "WAIT"
    if dr == -1:
        return "↑"
    if dr == 1:
        return "↓"
    if dc == -1:
        return "←"
    if dc == 1:
        return "→"
    return "→"


class CTGraphOverlay:
    """Modal overlay drawing the CBS CT tree (zoomable up to 500 nodes) AND per-agent Space-Time graphs."""

    FULL_TREE_LIMIT = 500
    MIN_ZOOM = 0.20
    MAX_ZOOM = 2.50

    def __init__(self) -> None:
        self.visible: bool = False
        self.scroll_y: float = 0.0
        self.selected_node_id: Optional[int] = None
        self.selected_edge_id: Optional[int] = None

        # Active tab: "ct" for Arbre CT, or int agent_id for per-agent Space-Time graph
        self.active_tab: Union[str, int] = "ct"
        self.agent_algo: str = "cbs"  # "cbs" or "ca" when viewing an agent tab
        self.selected_step_t: Optional[int] = 0

        # Zoom & pan state for Arbre CT canvas
        self.zoom: float = 1.0
        self.pan_x: float = 0.0
        self.pan_y: float = 0.0
        self._ct_needs_autofit: bool = True
        self._last_ct_sig: Optional[Tuple[int, int]] = None
        self._dragging: bool = False
        self._drag_moved: bool = False
        self._drag_start: Tuple[int, int] = (0, 0)
        self._drag_last: Tuple[int, int] = (0, 0)

        self._node_rects: Dict[int, pygame.Rect] = {}
        self._edge_rects: Dict[int, pygame.Rect] = {}
        self._step_rects: Dict[int, pygame.Rect] = {}
        self._tab_rects: List[Tuple[Union[str, int], pygame.Rect]] = []
        self._algo_rects: Dict[str, pygame.Rect] = {}
        self._zoom_rects: Dict[str, pygame.Rect] = {}
        self._close_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._canvas_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._max_scroll: float = 0.0
        self._known_agent_ids: List[int] = []

        font_candidates = ["DejaVu Sans", "Ubuntu", "Liberation Sans", "Arial"]
        self.font_title = pygame.font.SysFont(font_candidates, 21, bold=True)
        self.font_sub = pygame.font.SysFont(font_candidates, 14, bold=True)
        self.font_small = pygame.font.SysFont(font_candidates, 13)
        self.font_mono_xs = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 11
        )
        self.font_mono = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 12
        )
        self.font_mono_bold = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 12, bold=True
        )

    def open(self, default_algo: str = "cbs") -> None:
        self.visible = True
        self.scroll_y = 0.0
        self.selected_node_id = 0
        self.selected_edge_id = None
        self.selected_step_t = 0
        self._ct_needs_autofit = True
        self._dragging = False
        if default_algo in ("cbs", "ca"):
            self.agent_algo = default_algo

    def close(self) -> None:
        self.visible = False
        self._dragging = False

    def toggle(self, default_algo: str = "cbs") -> None:
        if self.visible:
            self.close()
        else:
            self.open(default_algo=default_algo)

    def _switch_tab(self, tab: Union[str, int]) -> None:
        if tab != self.active_tab:
            self.active_tab = tab
            self.scroll_y = 0.0
            self._dragging = False
            if tab == "ct":
                self.selected_node_id = 0
                self._ct_needs_autofit = True
            else:
                self.selected_step_t = 0

    def _zoom_at(self, factor: float, anchor: Tuple[int, int]) -> None:
        old_z = self.zoom
        new_z = max(self.MIN_ZOOM, min(self.MAX_ZOOM, old_z * factor))
        if abs(new_z - old_z) < 1e-6:
            return
        ax, ay = anchor
        # Keep the world point under anchor fixed while zooming
        wx = (ax - self._canvas_rect.x - self.pan_x) / old_z
        wy = (ay - self._canvas_rect.y - self.pan_y) / old_z
        self.zoom = new_z
        self.pan_x = ax - self._canvas_rect.x - wx * new_z
        self.pan_y = ay - self._canvas_rect.y - wy * new_z

    def _cycle_tab(self, step: int) -> None:
        tabs: List[Union[str, int]] = ["ct"] + list(self._known_agent_ids)
        if not tabs:
            return
        try:
            idx = tabs.index(self.active_tab)
        except ValueError:
            idx = 0
        new_idx = (idx + step) % len(tabs)
        self._switch_tab(tabs[new_idx])

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Consume Pygame events when visible. Returns True if event was consumed."""
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_g):
                self.close()
                return True
            if event.key == pygame.K_LEFT:
                self._cycle_tab(-1)
                return True
            if event.key == pygame.K_RIGHT:
                self._cycle_tab(1)
                return True
            if self.active_tab == "ct":
                if event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    self._zoom_at(1.22, self._canvas_rect.center)
                    return True
                if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    self._zoom_at(1.0 / 1.22, self._canvas_rect.center)
                    return True
                if event.key == pygame.K_0:
                    self._ct_needs_autofit = True
                    return True
                if event.key == pygame.K_UP:
                    self.pan_y += 60
                    return True
                if event.key == pygame.K_DOWN:
                    self.pan_y -= 60
                    return True
                return True
            if event.key == pygame.K_UP:
                self._scroll(-50)
                return True
            if event.key == pygame.K_DOWN:
                self._scroll(50)
                return True
            if event.key == pygame.K_PAGEUP:
                self._scroll(-200)
                return True
            if event.key == pygame.K_PAGEDOWN:
                self._scroll(200)
                return True
            return True

        if event.type == pygame.MOUSEWHEEL:
            if self.active_tab == "ct":
                mx, my = pygame.mouse.get_pos()
                anchor = (mx, my) if self._canvas_rect.collidepoint((mx, my)) else self._canvas_rect.center
                self._zoom_at(1.16 if event.y > 0 else (1.0 / 1.16), anchor)
            else:
                self._scroll(-event.y * 48)
            return True

        if event.type == pygame.MOUSEMOTION:
            if self._dragging and self.active_tab == "ct":
                mx, my = event.pos
                dx = mx - self._drag_last[0]
                dy = my - self._drag_last[1]
                self.pan_x += dx
                self.pan_y += dy
                self._drag_last = (mx, my)
                if math.hypot(mx - self._drag_start[0], my - self._drag_start[1]) >= 6:
                    self._drag_moved = True
                return True
            return True

        if event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1 and self._dragging:
                mx, my = event.pos
                was_click = not self._drag_moved
                self._dragging = False
                if was_click and self.active_tab == "ct":
                    # Check edge constraint badges first so clicking an edge shows the French explanation
                    for nid, erect in self._edge_rects.items():
                        if erect.collidepoint((mx, my)):
                            self.selected_edge_id = nid
                            self.selected_node_id = nid
                            return True
                    for nid, rect in self._node_rects.items():
                        if rect.collidepoint((mx, my)):
                            self.selected_node_id = nid
                            self.selected_edge_id = None
                            return True
                return True
            return True

        if event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos
            if event.button == 4:
                if self.active_tab == "ct":
                    anchor = (mx, my) if self._canvas_rect.collidepoint((mx, my)) else self._canvas_rect.center
                    self._zoom_at(1.16, anchor)
                else:
                    self._scroll(-48)
                return True
            if event.button == 5:
                if self.active_tab == "ct":
                    anchor = (mx, my) if self._canvas_rect.collidepoint((mx, my)) else self._canvas_rect.center
                    self._zoom_at(1.0 / 1.16, anchor)
                else:
                    self._scroll(48)
                return True
            if event.button == 1:
                if self._close_rect.collidepoint((mx, my)):
                    self.close()
                    return True
                for tab_key, rect in self._tab_rects:
                    if rect.collidepoint((mx, my)):
                        self._switch_tab(tab_key)
                        return True
                for algo_key, rect in self._algo_rects.items():
                    if rect.collidepoint((mx, my)):
                        self.agent_algo = algo_key
                        self.scroll_y = 0.0
                        self.selected_step_t = 0
                        return True
                if self.active_tab == "ct":
                    for zkey, rect in self._zoom_rects.items():
                        if rect.collidepoint((mx, my)):
                            if zkey == "+":
                                self._zoom_at(1.25, self._canvas_rect.center)
                            elif zkey == "-":
                                self._zoom_at(1.0 / 1.25, self._canvas_rect.center)
                            elif zkey == "fit":
                                self._ct_needs_autofit = True
                            return True
                    if self._canvas_rect.collidepoint((mx, my)):
                        self._dragging = True
                        self._drag_moved = False
                        self._drag_start = (mx, my)
                        self._drag_last = (mx, my)
                        return True
                else:
                    for step_t, rect in self._step_rects.items():
                        if rect.collidepoint((mx, my)):
                            self.selected_step_t = step_t
                            return True
                return True

        return True

    def _scroll(self, delta: float) -> None:
        self.scroll_y = max(0.0, min(self._max_scroll, self.scroll_y + delta))

    def _count_descendants(self, nid: int, children: Dict[int, List[int]]) -> int:
        total = 0
        stack = list(children.get(nid, []))
        while stack:
            cur = stack.pop()
            total += 1
            stack.extend(children.get(cur, []))
        return total

    def _compute_full_tree_layout(
        self,
        nodes: Dict[int, CTStepRecord],
        children: Dict[int, List[int]],
    ) -> Tuple[Dict[int, Tuple[float, float]], int]:
        """Compute clean non-overlapping world-space (wx, wy) centers for a full circular binary tree."""
        depths: Dict[int, int] = {}
        order_x: Dict[int, float] = {}
        leaf_counter = [0]

        def dfs(nid: int, d: int) -> float:
            depths[nid] = d
            ch = [c for c in children.get(nid, []) if c in nodes]
            if not ch:
                x_slot = float(leaf_counter[0])
                leaf_counter[0] += 1
                order_x[nid] = x_slot
                return x_slot
            xs = [dfs(c, d + 1) for c in ch]
            mid = sum(xs) / len(xs)
            order_x[nid] = mid
            return mid

        if 0 in nodes:
            dfs(0, 0)

        base_radius = 23
        leaf_step = 86.0
        level_gap = 96.0

        positions: Dict[int, Tuple[float, float]] = {}
        for nid, slot in order_x.items():
            wx = slot * leaf_step
            wy = depths[nid] * level_gap
            positions[nid] = (wx, wy)

        return positions, base_radius

    def _compute_spine_layout(
        self,
        cbs_result: SolverResult,
    ) -> Tuple[List[int], Dict[int, Tuple[float, float]], int]:
        """Compute world-space circular Winning Spine + Sibling layout for huge CT trees (>500 nodes)."""
        nodes = cbs_result.ct_nodes_by_id
        children = cbs_result.ct_children
        spine = [rec.node_id for rec in cbs_result.branch_trace]
        spine_set = set(spine)

        if not spine:
            bfs_ids: List[int] = []
            queue = [0] if 0 in nodes else []
            while queue and len(bfs_ids) < 31:
                cur = queue.pop(0)
                bfs_ids.append(cur)
                for ch in children.get(cur, []):
                    if ch in nodes:
                        queue.append(ch)
            sub_nodes = {nid: nodes[nid] for nid in bfs_ids}
            pos_map, br = self._compute_full_tree_layout(sub_nodes, children)
            return bfs_ids, pos_map, br

        base_radius = 26
        level_gap = 98.0
        left_x = -170.0
        right_x = 170.0
        positions: Dict[int, Tuple[float, float]] = {}
        shown_ids: List[int] = []

        for lvl, nid in enumerate(spine):
            wy = lvl * level_gap
            if lvl == 0:
                positions[nid] = (0.0, wy)
                shown_ids.append(nid)
            else:
                parent_id = nodes[nid].parent_id
                sibs = children.get(parent_id, []) if parent_id is not None else []
                win_is_left = (len(sibs) >= 1 and sibs[0] == nid)
                positions[nid] = (left_x if win_is_left else right_x, wy)
                shown_ids.append(nid)
                for s_id in sibs:
                    if s_id != nid and s_id in nodes and s_id not in spine_set:
                        positions[s_id] = (right_x if win_is_left else left_x, wy)
                        shown_ids.append(s_id)

        return shown_ids, positions, base_radius

    def _autofit_ct(
        self,
        world_pos: Dict[int, Tuple[float, float]],
        base_r: int,
        canvas: pygame.Rect,
    ) -> None:
        if not world_pos:
            self.zoom = 1.0
            self.pan_x = canvas.w / 2.0
            self.pan_y = 40.0
            return
        xs = [p[0] for p in world_pos.values()]
        ys = [p[1] for p in world_pos.values()]
        min_x, max_x = min(xs) - base_r - 28, max(xs) + base_r + 28
        min_y, max_y = min(ys) - base_r - 18, max(ys) + base_r + 26
        world_w = max(1.0, max_x - min_x)
        world_h = max(1.0, max_y - min_y)

        zx = (canvas.w - 32) / world_w
        zy = (canvas.h - 24) / world_h
        self.zoom = max(self.MIN_ZOOM, min(1.05, min(zx, zy)))
        cx_w = (min_x + max_x) / 2.0
        cy_w = (min_y + max_y) / 2.0
        self.pan_x = canvas.w / 2.0 - cx_w * self.zoom
        self.pan_y = canvas.h / 2.0 - cy_w * self.zoom

    def _draw_tab_bar(
        self,
        screen: pygame.Surface,
        modal: pygame.Rect,
        instance: Optional[MAPFInstance],
    ) -> int:
        """Draw the top tab bar (Arbre CT + A0, A1, ...) and optional CBS/Coop. A* toggle."""
        self._tab_rects.clear()
        self._algo_rects.clear()

        tab_y = modal.y + 52
        tab_h = 26
        tx = modal.x + 20

        # 1. Arbre CT tab
        ct_lbl = self.font_sub.render("Arbre CT", True, TEXT_PRIMARY)
        ct_w = ct_lbl.get_width() + 24
        ct_rect = pygame.Rect(tx, tab_y, ct_w, tab_h)
        is_ct = self.active_tab == "ct"
        pygame.draw.rect(screen, TAB_ACTIVE if is_ct else TAB_IDLE, ct_rect, border_radius=6)
        pygame.draw.rect(
            screen,
            NODE_WIN_BORDER if is_ct else MODAL_BORDER,
            ct_rect,
            2 if is_ct else 1,
            border_radius=6,
        )
        screen.blit(
            ct_lbl,
            (ct_rect.centerx - ct_lbl.get_width() // 2, ct_rect.centery - ct_lbl.get_height() // 2),
        )
        self._tab_rects.append(("ct", ct_rect))
        tx += ct_w + 8

        # 2. Per-agent tabs (A0, A1, ...)
        self._known_agent_ids = []
        if instance is not None:
            max_tx = modal.right - 220
            for ag in instance.agents:
                self._known_agent_ids.append(ag.id)
                lbl = self.font_mono_bold.render(f"A{ag.id}", True, TEXT_PRIMARY)
                aw = lbl.get_width() + 26
                if tx + aw > max_tx:
                    break
                arect = pygame.Rect(tx, tab_y, aw, tab_h)
                is_sel = self.active_tab == ag.id
                pygame.draw.rect(screen, TAB_ACTIVE if is_sel else TAB_IDLE, arect, border_radius=6)
                pygame.draw.rect(
                    screen,
                    ag.color if is_sel else MODAL_BORDER,
                    arect,
                    2 if is_sel else 1,
                    border_radius=6,
                )
                pygame.draw.circle(screen, ag.color, (arect.x + 10, arect.centery), 4)
                screen.blit(lbl, (arect.x + 18, arect.centery - lbl.get_height() // 2))
                self._tab_rects.append((ag.id, arect))
                tx += aw + 6

        # If active tab refers to an agent that no longer exists, reset to "ct"
        if isinstance(self.active_tab, int) and self.active_tab not in self._known_agent_ids:
            self.active_tab = "ct"

        # 3. Right-side CBS / Coop. A* toggle (shown on agent tabs)
        if isinstance(self.active_tab, int):
            rx = modal.right - 18
            for key, label, col in [
                ("ca", "Coop. A*", NODE_WIN_BORDER),
                ("cbs", "CBS (Opt.)", NODE_SOL_BORDER),
            ]:
                surf = self.font_small.render(label, True, TEXT_PRIMARY)
                bw = surf.get_width() + 18
                rx -= bw
                brect = pygame.Rect(rx, tab_y, bw, tab_h)
                is_active = self.agent_algo == key
                pygame.draw.rect(screen, TAB_ACTIVE if is_active else TAB_IDLE, brect, border_radius=6)
                pygame.draw.rect(
                    screen,
                    col if is_active else MODAL_BORDER,
                    brect,
                    2 if is_active else 1,
                    border_radius=6,
                )
                screen.blit(
                    surf,
                    (brect.centerx - surf.get_width() // 2, brect.centery - surf.get_height() // 2),
                )
                self._algo_rects[key] = brect
                rx -= 6

        return tab_y + tab_h + 10

    def draw(
        self,
        screen: pygame.Surface,
        cbs_result: Optional[SolverResult],
        ca_result: Optional[SolverResult] = None,
        instance: Optional[MAPFInstance] = None,
        view_mode: str = "cbs",
    ) -> None:
        if not self.visible:
            return

        w, h = screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill(BG_DIM)
        screen.blit(dim, (0, 0))

        margin_x, margin_y = 28, 20
        modal = pygame.Rect(margin_x, margin_y, w - 2 * margin_x, h - 2 * margin_y)
        pygame.draw.rect(screen, MODAL_BG, modal, border_radius=12)
        pygame.draw.rect(screen, MODAL_BORDER, modal, 2, border_radius=12)

        # Close button
        self._close_rect = pygame.Rect(modal.right - 114, modal.y + 14, 98, 28)
        pygame.draw.rect(screen, (60, 40, 48), self._close_rect, border_radius=6)
        pygame.draw.rect(screen, ACCENT_RED, self._close_rect, 1, border_radius=6)
        cl_lbl = self.font_sub.render("Fermer [G]", True, TEXT_PRIMARY)
        screen.blit(
            cl_lbl,
            (
                self._close_rect.centerx - cl_lbl.get_width() // 2,
                self._close_rect.centery - cl_lbl.get_height() // 2,
            ),
        )

        # Draw tab bar (Arbre CT + A0, A1, ...)
        content_top = self._draw_tab_bar(screen, modal, instance)

        if self.active_tab == "ct":
            self._draw_ct_tree(screen, modal, content_top, cbs_result)
        else:
            self._draw_agent_graph(
                screen,
                modal,
                content_top,
                self.active_tab,
                cbs_result,
                ca_result,
                instance,
            )

    def _draw_ct_tree(
        self,
        screen: pygame.Surface,
        modal: pygame.Rect,
        content_top: int,
        cbs_result: Optional[SolverResult],
    ) -> None:
        if not cbs_result or not cbs_result.ct_nodes_by_id:
            t_surf = self.font_title.render("Graphe de l'Arbre de Contraintes (CT) — CBS", True, TEXT_PRIMARY)
            screen.blit(t_surf, (modal.x + 20, modal.y + 16))
            msg = self.font_small.render("Aucune donnée d'arbre CBS disponible.", True, TEXT_MUTED)
            screen.blit(msg, (modal.x + 20, content_top + 16))
            return

        nodes = cbs_result.ct_nodes_by_id
        children = cbs_result.ct_children
        win_ids: Set[int] = {rec.node_id for rec in cbs_result.branch_trace}
        is_full_mode = len(nodes) <= self.FULL_TREE_LIMIT

        mode_label = (
            f"Arbre binaire complet ({len(nodes)} générés, {cbs_result.high_level_expanded} explorés)"
            if is_full_mode
            else (
                f"Branche gagnante + frères ({len(win_ids)} nœuds sur "
                f"{cbs_result.high_level_expanded} explorés / {len(nodes)} générés)"
            )
        )
        t_surf = self.font_title.render("Graphe Visuel de l'Arbre de Contraintes (CT)", True, TEXT_PRIMARY)
        screen.blit(t_surf, (modal.x + 20, modal.y + 14))

        s_surf = self.font_small.render(
            f"{mode_label}   |   Molette / [+/-] : zoom   |   Glisser : déplacer   |   [0] Ajuster",
            True,
            TEXT_MUTED,
        )
        screen.blit(s_surf, (modal.x + 20, content_top))

        # Canvas area (compute first so autofit updates self.zoom before drawing zoom% badge)
        leg_y = content_top + 20
        canvas_y = leg_y + 24
        canvas = pygame.Rect(modal.x + 16, canvas_y, modal.w - 32, modal.bottom - canvas_y - 74)
        self._canvas_rect = canvas

        if is_full_mode:
            shown_ids = list(nodes.keys())
            world_pos, base_r = self._compute_full_tree_layout(nodes, children)
        else:
            shown_ids, world_pos, base_r = self._compute_spine_layout(cbs_result)

        ct_sig = (len(nodes), cbs_result.high_level_expanded)
        if self._ct_needs_autofit or self._last_ct_sig != ct_sig:
            self._autofit_ct(world_pos, base_r, canvas)
            self._ct_needs_autofit = False
            self._last_ct_sig = ct_sig

        # Legend pills + right-side zoom buttons
        pills = [
            (NODE_SOL_BORDER, "Solution Optimale"),
            (NODE_WIN_BORDER, "Branche Gagnante"),
            (NODE_EXP_BORDER, "Branche Explorée"),
            (NODE_PRUNED_BORDER, "Non Développé / Frère"),
        ]
        lx = modal.x + 20
        for pcol, ptxt in pills:
            pygame.draw.rect(screen, pcol, pygame.Rect(lx, leg_y + 3, 12, 12), border_radius=3)
            ps = self.font_small.render(ptxt, True, TEXT_MUTED)
            screen.blit(ps, (lx + 18, leg_y))
            lx += ps.get_width() + 28

        # Zoom controls on right of legend row
        self._zoom_rects.clear()
        z_pct = f"{int(round(self.zoom * 100))}%"
        z_buttons = [
            ("fit", "Ajuster [0]", 76),
            ("+", "+", 24),
            ("pct", z_pct, 46),
            ("-", "-", 24),
        ]
        zx = modal.right - 16
        for zkey, zlbl, zw in z_buttons:
            zx -= zw
            zrect = pygame.Rect(zx, leg_y - 2, zw, 22)
            bg_z = CARD_BG if zkey == "pct" else TAB_IDLE
            pygame.draw.rect(screen, bg_z, zrect, border_radius=5)
            pygame.draw.rect(screen, MODAL_BORDER, zrect, 1, border_radius=5)
            zs = self.font_mono_xs.render(zlbl, True, TEXT_PRIMARY if zkey != "pct" else ACCENT_CYAN)
            screen.blit(zs, (zrect.centerx - zs.get_width() // 2, zrect.centery - zs.get_height() // 2))
            if zkey != "pct":
                self._zoom_rects[zkey] = zrect
            zx -= 5

        pygame.draw.rect(screen, (15, 20, 30), canvas, border_radius=8)
        pygame.draw.rect(screen, (48, 60, 84), canvas, 1, border_radius=8)

        # Transform world coordinates -> screen coordinates
        positions: Dict[int, Tuple[int, int]] = {}
        for nid, (wx, wy) in world_pos.items():
            sx = int(canvas.x + self.pan_x + wx * self.zoom)
            sy = int(canvas.y + self.pan_y + wy * self.zoom)
            positions[nid] = (sx, sy)

        radius = max(7, int(round(base_r * self.zoom)))

        prev_clip = screen.get_clip()
        screen.set_clip(canvas.inflate(-4, -4))

        # 1. Draw parent -> child directional arrows + constraint badges
        self._edge_rects.clear()
        shown_set = set(shown_ids)
        show_all_badges = self.zoom >= 0.52 or not is_full_mode
        for nid in shown_ids:
            if nid not in positions:
                continue
            rec = nodes[nid]
            pid = rec.parent_id
            if pid is None or pid not in positions or pid not in shown_set:
                continue
            px, py = positions[pid]
            cx, cy = positions[nid]
            # Cull off-screen edges
            if (
                max(px, cx) < canvas.x - 120
                or min(px, cx) > canvas.right + 120
                or max(py, cy) < canvas.y - 120
                or min(py, cy) > canvas.bottom + 120
            ):
                continue

            dx = cx - px
            dy = cy - py
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist

            start_pt = (int(px + ux * (radius + 1)), int(py + uy * (radius + 1)))
            end_pt = (int(cx - ux * (radius + 3)), int(cy - uy * (radius + 3)))

            if rec.is_solution:
                ecol, ew, dashed = EDGE_SOL, max(2, int(3 * self.zoom)), False
            elif nid in win_ids and pid in win_ids:
                ecol, ew, dashed = EDGE_WIN, max(2, int(3 * self.zoom)), False
            elif rec.is_expanded:
                ecol, ew, dashed = NODE_EXP_BORDER, max(1, int(2 * self.zoom)), False
            else:
                ecol, ew, dashed = NODE_PRUNED_BORDER, 1, True

            if dashed:
                self._draw_dashed_line(screen, ecol, start_pt, end_pt, dash_len=4, width=ew)
            else:
                pygame.draw.line(screen, ecol, start_pt, end_pt, ew)

            # Sharp arrowhead
            ang = math.atan2(uy, ux)
            head_len = max(5.0, min(9.0, 8.0 * self.zoom))
            a1 = (
                int(end_pt[0] - head_len * math.cos(ang - 0.45)),
                int(end_pt[1] - head_len * math.sin(ang - 0.45)),
            )
            a2 = (
                int(end_pt[0] - head_len * math.cos(ang + 0.45)),
                int(end_pt[1] - head_len * math.sin(ang + 0.45)),
            )
            pygame.draw.polygon(screen, ecol, [end_pt, a1, a2])

            # Edge constraint badge (LOD: always on winning branch when zoom>=0.38, all edges when zoom>=0.52)
            draw_badge = show_all_badges or (nid in win_ids and self.zoom >= 0.38)
            if draw_badge:
                c_lbl = _edge_badge_constraint(rec.added_constraint, compact=is_full_mode)
                is_left_child = cx < px
                narrow_pair = is_full_mode and abs(cx - px) < 75
                frac = (0.36 if is_left_child else 0.66) if is_full_mode else 0.50
                mx = int(start_pt[0] + (end_pt[0] - start_pt[0]) * frac)
                my = int(start_pt[1] + (end_pt[1] - start_pt[1]) * frac)
                if narrow_pair:
                    mx += -14 if is_left_child else 14
                badge_font = self.font_mono if not is_full_mode else self.font_mono_xs
                txt_col = TEXT_PRIMARY if (nid in win_ids or rec.is_expanded) else TEXT_MUTED
                badge_txt = badge_font.render(c_lbl, True, txt_col)
                br = pygame.Rect(
                    mx - badge_txt.get_width() // 2 - 4,
                    my - badge_txt.get_height() // 2 - 2,
                    badge_txt.get_width() + 8,
                    badge_txt.get_height() + 4,
                )
                is_edge_sel = self.selected_edge_id == nid
                pygame.draw.rect(screen, (28, 44, 68) if is_edge_sel else MODAL_BG, br, border_radius=4)
                pygame.draw.rect(
                    screen,
                    ACCENT_CYAN if is_edge_sel else ecol,
                    br,
                    2 if is_edge_sel else 1,
                    border_radius=4,
                )
                screen.blit(badge_txt, (br.x + 4, br.y + 2))
                if canvas.colliderect(br):
                    self._edge_rects[nid] = br.inflate(4, 4)

        # 2. Draw circular CT nodes
        self._node_rects.clear()
        for nid in shown_ids:
            if nid not in positions:
                continue
            rec = nodes[nid]
            cx, cy = positions[nid]
            rect = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
            if (
                rect.right < canvas.x - 10
                or rect.left > canvas.right + 10
                or rect.bottom + 20 < canvas.y
                or rect.top - 10 > canvas.bottom
            ):
                continue
            self._node_rects[nid] = rect

            if rec.is_solution:
                bg, bd, cost_col = NODE_SOL_BG, NODE_SOL_BORDER, NODE_SOL_BORDER
            elif nid in win_ids:
                bg, bd, cost_col = NODE_WIN_BG, NODE_WIN_BORDER, NODE_WIN_BORDER
            elif rec.is_expanded:
                bg, bd, cost_col = NODE_EXP_BG, NODE_EXP_BORDER, (96, 165, 250)
            else:
                bg, bd, cost_col = NODE_PRUNED_BG, NODE_PRUNED_BORDER, TEXT_MUTED

            is_sel = self.selected_node_id == nid
            pygame.draw.circle(screen, bg, (cx, cy), radius)
            if is_sel:
                pygame.draw.circle(screen, ACCENT_CYAN, (cx, cy), radius + 2, 3)
            elif not rec.is_expanded and not rec.is_solution:
                segs = 16
                for s in range(0, segs, 2):
                    a_s = (2 * math.pi * s) / segs
                    a_e = (2 * math.pi * (s + 1)) / segs
                    p_s = (int(cx + radius * math.cos(a_s)), int(cy + radius * math.sin(a_s)))
                    p_e = (int(cx + radius * math.cos(a_e)), int(cy + radius * math.sin(a_e)))
                    pygame.draw.line(screen, bd, p_s, p_e, max(1, int(2 * self.zoom)))
            else:
                pygame.draw.circle(screen, bd, (cx, cy), radius, max(1, int(2 * self.zoom)))

            if radius >= 14:
                top_txt = f"N{nid}"
                bot_txt = f"{rec.soc}"
                t1 = self.font_mono_bold.render(
                    top_txt, True, NODE_SOL_BORDER if rec.is_solution else TEXT_PRIMARY
                )
                t2 = self.font_mono.render(bot_txt, True, cost_col)
                screen.blit(t1, (cx - t1.get_width() // 2, cy - t1.get_height() + 1))
                screen.blit(t2, (cx - t2.get_width() // 2, cy + 2))
            elif radius >= 9:
                t1 = self.font_mono_xs.render(f"{nid}", True, TEXT_PRIMARY)
                screen.blit(t1, (cx - t1.get_width() // 2, cy - t1.get_height() // 2))

            if rec.is_solution and radius >= 12:
                opt_s = self.font_mono_xs.render("★ OPTIMAL", True, NODE_SOL_BORDER)
                screen.blit(opt_s, (cx - opt_s.get_width() // 2, cy + radius + 4))
            elif not is_full_mode and nid not in win_ids and radius >= 12:
                desc = self._count_descendants(nid, children)
                if desc > 0:
                    prn_s = self.font_mono_xs.render(f"({desc} élagués)", True, TEXT_MUTED)
                    screen.blit(prn_s, (cx - prn_s.get_width() // 2, cy + radius + 4))

        screen.set_clip(prev_clip)

        # Bottom detail inspector strip
        foot = pygame.Rect(modal.x + 16, canvas.bottom + 10, modal.w - 32, 54)
        pygame.draw.rect(screen, CARD_BG, foot, border_radius=8)
        pygame.draw.rect(screen, MODAL_BORDER, foot, 1, border_radius=8)

        sel_edge_rec = nodes.get(self.selected_edge_id) if self.selected_edge_id is not None else None
        sel_rec = nodes.get(self.selected_node_id) if self.selected_node_id is not None else None
        if sel_edge_rec is not None and sel_edge_rec.added_constraint is not None:
            c = sel_edge_rec.added_constraint
            p_str = f"N{sel_edge_rec.parent_id}" if sel_edge_rec.parent_id is not None else "Racine"
            ctype = "Contrainte d'arête (échange)" if c.is_edge else "Contrainte de sommet"
            info1 = (
                f"Branche {p_str} -> N{sel_edge_rec.node_id}  |  {ctype}  |  "
                f"Agent A{c.agent}  |  Instant t={c.time}  |  Nouveau SoC : {sel_edge_rec.soc}"
            )
            info2 = _constraint_sentence_fr(c)
        elif sel_rec is None:
            info1 = "Cliquez sur un nœud ou une étiquette d'arête (✕) pour lire sa contrainte en français."
            info2 = ""
        else:
            p_str = "Aucun (Racine)" if sel_rec.parent_id is None else f"N{sel_rec.parent_id}"
            c_str = _short_constraint(sel_rec.added_constraint)
            state_str = (
                "SOLUTION OPTIMALE"
                if sel_rec.is_solution
                else ("Exploré" if sel_rec.is_expanded else "Généré (Non développé)")
            )
            info1 = (
                f"Nœud N{sel_rec.node_id}  |  Parent : {p_str}  |  Profondeur : {sel_rec.depth}  |  "
                f"SoC : {sel_rec.soc}  |  Contrainte : {c_str}  |  Statut : {state_str}"
            )
            if sel_rec.is_solution:
                info2 = "Tous les agents disposent de trajectoires optimales sans aucune collision !"
            elif sel_rec.conflict is not None:
                cf = sel_rec.conflict
                if cf.is_edge:
                    info2 = f"Conflit détecté -> Arête A{cf.agent1}<->A{cf.agent2} sur {cf.pos1}<->{cf.pos2} à t={cf.time}"
                else:
                    info2 = f"Conflit détecté -> Sommet A{cf.agent1} & A{cf.agent2} en {cf.pos1} à t={cf.time}"
            else:
                info2 = "Coût supérieur ou égal à la solution optimale — branche élaguée sans exploration."

        screen.blit(self.font_sub.render(info1, True, TEXT_PRIMARY), (foot.x + 14, foot.y + 8))
        if info2:
            screen.blit(self.font_small.render(info2, True, ACCENT_CYAN), (foot.x + 14, foot.y + 31))

    # ------------------------------------------------------------------
    # Per-Agent Space-Time Trajectory & Constraints Graph
    # ------------------------------------------------------------------
    def _collect_agent_cbs_constraints(
        self, agent_id: int, cbs_result: Optional[SolverResult]
    ) -> Dict[int, List[Constraint]]:
        """Collect all CBS constraints applied to agent_id along the winning branch, grouped by timestep."""
        by_t: Dict[int, List[Constraint]] = {}
        if not cbs_result:
            return by_t
        for rec in cbs_result.branch_trace:
            c = rec.added_constraint
            if c is not None and c.agent == agent_id:
                by_t.setdefault(c.time, []).append(c)
        return by_t

    def _draw_dashed_line(
        self,
        screen: pygame.Surface,
        color: Tuple[int, int, int],
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        dash_len: int = 5,
        width: int = 2,
    ) -> None:
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
        steps = int(dist // (dash_len * 2)) + 1
        for i in range(steps):
            t0 = (i * 2 * dash_len) / dist
            t1 = min(1.0, ((i * 2 + 1) * dash_len) / dist)
            if t0 >= 1.0:
                break
            sx = int(p1[0] + dx * t0)
            sy = int(p1[1] + dy * t0)
            ex = int(p1[0] + dx * t1)
            ey = int(p1[1] + dy * t1)
            pygame.draw.line(screen, color, (sx, sy), (ex, ey), width)

    def _draw_arrow_head(
        self,
        screen: pygame.Surface,
        color: Tuple[int, int, int],
        tip: Tuple[int, int],
        direction: str = "right",
    ) -> None:
        x, y = tip
        if direction == "right":
            pts = [(x, y), (x - 7, y - 4), (x - 7, y + 4)]
        elif direction == "down":
            pts = [(x, y), (x - 4, y - 7), (x + 4, y - 7)]
        else:
            pts = [(x, y), (x + 7, y - 4), (x + 7, y + 4)]
        pygame.draw.polygon(screen, color, pts)

    def _draw_agent_graph(
        self,
        screen: pygame.Surface,
        modal: pygame.Rect,
        content_top: int,
        agent_id: int,
        cbs_result: Optional[SolverResult],
        ca_result: Optional[SolverResult],
        instance: Optional[MAPFInstance],
    ) -> None:
        algo_name = "CBS (Optimal)" if self.agent_algo == "cbs" else "Cooperative A*"
        t_surf = self.font_title.render(
            f"Graphe Spatio-Temporel — Agent A{agent_id} ({algo_name})",
            True,
            TEXT_PRIMARY,
        )
        screen.blit(t_surf, (modal.x + 20, modal.y + 14))

        res = cbs_result if self.agent_algo == "cbs" else ca_result
        agent_spec = None
        if instance is not None:
            for ag in instance.agents:
                if ag.id == agent_id:
                    agent_spec = ag
                    break

        if not res or not res.solved or agent_id not in res.paths or agent_spec is None or instance is None:
            msg = self.font_small.render(
                f"Aucune trajectoire résolue pour l'agent A{agent_id} en mode {algo_name}.",
                True,
                ACCENT_RED,
            )
            screen.blit(msg, (modal.x + 20, content_top + 20))
            return

        path = res.paths[agent_id]
        dist_tbl = compute_true_distance_table(instance.grid, agent_spec.goal)
        min_dist = dist_tbl.get(agent_spec.start, 0)
        total_steps = max(0, len(path) - 1)

        # Build step metadata list
        cbs_constraints = (
            self._collect_agent_cbs_constraints(agent_id, cbs_result)
            if self.agent_algo == "cbs"
            else {}
        )
        ca_trace_by_t: Dict[int, AgentStepTrace] = {}
        if self.agent_algo == "ca" and ca_result and agent_id in ca_result.agent_traces:
            for st in ca_result.agent_traces[agent_id]:
                ca_trace_by_t[st.time] = st

        steps_info: List[Dict[str, object]] = []
        for t, pos in enumerate(path):
            h_val = dist_tbl.get(pos, 0)
            block_labels: List[str] = []
            if self.agent_algo == "ca" and t in ca_trace_by_t:
                st = ca_trace_by_t[t]
                action = st.action
                reason = st.reason
                if action in ("ATTENTE", "DÉTOUR", "CÉDER"):
                    short_r = reason
                    if "passage prioritaire" in reason.lower():
                        short_r = "Passage prioritaire"
                    elif "cède sa cible à" in reason.lower():
                        short_r = reason.split("->")[0].strip()
                    if len(short_r) > 20:
                        short_r = short_r[:19] + "…"
                    block_labels.append(f"✗ {short_r}")
            else:
                if t == 0:
                    action = "DÉPART"
                    reason = f"Départ en {pos} (distance BFS minimale = {min_dist})."
                elif t == total_steps and pos == agent_spec.goal:
                    action = "CIBLE"
                    reason = f"Cible {pos} atteinte à t={t} (coût total = {total_steps})."
                elif pos == path[t - 1]:
                    action = "ATTENTE"
                    reason = f"Attente sur place en {pos} à t={t} pour éviter une collision."
                else:
                    prev_h = dist_tbl.get(path[t - 1], 0)
                    if path[t - 1] == agent_spec.goal:
                        action = "CÉDER"
                        reason = f"Quitte temporairement sa cible vers {pos} pour laisser passer."
                    elif h_val >= prev_h:
                        action = "DÉTOUR"
                        reason = f"Détour {path[t - 1]} -> {pos} (h_BFS: {prev_h} -> {h_val})."
                    else:
                        action = "PAS"
                        reason = f"Pas optimal {path[t - 1]} -> {pos} (h_BFS: {prev_h} -> {h_val})."

                for c in cbs_constraints.get(t, []):
                    block_labels.append(f"✗ {_short_agent_constraint(c)}")

            steps_info.append(
                {
                    "t": t,
                    "pos": pos,
                    "action": action,
                    "reason": reason,
                    "h": h_val,
                    "blocks": block_labels,
                    "cbs_constraints": cbs_constraints.get(t, []),
                }
            )

        total_constraints = sum(len(v) for v in cbs_constraints.values())
        sub_txt = (
            f"Départ {agent_spec.start} -> Cible {agent_spec.goal}   |   "
            f"Coût : {total_steps} pas (min BFS : {min_dist}, +{max(0, total_steps - min_dist)})   |   "
            + (
                f"Contraintes CBS sur A{agent_id} : {total_constraints}"
                if self.agent_algo == "cbs"
                else f"Priorité P{agent_id + 1} (Table de Réservation)"
            )
            + "   |   [←/→] Changer d'onglet"
        )
        screen.blit(self.font_small.render(sub_txt, True, TEXT_MUTED), (modal.x + 20, content_top))

        # Legend
        leg_y = content_top + 20
        pills = [
            (NODE_START_BORDER, "Départ"),
            (NODE_EXP_BORDER, "Pas optimal"),
            (NODE_WAIT_BORDER, "Attente"),
            (NODE_DETOUR_BORDER, "Détour"),
            (NODE_YIELD_BORDER, "Céder"),
            (NODE_SOL_BORDER, "Cible (★)"),
            (NODE_BLOCK_BORDER, "Contrainte / Bloqué"),
        ]
        lx = modal.x + 20
        for pcol, ptxt in pills:
            pygame.draw.rect(screen, pcol, pygame.Rect(lx, leg_y + 3, 12, 12), border_radius=3)
            ps = self.font_small.render(ptxt, True, TEXT_MUTED)
            screen.blit(ps, (lx + 16, leg_y))
            lx += ps.get_width() + 26

        # Canvas
        canvas_y = leg_y + 24
        canvas = pygame.Rect(modal.x + 16, canvas_y, modal.w - 32, modal.bottom - canvas_y - 74)
        self._canvas_rect = canvas
        pygame.draw.rect(screen, (15, 20, 30), canvas, border_radius=8)
        pygame.draw.rect(screen, (48, 60, 84), canvas, 1, border_radius=8)

        # Layout steps in wrapped rows
        node_w = 136
        node_h = 58
        gap_x = 46
        cols = max(1, (canvas.w - 40 + gap_x) // (node_w + gap_x))
        cols = min(cols, 6)

        num_rows = (len(steps_info) + cols - 1) // cols
        # Compute dynamic row height (taller if any node in the row has constraint boxes)
        row_heights: List[int] = []
        for r in range(num_rows):
            row_slice = steps_info[r * cols : (r + 1) * cols]
            max_blocks = max((len(s["blocks"]) for s in row_slice), default=0)
            extra = 34 * max_blocks + (18 if max_blocks > 0 else 0)
            row_heights.append(node_h + extra + 44)

        total_h = sum(row_heights) + 36
        self._max_scroll = float(max(0, total_h - canvas.h))
        self.scroll_y = max(0.0, min(self._max_scroll, self.scroll_y))

        row_y_starts: List[int] = []
        cur_y = canvas.y + 26 - int(self.scroll_y)
        for rh in row_heights:
            row_y_starts.append(cur_y)
            cur_y += rh

        # Center rows horizontally inside canvas
        actual_row_w = cols * node_w + (cols - 1) * gap_x
        start_x = canvas.x + max(24, (canvas.w - actual_row_w) // 2)

        positions: Dict[int, pygame.Rect] = {}
        for idx, info in enumerate(steps_info):
            r = idx // cols
            c = idx % cols
            nx = start_x + c * (node_w + gap_x)
            ny = row_y_starts[r]
            positions[idx] = pygame.Rect(nx, ny, node_w, node_h)

        prev_clip = screen.get_clip()
        screen.set_clip(canvas.inflate(-4, -4))

        # 1. Draw directed edges between t and t+1
        for idx in range(len(steps_info) - 1):
            r1 = positions[idx]
            r2 = positions[idx + 1]
            arrow_lbl = _move_arrow(path[idx], path[idx + 1])
            ecol = NODE_WAIT_BORDER if arrow_lbl == "WAIT" else agent_spec.color

            if idx // cols == (idx + 1) // cols:
                # Same row: straight horizontal arrow
                p_start = (r1.right, r1.centery)
                p_end = (r2.left - 2, r2.centery)
                pygame.draw.line(screen, ecol, p_start, p_end, 2)
                self._draw_arrow_head(screen, ecol, p_end, "right")
                al_surf = self.font_mono_xs.render(arrow_lbl, True, TEXT_MUTED)
                screen.blit(
                    al_surf,
                    ((p_start[0] + p_end[0]) // 2 - al_surf.get_width() // 2, p_start[1] - 16),
                )
            else:
                # Row wrap connector routed cleanly in the inter-row channel
                row_idx = idx // cols
                mid_y = row_y_starts[row_idx] + row_heights[row_idx] - 18
                p1 = (r1.right, r1.centery)
                p2 = (r1.right + 16, r1.centery)
                p3 = (r1.right + 16, mid_y)
                p4 = (r2.left - 18, mid_y)
                p5 = (r2.left - 18, r2.centery)
                p6 = (r2.left - 2, r2.centery)
                pygame.draw.lines(screen, EDGE_NORMAL, False, [p1, p2, p3, p4, p5, p6], 2)
                self._draw_arrow_head(screen, EDGE_NORMAL, p6, "right")

        # 2. Draw timestep nodes + red dashed constraint child boxes
        self._step_rects.clear()
        for idx, info in enumerate(steps_info):
            rect = positions[idx]
            t = int(info["t"])
            pos = info["pos"]
            action = str(info["action"])
            blocks: List[str] = list(info["blocks"])  # type: ignore[arg-type]

            if rect.bottom + len(blocks) * 40 >= canvas.y and rect.top <= canvas.bottom:
                self._step_rects[t] = rect

                if action == "DÉPART":
                    bg, bd = NODE_START_BG, NODE_START_BORDER
                elif action == "CIBLE":
                    bg, bd = NODE_SOL_BG, NODE_SOL_BORDER
                elif action == "ATTENTE":
                    bg, bd = NODE_WAIT_BG, NODE_WAIT_BORDER
                elif action == "DÉTOUR":
                    bg, bd = NODE_DETOUR_BG, NODE_DETOUR_BORDER
                elif action == "CÉDER":
                    bg, bd = NODE_YIELD_BG, NODE_YIELD_BORDER
                else:
                    bg, bd = NODE_EXP_BG, NODE_EXP_BORDER

                is_sel = self.selected_step_t == t
                pygame.draw.rect(screen, bg, rect, border_radius=7)
                pygame.draw.rect(
                    screen,
                    ACCENT_CYAN if is_sel else bd,
                    rect,
                    3 if is_sel else 2,
                    border_radius=7,
                )

                top_lbl = f"t={t} | {action}" + (" ★" if action == "CIBLE" else "")
                bot_lbl = f"({pos[0]}, {pos[1]})   h={info['h']}"
                t1 = self.font_mono_bold.render(top_lbl, True, TEXT_PRIMARY)
                t2 = self.font_mono.render(bot_lbl, True, TEXT_MUTED)
                screen.blit(t1, (rect.centerx - t1.get_width() // 2, rect.y + 10))
                screen.blit(t2, (rect.centerx - t2.get_width() // 2, rect.y + 32))

                # Red dashed constraint / blocked boxes underneath this timestep
                if blocks:
                    cur_by = rect.bottom + 14
                    self._draw_dashed_line(
                        screen,
                        EDGE_BLOCK,
                        (rect.centerx, rect.bottom),
                        (rect.centerx, cur_by),
                        dash_len=4,
                        width=2,
                    )
                    for b_idx, blbl in enumerate(blocks):
                        brect = pygame.Rect(rect.x - 4, cur_by, rect.w + 8, 26)
                        pygame.draw.rect(screen, NODE_BLOCK_BG, brect, border_radius=5)
                        pygame.draw.rect(screen, NODE_BLOCK_BORDER, brect, 1, border_radius=5)
                        bsurf = self.font_mono_xs.render(blbl, True, (252, 165, 165))
                        screen.blit(
                            bsurf,
                            (brect.centerx - bsurf.get_width() // 2, brect.centery - bsurf.get_height() // 2),
                        )
                        cur_by += 32

        screen.set_clip(prev_clip)

        # Bottom detail inspector strip
        foot = pygame.Rect(modal.x + 16, canvas.bottom + 10, modal.w - 32, 54)
        pygame.draw.rect(screen, CARD_BG, foot, border_radius=8)
        pygame.draw.rect(screen, MODAL_BORDER, foot, 1, border_radius=8)

        sel_idx = (
            self.selected_step_t
            if self.selected_step_t is not None and 0 <= self.selected_step_t < len(steps_info)
            else 0
        )
        sinfo = steps_info[sel_idx]
        c_list: List[Constraint] = list(sinfo["cbs_constraints"])  # type: ignore[arg-type]
        info1 = (
            f"Agent A{agent_id}  |  Instant t={sinfo['t']}/{total_steps}  |  "
            f"Position : {sinfo['pos']}  |  Action : {sinfo['action']}  |  Distance h_BFS : {sinfo['h']}"
        )
        if c_list:
            c_txt = ", ".join(_short_constraint(c) for c in c_list)
            info2 = f"{sinfo['reason']}   |   Contrainte CBS active : {c_txt}"
        else:
            info2 = str(sinfo["reason"])

        screen.blit(self.font_sub.render(info1, True, TEXT_PRIMARY), (foot.x + 14, foot.y + 8))
        screen.blit(self.font_small.render(info2, True, ACCENT_CYAN), (foot.x + 14, foot.y + 31))
