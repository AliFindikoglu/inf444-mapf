"""Visual Binary Constraint Tree (CT) Graph overlay for CBS in Pygame."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

import pygame

from src.space_time_astar import CTStepRecord, Constraint, SolverResult

BG_DIM = (8, 12, 20, 215)
MODAL_BG = (20, 26, 38)
MODAL_BORDER = (72, 90, 124)
CARD_BG = (30, 39, 56)

NODE_WIN_BG = (34, 48, 68)
NODE_WIN_BORDER = (245, 158, 11)   # Amber/Gold for winning spine
NODE_SOL_BG = (22, 62, 46)
NODE_SOL_BORDER = (34, 197, 94)    # Green for optimal solution
NODE_EXP_BG = (30, 42, 64)
NODE_EXP_BORDER = (59, 130, 246)   # Blue for expanded non-winning node
NODE_PRUNED_BG = (26, 31, 43)
NODE_PRUNED_BORDER = (90, 102, 126)  # Muted gray for unexpanded/pruned sibling

EDGE_WIN = (245, 158, 11)
EDGE_SOL = (34, 197, 94)
EDGE_NORMAL = (100, 118, 148)

TEXT_PRIMARY = (238, 242, 248)
TEXT_MUTED = (160, 174, 196)
ACCENT_CYAN = (6, 182, 212)
ACCENT_RED = (239, 68, 68)


def _short_constraint(c: Optional[Constraint]) -> str:
    if c is None:
        return "Racine"
    p1 = f"({c.pos1[0]},{c.pos1[1]})"
    if c.is_edge and c.pos2 is not None:
        p2 = f"({c.pos2[0]},{c.pos2[1]})"
        return f"Non A{c.agent}:{p1}->{p2}"
    return f"Non A{c.agent}@{p1} t{c.time}"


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


class CTGraphOverlay:
    """Modal overlay drawing either the full CBS CT tree (small) or winning spine + siblings (large)."""

    FULL_TREE_LIMIT = 23

    def __init__(self) -> None:
        self.visible: bool = False
        self.scroll_y: float = 0.0
        self.selected_node_id: Optional[int] = None
        self._node_rects: Dict[int, pygame.Rect] = {}
        self._close_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._canvas_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._max_scroll: float = 0.0

        font_candidates = ["DejaVu Sans", "Ubuntu", "Liberation Sans", "Arial"]
        self.font_title = pygame.font.SysFont(font_candidates, 19, bold=True)
        self.font_sub = pygame.font.SysFont(font_candidates, 13, bold=True)
        self.font_small = pygame.font.SysFont(font_candidates, 12)
        self.font_mono_xs = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 10
        )
        self.font_mono = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 11
        )
        self.font_mono_bold = pygame.font.SysFont(
            ["DejaVu Sans Mono", "Ubuntu Mono", "monospace"], 11, bold=True
        )

    def open(self) -> None:
        self.visible = True
        self.scroll_y = 0.0
        self.selected_node_id = 0

    def close(self) -> None:
        self.visible = False

    def toggle(self) -> None:
        if self.visible:
            self.close()
        else:
            self.open()

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Consume Pygame events when visible. Returns True if event was consumed."""
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_g):
                self.close()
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
            self._scroll(-event.y * 48)
            return True

        if event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos
            if event.button == 4:
                self._scroll(-48)
                return True
            if event.button == 5:
                self._scroll(48)
                return True
            if event.button == 1:
                if self._close_rect.collidepoint((mx, my)):
                    self.close()
                    return True
                for nid, rect in self._node_rects.items():
                    if rect.collidepoint((mx, my)):
                        self.selected_node_id = nid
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
        canvas: pygame.Rect,
    ) -> Tuple[Dict[int, Tuple[int, int]], int, int]:
        """Compute clean non-overlapping (x, y) centers for a full binary tree."""
        # Collect visible subset rooted at 0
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

        num_leaves = max(1, leaf_counter[0])
        max_depth = max(depths.values(), default=0)

        node_w = min(176, max(124, int((canvas.w - 40) / num_leaves) - 10))
        node_h = 56
        level_gap = 104

        usable_w = max(canvas.w - node_w - 40, 100)
        positions: Dict[int, Tuple[int, int]] = {}
        for nid, slot in order_x.items():
            if num_leaves == 1:
                cx = canvas.centerx
            else:
                cx = int(canvas.x + 20 + node_w / 2 + (slot / (num_leaves - 1)) * usable_w)
            cy = int(canvas.y + 48 + depths[nid] * level_gap - self.scroll_y)
            positions[nid] = (cx, cy)

        total_h = (max_depth + 1) * level_gap + 60
        self._max_scroll = float(max(0, total_h - canvas.h))
        return positions, node_w, node_h

    def _compute_spine_layout(
        self,
        cbs_result: SolverResult,
        canvas: pygame.Rect,
    ) -> Tuple[List[int], Dict[int, Tuple[int, int]], int, int]:
        """Compute a crisp vertical Winning Spine + Sibling layout for large CT trees."""
        nodes = cbs_result.ct_nodes_by_id
        children = cbs_result.ct_children
        spine = [rec.node_id for rec in cbs_result.branch_trace]
        spine_set = set(spine)

        # Fallback if CBS timed out (no winning branch): show top BFS levels (up to 15 nodes)
        if not spine:
            bfs_ids: List[int] = []
            queue = [0] if 0 in nodes else []
            while queue and len(bfs_ids) < 15:
                cur = queue.pop(0)
                bfs_ids.append(cur)
                for ch in children.get(cur, []):
                    if ch in nodes:
                        queue.append(ch)
            sub_nodes = {nid: nodes[nid] for nid in bfs_ids}
            pos_map, nw, nh = self._compute_full_tree_layout(sub_nodes, children, canvas)
            return bfs_ids, pos_map, nw, nh

        node_w = 240
        node_h = 58
        level_gap = 96

        left_x = canvas.centerx - 175
        right_x = canvas.centerx + 175
        positions: Dict[int, Tuple[int, int]] = {}
        shown_ids: List[int] = []

        for lvl, nid in enumerate(spine):
            cy = int(canvas.y + 48 + lvl * level_gap - self.scroll_y)
            if lvl == 0:
                positions[nid] = (canvas.centerx, cy)
                shown_ids.append(nid)
            else:
                parent_id = nodes[nid].parent_id
                sibs = children.get(parent_id, []) if parent_id is not None else []
                # Put winning child on the left if it was first child, else right
                win_is_left = (len(sibs) >= 1 and sibs[0] == nid)
                positions[nid] = (left_x if win_is_left else right_x, cy)
                shown_ids.append(nid)
                for s_id in sibs:
                    if s_id != nid and s_id in nodes and s_id not in spine_set:
                        positions[s_id] = (right_x if win_is_left else left_x, cy)
                        shown_ids.append(s_id)

        total_h = len(spine) * level_gap + 60
        self._max_scroll = float(max(0, total_h - canvas.h))
        return shown_ids, positions, node_w, node_h

    def draw(self, screen: pygame.Surface, cbs_result: Optional[SolverResult]) -> None:
        if not self.visible:
            return

        w, h = screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill(BG_DIM)
        screen.blit(dim, (0, 0))

        margin_x, margin_y = 56, 36
        modal = pygame.Rect(margin_x, margin_y, w - 2 * margin_x, h - 2 * margin_y)
        pygame.draw.rect(screen, MODAL_BG, modal, border_radius=12)
        pygame.draw.rect(screen, MODAL_BORDER, modal, 2, border_radius=12)

        # Header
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

        if not cbs_result or not cbs_result.ct_nodes_by_id:
            t_surf = self.font_title.render("Graphe de l'Arbre de Contraintes (CT) — CBS", True, TEXT_PRIMARY)
            screen.blit(t_surf, (modal.x + 20, modal.y + 16))
            msg = self.font_small.render("Aucune donnée d'arbre CBS disponible.", True, TEXT_MUTED)
            screen.blit(msg, (modal.x + 20, modal.y + 70))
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
            f"{mode_label}   |   Cliquez un nœud pour inspecter   |   Molette : défiler",
            True,
            TEXT_MUTED,
        )
        screen.blit(s_surf, (modal.x + 20, modal.y + 40))

        # Legend pills
        leg_y = modal.y + 62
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
            lx += ps.get_width() + 36

        # Canvas area
        canvas = pygame.Rect(modal.x + 16, modal.y + 88, modal.w - 32, modal.h - 166)
        self._canvas_rect = canvas
        pygame.draw.rect(screen, (15, 20, 30), canvas, border_radius=8)
        pygame.draw.rect(screen, (48, 60, 84), canvas, 1, border_radius=8)

        if is_full_mode:
            shown_ids = list(nodes.keys())
            positions, nw, nh = self._compute_full_tree_layout(nodes, children, canvas)
        else:
            shown_ids, positions, nw, nh = self._compute_spine_layout(cbs_result, canvas)

        self.scroll_y = max(0.0, min(self._max_scroll, self.scroll_y))
        # Recompute with clamped scroll if needed
        if is_full_mode:
            positions, nw, nh = self._compute_full_tree_layout(nodes, children, canvas)
        else:
            shown_ids, positions, nw, nh = self._compute_spine_layout(cbs_result, canvas)

        prev_clip = screen.get_clip()
        screen.set_clip(canvas.inflate(-4, -4))

        # 1. Draw parent -> child edges + constraint labels
        shown_set = set(shown_ids)
        for nid in shown_ids:
            if nid not in positions:
                continue
            rec = nodes[nid]
            pid = rec.parent_id
            if pid is None or pid not in positions or pid not in shown_set:
                continue
            px, py = positions[pid]
            cx, cy = positions[nid]
            start_pt = (px, py + nh // 2)
            end_pt = (cx, cy - nh // 2)

            if rec.is_solution:
                ecol, ew = EDGE_SOL, 3
            elif nid in win_ids and pid in win_ids:
                ecol, ew = EDGE_WIN, 3
            else:
                ecol, ew = EDGE_NORMAL, 2

            pygame.draw.line(screen, ecol, start_pt, end_pt, ew)

            # Edge constraint badge (stagger left/right siblings slightly to avoid overlap)
            c_lbl = _short_constraint(rec.added_constraint)
            is_left_child = cx < px
            frac = 0.40 if (is_full_mode and is_left_child) else (0.64 if is_full_mode else 0.50)
            mx = int(start_pt[0] + (end_pt[0] - start_pt[0]) * frac)
            my = int(start_pt[1] + (end_pt[1] - start_pt[1]) * frac)
            badge_font = self.font_mono if not is_full_mode else self.font_mono_xs
            badge_txt = badge_font.render(c_lbl, True, TEXT_PRIMARY if nid in win_ids else TEXT_MUTED)
            br = pygame.Rect(
                mx - badge_txt.get_width() // 2 - 3,
                my - badge_txt.get_height() // 2 - 2,
                badge_txt.get_width() + 6,
                badge_txt.get_height() + 4,
            )
            pygame.draw.rect(screen, MODAL_BG, br, border_radius=4)
            pygame.draw.rect(screen, ecol, br, 1, border_radius=4)
            screen.blit(badge_txt, (br.x + 3, br.y + 2))

        # 2. Draw node boxes
        self._node_rects.clear()
        for nid in shown_ids:
            if nid not in positions:
                continue
            rec = nodes[nid]
            cx, cy = positions[nid]
            rect = pygame.Rect(cx - nw // 2, cy - nh // 2, nw, nh)
            if rect.bottom < canvas.y or rect.top > canvas.bottom:
                continue
            self._node_rects[nid] = rect

            if rec.is_solution:
                bg, bd = NODE_SOL_BG, NODE_SOL_BORDER
            elif nid in win_ids:
                bg, bd = NODE_WIN_BG, NODE_WIN_BORDER
            elif rec.is_expanded:
                bg, bd = NODE_EXP_BG, NODE_EXP_BORDER
            else:
                bg, bd = NODE_PRUNED_BG, NODE_PRUNED_BORDER

            is_sel = self.selected_node_id == nid
            pygame.draw.rect(screen, bg, rect, border_radius=7)
            pygame.draw.rect(screen, ACCENT_CYAN if is_sel else bd, rect, 3 if is_sel else 2, border_radius=7)

            star = " ★" if (nid in win_ids and nid != 0) else ""
            top_txt = f"Racine N0 | {rec.soc}" if nid == 0 else f"N{nid} | Coût={rec.soc}{star}"
            bot_txt = _short_conflict(rec)
            # For collapsed siblings in spine mode, show subtree size badge
            if not is_full_mode and nid not in win_ids:
                desc = self._count_descendants(nid, children)
                if desc > 0:
                    bot_txt = f"({desc} sous-nœuds élagués)"

            t1 = self.font_mono_bold.render(top_txt, True, TEXT_PRIMARY)
            t2_col = NODE_SOL_BORDER if rec.is_solution else TEXT_MUTED
            t2 = self.font_mono.render(bot_txt, True, t2_col)
            screen.blit(t1, (rect.centerx - t1.get_width() // 2, rect.y + 9))
            screen.blit(t2, (rect.centerx - t2.get_width() // 2, rect.y + 31))

        screen.set_clip(prev_clip)

        # Bottom detail inspector strip for selected node
        foot = pygame.Rect(modal.x + 16, canvas.bottom + 10, modal.w - 32, 54)
        pygame.draw.rect(screen, CARD_BG, foot, border_radius=8)
        pygame.draw.rect(screen, MODAL_BORDER, foot, 1, border_radius=8)

        sel_rec = nodes.get(self.selected_node_id) if self.selected_node_id is not None else None
        if sel_rec is None:
            info1 = "Cliquez sur un nœud CT ci-dessus pour inspecter sa contrainte, son coût et son conflit."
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
