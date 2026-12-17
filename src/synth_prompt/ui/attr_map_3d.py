"""Viewport 3D Animado e Mapa Visual de Atributos Gamificado (calculado em Lua via attr_map_3d.lua) (v1.2.0)."""
from __future__ import annotations

import math
from typing import Any

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from synth_prompt.core.lua_bridge import LuaMotorBridge


class AttrMap3DWidget(QWidget):
    """Renderizador QPainter 3D alimentado 100% por geometria e métricas vindas de Lua."""

    nodeActivated = pyqtSignal(str, str)  # (kind, id)

    def __init__(self, lua_bridge: LuaMotorBridge, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lua = lua_bridge
        self._mode: str = "cristal"  # "cristal" | "torre" | "radar"
        self._yaw: float = 0.55
        self._pitch: float = 0.34
        self._zoom: float = 1.02
        self._t: float = 0.0
        self._auto_orbit: bool = True
        self._show_labels: bool = True
        self._show_ghost: bool = True
        self._show_particles: bool = True
        self._discreto: bool = False

        self._tokens: dict[str, Any] = {}
        self._knobs: dict[str, int] = {}
        self._baseline: dict[str, int] = {}
        self._epistemic: dict[str, int] = {}
        self._metrics: dict[str, Any] = {}
        self._last_nodes: list[dict[str, Any]] = []
        self._hover_id: str = ""
        self._hover_node: dict[str, Any] | None = None

        self._dragging = False
        self._last_pos = QPointF(0, 0)

        self.setMouseTracking(True)
        self.setMinimumSize(420, 420)

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def apply_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = tokens
        self.update()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        if mode == "radar":
            self._pitch = 0.90
            self._yaw = 0.0
        elif mode == "torre":
            self._pitch = 0.38
            self._yaw = 0.62
        else:
            self._pitch = 0.34
            self._yaw = 0.55
        self.update()

    def set_options(
        self,
        *,
        auto_orbit: bool | None = None,
        show_labels: bool | None = None,
        show_ghost: bool | None = None,
        show_particles: bool | None = None,
        discreto: bool | None = None,
    ) -> None:
        if auto_orbit is not None:
            self._auto_orbit = bool(auto_orbit)
        if show_labels is not None:
            self._show_labels = bool(show_labels)
        if show_ghost is not None:
            self._show_ghost = bool(show_ghost)
        if show_particles is not None:
            self._show_particles = bool(show_particles)
        if discreto is not None:
            self._discreto = bool(discreto)
        should_run = (not self._discreto) and self._auto_orbit
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
        self.update()

    def set_state(
        self,
        *,
        knobs: dict[str, int],
        baseline: dict[str, int],
        epistemic: dict[str, int],
        metrics: dict[str, Any],
    ) -> None:
        self._knobs = dict(knobs)
        self._baseline = dict(baseline)
        self._epistemic = dict(epistemic)
        self._metrics = dict(metrics)
        self.update()

    def hideEvent(self, e) -> None:
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(e)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if (not self._discreto) and self._auto_orbit and not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        if not self.isVisible():
            self._timer.stop()
            return
        self._t += 0.033
        if self._auto_orbit and not self._dragging and self._mode != "radar":
            self._yaw += 0.009
        self.update()

    def _color(self, key: str, alpha: int = 255) -> QColor:
        c = QColor(str(self._tokens.get(key, "#38BDF8")))
        c.setAlpha(max(0, min(255, alpha)))
        return c

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            if self._hover_node:
                self.nodeActivated.emit(str(self._hover_node.get("kind", "")), str(self._hover_node.get("id", "")))
            self._dragging = True
            self._last_pos = e.position()

    def mouseMoveEvent(self, e) -> None:
        pos = e.position()
        if self._dragging:
            dx = pos.x() - self._last_pos.x()
            dy = pos.y() - self._last_pos.y()
            self._yaw += dx * 0.011
            self._pitch = max(-0.4, min(1.35, self._pitch + dy * 0.009))
            self._last_pos = pos
            self.update()
            return

        best_d = 24.0
        best_n = None
        for n in self._last_nodes:
            d = math.hypot(pos.x() - float(n["x"]), pos.y() - float(n["y"]))
            if d < best_d:
                best_d = d
                best_n = n
        new_id = str(best_n["id"]) if best_n else ""
        if new_id != self._hover_id:
            self._hover_id = new_id
            self._hover_node = best_n
            self.setCursor(Qt.CursorShape.PointingHandCursor if best_n else Qt.CursorShape.OpenHandCursor)
            self.update()

    def mouseReleaseEvent(self, _e) -> None:
        self._dragging = False

    def mouseDoubleClickEvent(self, _e) -> None:
        self._zoom = 1.02
        self.set_mode(self._mode)

    def wheelEvent(self, e) -> None:
        factor = 1.08 if e.angleDelta().y() > 0 else 0.92
        self._zoom = max(0.65, min(1.65, self._zoom * factor))
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        p.fillRect(self.rect(), self._color("bg_deep"))

        # Moldura sutil do visor
        p.setPen(QPen(self._color("border", 160), 1.4))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)

        if not self.lua.available:
            f = QFont("DejaVu Sans", 11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(self._color("warn"))
            p.drawText(
                QRectF(24, 24, w - 48, h - 48),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "🌙 Runtime Lua ('lupa') não encontrado na .venv.\n\n"
                "Execute:\n.venv/bin/pip install lupa\n\n"
                f"Detalhe: {self.lua.error_msg}",
            )
            p.end()
            return

        scene = self.lua.call("attr_map_3d", "build_scene", {
            "mode": self._mode,
            "yaw": self._yaw,
            "pitch": self._pitch,
            "zoom": self._zoom,
            "t": self._t,
            "width": w,
            "height": h,
            "show_ghost": self._show_ghost,
            "show_particles": self._show_particles and not self._discreto,
            "knobs": self._knobs,
            "baseline": self._baseline,
            "epistemic": self._epistemic,
            "metrics": self._metrics,
        })
        if not scene:
            p.end()
            return

        # Grade de fundo discreta
        p.setPen(QPen(self._color("border", 28), 1.0))
        step = 36
        for gx in range(step, int(w), step):
            p.drawLine(gx, 0, gx, int(h))
        for gy in range(step, int(h), step):
            p.drawLine(0, gy, int(w), gy)

        # Anéis concêntricos (modo Radar)
        for ring in scene.get("rings") or []:
            poly = QPolygonF([QPointF(float(pt[0]), float(pt[1])) for pt in ring])
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(self._color("border", 90), 1.0, Qt.PenStyle.DashLine))
            p.drawPolyline(poly)

        # Faces 3D ordenadas back-to-front
        for face in scene.get("faces") or []:
            pts = face.get("pts") or []
            if len(pts) < 3:
                continue
            poly = QPolygonF([QPointF(float(pt[0]), float(pt[1])) for pt in pts])
            ck = str(face.get("color_key", "accent"))
            al = int(face.get("alpha", 60))
            p.setBrush(self._color(ck, al))
            p.setPen(QPen(self._color(ck, min(255, al + 110)), 1.2))
            p.drawPolygon(poly)

        # Arestas (ghost, orbit, spine, resonance, branch)
        for edge in scene.get("edges") or []:
            kind = str(edge.get("kind", "orbit"))
            if kind == "ghost":
                p.setPen(QPen(self._color("warn", 140), 1.3, Qt.PenStyle.DashLine))
            elif kind == "spine":
                p.setPen(QPen(self._color("good", 190), 2.0))
            elif kind == "resonance":
                p.setPen(QPen(self._color("accent2", 185), 1.8))
            elif kind == "branch":
                p.setPen(QPen(self._color("muted", 160), 1.2))
            else:
                p.setPen(QPen(self._color("border", 95), 1.1))
            p.drawLine(QPointF(float(edge["x1"]), float(edge["y1"])), QPointF(float(edge["x2"]), float(edge["y2"])))

        # Pulsos de telemetria
        for pls in scene.get("pulses") or []:
            ck = str(pls.get("color_key", "good"))
            pt = QPointF(float(pls["x"]), float(pls["y"]))
            p.setBrush(self._color(ck, 90))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(pt, 7.5, 7.5)
            p.setBrush(self._color("text", 240))
            p.drawEllipse(pt, 2.7, 2.7)

        # Nós & marcadores com rótulos radiais
        cx, cy = w * 0.5, h * 0.5
        nodes = scene.get("nodes") or []
        self._last_nodes = nodes
        f_lbl = QFont("DejaVu Sans", 8)
        f_lbl.setBold(True)
        p.setFont(f_lbl)

        for n in nodes:
            nx, ny = float(n["x"]), float(n["y"])
            rad = float(n.get("radius", 5.0))
            ck = str(n.get("color_key", "accent"))
            active = bool(n.get("active", True))
            hovered = (str(n.get("id", "")) == self._hover_id)

            if active:
                p.setBrush(self._color(ck, 110 if hovered else 65))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(nx, ny), rad + (7.5 if hovered else 3.5), rad + (7.5 if hovered else 3.5))

            p.setBrush(self._color(ck, 255 if active else 120))
            p.setPen(QPen(self._color("text"), 1.6 if hovered else 1.0))
            p.drawEllipse(QPointF(nx, ny), rad, rad)

            if self._show_labels and (active or hovered):
                dx, dy = nx - cx, ny - cy
                ln = max(1.0, math.hypot(dx, dy))
                lx = max(56.0, min(w - 56.0, nx + (dx / ln) * 26.0))
                ly = max(24.0, min(h - 24.0, ny + (dy / ln) * 20.0))
                delta = int(n.get("delta", 0))
                d_txt = f" ({delta:+d})" if delta != 0 else ""
                tag = f"{n['label']} {n['value']}{d_txt}"
                tw = max(64.0, len(tag) * 6.4 + 10.0)
                rect = QRectF(lx - tw * 0.5, ly - 10.0, tw, 19.0)
                p.setBrush(self._color("surface", 220))
                p.setPen(QPen(self._color(ck, 210 if hovered else 140), 1.0))
                p.drawRoundedRect(rect, 4, 4)
                p.setPen(self._color("text"))
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, tag)

        # HUD funcional sobreposto (Rank, KPIs, Riscos, Combos, Alertas)
        self._draw_hud(p, w, h)
        p.end()

    def _draw_hud(self, p: QPainter, w: float, h: float) -> None:
        m = self._metrics or {}
        kpis = m.get("metrics") or {}
        rank = str(m.get("rank", "—"))
        score = int(m.get("power_score", 0))
        bclass = str(m.get("build_class", "CALIBRANDO"))
        mut = int(m.get("mutation_pct", 0))

        # Bloco topo-esquerdo: Rank & Power Score
        box = QRectF(12, 12, 232, 68)
        p.setBrush(self._color("surface", 210))
        p.setPen(QPen(self._color("accent", 200), 1.4))
        p.drawRoundedRect(box, 8, 8)

        f_rank = QFont("DejaVu Sans", 22)
        f_rank.setBold(True)
        p.setFont(f_rank)
        p.setPen(self._color("accent"))
        p.drawText(QRectF(20, 18, 56, 52), Qt.AlignmentFlag.AlignCenter, rank)

        f_sm = QFont("DejaVu Sans", 9)
        f_sm.setBold(True)
        p.setFont(f_sm)
        p.setPen(self._color("text"))
        p.drawText(QRectF(80, 20, 158, 18), Qt.AlignmentFlag.AlignLeft, f"POWER {score}/1000")
        f_xs = QFont("DejaVu Sans", 8)
        p.setFont(f_xs)
        p.setPen(self._color("accent2"))
        p.drawText(QRectF(80, 38, 158, 16), Qt.AlignmentFlag.AlignLeft, bclass)
        p.setPen(self._color("muted"))
        p.drawText(QRectF(80, 54, 158, 16), Qt.AlignmentFlag.AlignLeft, f"Mutação vs táxon: {mut}%  |  ⋯ Base")

        # Bloco topo-direito: ocultado automaticamente em larguras < 540px para evitar sobreposição
        combos = m.get("combos") or []
        if w >= 540:
            rbox = QRectF(w - 246, 12, 234, 26 + min(3, len(combos)) * 16 + (0 if combos else 16))
            p.setBrush(self._color("surface", 205))
            p.setPen(QPen(self._color("border", 170), 1.1))
            p.drawRoundedRect(rbox, 8, 8)
            p.setFont(f_sm)
            p.setPen(self._color("good" if self.lua.available else "warn"))
            p.drawText(QRectF(rbox.x() + 10, rbox.y() + 5, rbox.width() - 20, 16), Qt.AlignmentFlag.AlignLeft, f"{self.lua.backend_label}  ·  {self._mode.upper()}")
            p.setFont(f_xs)
            if combos:
                p.setPen(self._color("accent2"))
                for idx, cb in enumerate(combos[:3]):
                    p.drawText(QRectF(rbox.x() + 10, rbox.y() + 23 + idx * 16, rbox.width() - 20, 15), Qt.AlignmentFlag.AlignLeft, f"✦ {cb}")
            else:
                p.setPen(self._color("muted"))
                p.drawText(QRectF(rbox.x() + 10, rbox.y() + 23, rbox.width() - 20, 15), Qt.AlignmentFlag.AlignLeft, "Ative 2+ lentes p/ combos")

        # Bloco baixo-esquerdo: 5 KPIs + 2 Riscos (rótulos íntegros, sem abreviação truncada)
        bars = (
            ("PRECISÃO", int(kpis.get("precisao", 0)), "accent"),
            ("COBERTURA", int(kpis.get("cobertura", 0)), "accent2"),
            ("CONCISÃO", int(kpis.get("concisao", 0)), "good"),
            ("RESILIÊNCIA", int(kpis.get("resiliencia", 0)), "good"),
            ("CRIATIVIDADE", int(kpis.get("criatividade", 0)), "accent2"),
            ("ALUCINAÇÃO", int(kpis.get("alucinacao", 0)), "danger"),
            ("DISPERSÃO", int(kpis.get("dispersao", 0)), "warn"),
        )
        bh = 16 * len(bars) + 16
        bbox = QRectF(12, h - bh - 12, 248, bh)
        p.setBrush(self._color("surface", 205))
        p.setPen(QPen(self._color("border", 160), 1.0))
        p.drawRoundedRect(bbox, 8, 8)
        for i, (lbl, val, ck) in enumerate(bars):
            y = bbox.y() + 8 + i * 16
            p.setFont(f_xs)
            p.setPen(self._color("text"))
            p.drawText(QRectF(bbox.x() + 8, y, 92, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl)
            bar_bg = QRectF(bbox.x() + 102, y + 3, 108, 8)
            p.setBrush(self._color("bg_deep", 220))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(bar_bg, 3, 3)
            bar_fg = QRectF(bar_bg.x(), bar_bg.y(), bar_bg.width() * (max(0, min(100, val)) / 100.0), 8)
            p.setBrush(self._color(ck, 235))
            p.drawRoundedRect(bar_fg, 3, 3)
            p.setPen(self._color(ck))
            p.drawText(QRectF(bbox.x() + 214, y, 28, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(val))

        # Bloco baixo-direito: Alertas diagnósticos / Hover
        alerts = m.get("alerts") or []
        if alerts:
            ah = min(2, len(alerts)) * 22 + 16
            abox = QRectF(max(248.0, w - 340), h - ah - 12, min(328.0, w - 260), ah)
            p.setBrush(self._color("surface", 210))
            lvl0 = str(alerts[0].get("level", "info"))
            border_k = "danger" if lvl0 == "crit" else ("warn" if lvl0 == "warn" else "good")
            p.setPen(QPen(self._color(border_k, 210), 1.2))
            p.drawRoundedRect(abox, 8, 8)
            p.setFont(f_xs)
            for idx, al in enumerate(alerts[:2]):
                lvl = str(al.get("level", "info"))
                ck = "danger" if lvl == "crit" else ("warn" if lvl == "warn" else ("good" if lvl == "ok" else "muted"))
                p.setPen(self._color(ck))
                p.drawText(QRectF(abox.x() + 10, abox.y() + 6 + idx * 21, abox.width() - 20, 19), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, str(al.get("text", "")))
