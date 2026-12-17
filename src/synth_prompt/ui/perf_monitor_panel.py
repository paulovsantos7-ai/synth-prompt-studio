"""Aba opcional 'Desempenho & Logs' + HUD Mini-Log flutuante + Controlador Qt (Modo Recepção / Economia)."""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import (
    QEvent,
    QObject,
    QPointF,
    QRectF,
    Qt,
    QTimer,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QShortcut,
    QTextCursor,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.resource_governor import (
    EffectiveTier,
    GovernorSnapshot,
    PowerMode,
    ResourceGovernor,
    get_resource_governor,
)


def _px_font(px: int, *, bold: bool = False, mono: bool = False) -> QFont:
    f = QFont("Monospace" if mono else "")
    f.setPixelSize(max(8, int(px)))
    f.setBold(bold)
    return f


def _palette_for_light(is_light: bool) -> dict[str, QColor]:
    if is_light:
        return {
            "bg": QColor("#FAF7F0"),
            "surface": QColor("#F0EBE0"),
            "border": QColor("#1E242B"),
            "grid": QColor("#DFD7C8"),
            "text": QColor("#11161D"),
            "muted": QColor("#4A5568"),
            "accent": QColor("#B45309"),
            "ok": QColor("#166534"),
            "warn": QColor("#92400E"),
            "err": QColor("#991B1B"),
            "hud_bg": QColor(250, 247, 240, 236),
        }
    return {
        "bg": QColor("#0F172A"),
        "surface": QColor("#162032"),
        "border": QColor("#334155"),
        "grid": QColor("#1E293B"),
        "text": QColor("#F8FAFC"),
        "muted": QColor("#94A3B8"),
        "accent": QColor("#38BDF8"),
        "ok": QColor("#34D399"),
        "warn": QColor("#FBBF24"),
        "err": QColor("#F87171"),
        "hud_bg": QColor(12, 19, 32, 232),
    }


def detect_light_theme(widget: QWidget | None = None, tokens: dict[str, Any] | None = None) -> bool:
    if tokens:
        sid = str(tokens.get("id", "") or "").lower()
        if sid == "paper_daylight":
            return True
        raw_bg = QColor(str(tokens.get("bg_deep") or tokens.get("bg") or ""))
        if raw_bg.isValid():
            return raw_bg.lightnessF() > 0.62
    if widget is not None:
        win = widget.window()
        if win is not None:
            col = win.palette().window().color()
            if col.isValid():
                return col.lightnessF() > 0.62
    return True


class SparklineCard(QWidget):
    """Cartão KPI leve renderizado em QPainter puro (sem matplotlib / zero alocação excessiva)."""

    def __init__(self, title: str, unit_hint: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._unit_hint = unit_hint
        self._value = "--"
        self._sub = ""
        self._series: tuple[float, ...] = ()
        self._max_scale = 100.0
        self._is_light = True
        self._status = "normal"  # normal | ok | warn | err
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_light_theme(self, is_light: bool) -> None:
        if self._is_light != is_light:
            self._is_light = is_light
            self.update()

    def set_data(
        self,
        *,
        value: str,
        sub: str,
        series: tuple[float, ...],
        max_scale: float = 100.0,
        status: str = "normal",
    ) -> None:
        self._value = value
        self._sub = sub
        self._series = series
        self._max_scale = max(1.0, float(max_scale))
        self._status = status
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        pal = _palette_for_light(self._is_light)
        line_col = pal.get(self._status, pal["accent"])

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        p.setPen(QPen(pal["border"], 1.1))
        p.setBrush(pal["bg"])
        p.drawRoundedRect(r, 8.0, 8.0)

        p.setFont(_px_font(10, bold=True))
        p.setPen(pal["muted"])
        p.drawText(QRectF(12, 8, r.width() - 24, 15), int(Qt.AlignmentFlag.AlignLeft), self._title)

        p.setFont(_px_font(18, bold=True, mono=True))
        p.setPen(pal["text"])
        p.drawText(QRectF(12, 23, r.width() - 24, 24), int(Qt.AlignmentFlag.AlignLeft), self._value)

        p.setFont(_px_font(10, mono=True))
        p.setPen(pal["muted"])
        p.drawText(QRectF(12, 46, r.width() - 24, 14), int(Qt.AlignmentFlag.AlignLeft), self._sub)

        # Sparkline inferior
        plot = QRectF(12, 64, r.width() - 24, r.height() - 72)
        if plot.width() > 20 and plot.height() > 10:
            p.setPen(QPen(pal["grid"], 1.0))
            p.setBrush(pal["surface"])
            p.drawRoundedRect(plot, 4.0, 4.0)

            pts_data = self._series
            if len(pts_data) >= 2:
                peak = max(self._max_scale, max(pts_data))
                step = plot.width() / max(1, len(pts_data) - 1)
                path = QPainterPath()
                for i, v in enumerate(pts_data):
                    x = plot.left() + i * step
                    norm = max(0.0, min(1.0, v / peak))
                    y = plot.bottom() - 2.0 - norm * (plot.height() - 4.0)
                    if i == 0:
                        path.moveTo(x, y)
                    else:
                        path.lineTo(x, y)
                p.setPen(QPen(line_col, 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

        p.end()


class PerfLogHudOverlay(QWidget):
    """Mini-HUD opcional exibido diretamente sobre a tela ativa (FPS, RAM, CPU, LOD e últimas 4 linhas de log)."""

    CORNERS = ("bottom_right", "bottom_left", "top_right", "top_left")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._snap: GovernorSnapshot | None = None
        self._is_light = True
        self._corner = "bottom_right"
        self.hide()

    def set_corner(self, corner: str) -> None:
        if corner in self.CORNERS:
            self._corner = corner
            self.reposition()

    def set_light_theme(self, is_light: bool) -> None:
        self._is_light = bool(is_light)
        if self.isVisible():
            self.update()

    def set_snapshot(self, snap: GovernorSnapshot) -> None:
        self._snap = snap
        if self.isVisible():
            self.update()

    def reposition(self) -> None:
        par = self.parentWidget()
        if par is None:
            return
        pw, ph = par.width(), par.height()
        ow = min(460, max(280, pw - 36))
        oh = 112
        # Recuos pensados para não cobrir barras do estúdio nem o toast inferior
        if self._corner == "bottom_right":
            x = max(12, pw - ow - 22)
            y = max(12, ph - oh - (136 if ph >= 720 else 64))
        elif self._corner == "bottom_left":
            x = 18
            y = max(12, ph - oh - (210 if ph >= 720 else 64))
        elif self._corner == "top_right":
            x = max(12, pw - ow - 22)
            y = 148 if ph >= 720 else 18
        else:
            x = 18
            y = 148 if ph >= 720 else 18
        self.setGeometry(x, y, ow, oh)

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self._snap is None:
            return
        snap = self._snap
        pal = _palette_for_light(self._is_light)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        p.setPen(QPen(pal["border"], 1.2))
        p.setBrush(pal["hud_bg"])
        p.drawRoundedRect(r, 8.0, 8.0)

        tier_col = {
            EffectiveTier.ACTIVE: pal["ok"],
            EffectiveTier.ECO: pal["warn"],
            EffectiveTier.RECEPTION: pal["accent"],
        }[snap.tier]
        p.fillRect(QRectF(r.left() + 8, r.top() + 2, r.width() - 16, 2.5), tier_col)

        gpu_s = "" if snap.system.gpu_busy_pct is None else f" · GPU {snap.system.gpu_busy_pct:.0f}%"
        hdr = (
            f"[{snap.tier_label} · LOD{int(snap.lod)}] "
            f"{snap.frame.fps:.0f} FPS ({snap.frame.p95_ms:.1f}ms) · "
            f"CPU {snap.system.cpu_sys_pct:.0f}% · RSS {snap.system.rss_mb:.0f}MB{gpu_s}"
        )
        p.setFont(_px_font(10, bold=True, mono=True))
        p.setPen(pal["text"])
        p.drawText(QRectF(10, 9, r.width() - 20, 16), int(Qt.AlignmentFlag.AlignLeft), hdr)

        p.setPen(QPen(pal["grid"], 1.0))
        p.drawLine(QPointF(10, 27), QPointF(r.width() - 10, 27))

        p.setFont(_px_font(9, mono=True))
        logs = snap.recent_logs[-4:]
        y = 32.0
        for entry in logs:
            if entry.level == "WARN":
                p.setPen(pal["warn"])
            elif entry.level == "ERROR":
                p.setPen(pal["err"])
            else:
                p.setPen(pal["muted"])
            p.drawText(
                QRectF(10, y, r.width() - 20, 15),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                entry.format_line()[:86],
            )
            y += 17.5

        p.end()


class PerfMonitorTab(QWidget):
    """Aba separada e opcional exibindo telemetria gráfica, CPU/RAM, controles de Game Design e console de logs."""

    def __init__(
        self,
        governor: ResourceGovernor,
        controller: "ReceptionGovernorQt",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._gov = governor
        self._ctrl = controller
        self._last_log_seq = 0
        self._is_light = True
        self._active_filter = "TODOS"
        self._visible_flag = False
        self._build_ui()
        self.apply_theme(is_light=True)

    @property
    def is_tab_actively_visible(self) -> bool:
        return self._visible_flag and self.isVisible()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # ---- 1. BARRA SUPERIOR: MODO, HUD OPCIONAL, AÇÕES ----
        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.badge_lbl = QLabel("● ATIVO · 60 FPS")
        self.badge_lbl.setFont(_px_font(11, bold=True, mono=True))
        self.badge_lbl.setContentsMargins(8, 4, 8, 4)
        bar.addWidget(self.badge_lbl)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Automático (Idle + Histerese)", PowerMode.AUTO.value)
        self.mode_combo.addItem("Ativo (60 FPS · LOD 0)", PowerMode.ACTIVE.value)
        self.mode_combo.addItem("Eco (30 FPS · LOD 1)", PowerMode.ECO.value)
        self.mode_combo.addItem("Recepção / Standby (0–4 FPS · LOD 2)", PowerMode.RECEPTION.value)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        bar.addWidget(self.mode_combo)

        self.btn_reception = QPushButton("🌙 Modo Recepção")
        self.btn_reception.setCheckable(True)
        self.btn_reception.setToolTip("Atalho: Ctrl+Shift+R")
        self.btn_reception.clicked.connect(lambda: self._ctrl.toggle_reception())
        bar.addWidget(self.btn_reception)

        self.btn_hud = QPushButton("▤ HUD Mini-Log na Tela")
        self.btn_hud.setCheckable(True)
        self.btn_hud.setToolTip("Exibe resumo + últimas 4 linhas de log sobre a tela ativa (Ctrl+Shift+L)")
        self.btn_hud.toggled.connect(self._ctrl.set_hud_visible)
        bar.addWidget(self.btn_hud)

        self.corner_combo = QComboBox()
        self.corner_combo.addItem("HUD: Inf-Dir", "bottom_right")
        self.corner_combo.addItem("HUD: Inf-Esq", "bottom_left")
        self.corner_combo.addItem("HUD: Sup-Dir", "top_right")
        self.corner_combo.addItem("HUD: Sup-Esq", "top_left")
        self.corner_combo.currentIndexChanged.connect(
            lambda: self._ctrl.set_hud_corner(str(self.corner_combo.currentData()))
        )
        bar.addWidget(self.corner_combo)

        bar.addStretch(1)

        self.btn_snap = QPushButton("📌 Snapshot")
        self.btn_snap.clicked.connect(self._ctrl.log_snapshot_now)
        bar.addWidget(self.btn_snap)

        self.btn_trim = QPushButton("🧹 Trim RAM")
        self.btn_trim.clicked.connect(self._ctrl.trim_memory_now)
        bar.addWidget(self.btn_trim)

        self.btn_export = QPushButton("💾 Exportar JSONL")
        self.btn_export.clicked.connect(self._on_export)
        bar.addWidget(self.btn_export)

        self.btn_clear = QPushButton("Limpar")
        self.btn_clear.clicked.connect(self._on_clear_logs)
        bar.addWidget(self.btn_clear)

        root.addLayout(bar)

        # ---- 2. GRID DE 4 KPI CARDS COM SPARKLINE ----
        grid = QGridLayout()
        grid.setSpacing(8)
        self.card_fps = SparklineCard("DESEMPENHO GRÁFICO · FPS & BUDGET")
        self.card_cpu = SparklineCard("CPU · SISTEMA & PROCESSO")
        self.card_ram = SparklineCard("MEMÓRIA · RSS & SISTEMA")
        self.card_gov = SparklineCard("OTIMIZAÇÃO · LOD & FRAME TIME")
        grid.addWidget(self.card_fps, 0, 0)
        grid.addWidget(self.card_cpu, 0, 1)
        grid.addWidget(self.card_ram, 0, 2)
        grid.addWidget(self.card_gov, 0, 3)
        root.addLayout(grid)

        # ---- 3. CONTROLES DE GAME DESIGN ----
        opt_frame = QFrame()
        opt_frame.setObjectName("perfOptFrame")
        opt_lay = QHBoxLayout(opt_frame)
        opt_lay.setContentsMargins(10, 6, 10, 6)
        opt_lay.setSpacing(10)

        opt_lay.addWidget(QLabel("Idle→Eco (s):"))
        self.spin_eco = QSpinBox()
        self.spin_eco.setRange(3, 300)
        self.spin_eco.setValue(int(self._gov.config.idle_to_eco_sec))
        self.spin_eco.valueChanged.connect(self._on_config_changed)
        opt_lay.addWidget(self.spin_eco)

        opt_lay.addWidget(QLabel("Idle→Recepção (s):"))
        self.spin_rec = QSpinBox()
        self.spin_rec.setRange(10, 1800)
        self.spin_rec.setValue(int(self._gov.config.idle_to_reception_sec))
        self.spin_rec.valueChanged.connect(self._on_config_changed)
        opt_lay.addWidget(self.spin_rec)

        self.chk_min = QCheckBox("Pausar ao minimizar")
        self.chk_min.setChecked(self._gov.config.pause_when_minimized)
        self.chk_min.toggled.connect(self._on_config_changed)
        opt_lay.addWidget(self.chk_min)

        self.chk_hidden = QCheckBox("Hidden-Tab Culling")
        self.chk_hidden.setChecked(self._gov.config.hidden_tab_culling)
        self.chk_hidden.toggled.connect(self._on_config_changed)
        opt_lay.addWidget(self.chk_hidden)

        self.chk_cull = QCheckBox("Label Culling (3D)")
        self.chk_cull.setChecked(self._gov.config.force_label_culling)
        self.chk_cull.toggled.connect(self._on_config_changed)
        opt_lay.addWidget(self.chk_cull)

        self.chk_gpu = QCheckBox("GPU sysfs")
        self.chk_gpu.setChecked(self._gov.config.probe_gpu_sysfs)
        self.chk_gpu.toggled.connect(self._on_config_changed)
        opt_lay.addWidget(self.chk_gpu)

        opt_lay.addStretch(1)
        root.addWidget(opt_frame)

        # ---- 4. FILTRO + CONSOLE DE LOGS ----
        flt = QHBoxLayout()
        flt.setSpacing(6)
        flt.addWidget(QLabel("LOGS EM TEMPO REAL:"))
        self._filter_btns: dict[str, QPushButton] = {}
        for tag in ("TODOS", "GFX", "SYS", "ECO", "LOD", "GC", "WARN"):
            b = QPushButton(tag)
            b.setCheckable(True)
            b.setChecked(tag == "TODOS")
            b.clicked.connect(lambda _c, t=tag: self._set_log_filter(t))
            self._filter_btns[tag] = b
            flt.addWidget(b)
        flt.addStretch(1)
        self.chk_autoscroll = QCheckBox("Auto-scroll")
        self.chk_autoscroll.setChecked(True)
        flt.addWidget(self.chk_autoscroll)
        root.addLayout(flt)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(400)
        self.log_view.setFont(_px_font(11, mono=True))
        self.log_view.setPlaceholderText("Aguardando eventos gráficos e de telemetria...")
        root.addWidget(self.log_view, 1)

        hint = QLabel("Atalhos: Ctrl+Shift+M abrir/fechar aba  ·  Ctrl+Shift+L HUD mini-log na tela  ·  Ctrl+Shift+R alternar Modo Recepção")
        hint.setFont(_px_font(10))
        root.addWidget(hint)

    def showEvent(self, event) -> None:  # noqa: N802
        self._visible_flag = True
        super().showEvent(event)
        self._ctrl.on_tab_visibility_changed(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._visible_flag = False
        super().hideEvent(event)
        self._ctrl.on_tab_visibility_changed(False)

    def apply_theme(self, *, is_light: bool) -> None:
        self._is_light = bool(is_light)
        pal = _palette_for_light(is_light)
        for card in (self.card_fps, self.card_cpu, self.card_ram, self.card_gov):
            card.set_light_theme(is_light)
        self.setStyleSheet(
            f"""
            PerfMonitorTab {{
                background-color: {pal['surface'].name()};
                color: {pal['text'].name()};
            }}
            QFrame#perfOptFrame {{
                background-color: {pal['bg'].name()};
                border: 1px solid {pal['border'].name()};
                border-radius: 6px;
            }}
            QPlainTextEdit {{
                background-color: {pal['bg'].name()};
                color: {pal['text'].name()};
                border: 1px solid {pal['border'].name()};
                border-radius: 6px;
                padding: 6px;
            }}
            """
        )

    def _on_mode_changed(self) -> None:
        val = str(self.mode_combo.currentData())
        self._gov.set_mode(val, reason="Seletor da aba Desempenho")
        self.btn_reception.blockSignals(True)
        self.btn_reception.setChecked(val == PowerMode.RECEPTION.value)
        self.btn_reception.blockSignals(False)
        self._ctrl.refresh_now()

    def _on_config_changed(self) -> None:
        self._gov.update_config(
            idle_to_eco_sec=float(self.spin_eco.value()),
            idle_to_reception_sec=float(self.spin_rec.value()),
            pause_when_minimized=self.chk_min.isChecked(),
            hidden_tab_culling=self.chk_hidden.isChecked(),
            force_label_culling=self.chk_cull.isChecked(),
            probe_gpu_sysfs=self.chk_gpu.isChecked(),
        )
        self._ctrl.refresh_now()

    def _set_log_filter(self, tag: str) -> None:
        self._active_filter = tag
        for t, b in self._filter_btns.items():
            b.blockSignals(True)
            b.setChecked(t == tag)
            b.blockSignals(False)
        self._last_log_seq = 0
        self.log_view.clear()
        self._append_new_logs()

    def _on_clear_logs(self) -> None:
        self._gov.clear_logs()
        self._last_log_seq = 0
        self.log_view.clear()
        self._append_new_logs()

    def _on_export(self) -> None:
        default_name = f"synth_prompt_perf_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
        path_s, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Logs de Desempenho",
            str(Path.home() / default_name),
            "JSON Lines (*.jsonl);;Todos os arquivos (*)",
        )
        if not path_s:
            return
        self._gov.export_jsonl(Path(path_s))
        self._append_new_logs()

    def _append_new_logs(self) -> None:
        entries = self._gov.logs_since(self._last_log_seq)
        if not entries:
            return
        flt = self._active_filter
        for e in entries:
            self._last_log_seq = max(self._last_log_seq, e.seq)
            if flt == "WARN":
                if e.level not in ("WARN", "ERROR"):
                    continue
            elif flt != "TODOS" and e.tag != flt:
                continue
            self.log_view.appendPlainText(e.format_line())
        if self.chk_autoscroll.isChecked():
            cur = self.log_view.textCursor()
            cur.movePosition(QTextCursor.MoveOperation.End)
            self.log_view.setTextCursor(cur)
            self.log_view.ensureCursorVisible()

    def update_snapshot(self, snap: GovernorSnapshot) -> None:
        pal = _palette_for_light(self._is_light)
        badge_col = {
            EffectiveTier.ACTIVE: pal["ok"],
            EffectiveTier.ECO: pal["warn"],
            EffectiveTier.RECEPTION: pal["accent"],
        }[snap.tier]
        self.badge_lbl.setText(f"● {snap.tier_label} · {snap.target_fps} FPS · LOD{int(snap.lod)}")
        self.badge_lbl.setStyleSheet(
            f"color: {badge_col.name()}; border: 1px solid {badge_col.name()}; border-radius: 5px; padding: 3px 8px;"
        )

        # Sincroniza controles sem loops de sinal
        self.btn_reception.blockSignals(True)
        self.btn_reception.setChecked(snap.mode == PowerMode.RECEPTION)
        self.btn_reception.blockSignals(False)

        idx = self.mode_combo.findData(snap.mode.value)
        if idx >= 0 and self.mode_combo.currentIndex() != idx:
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentIndex(idx)
            self.mode_combo.blockSignals(False)

        fm = snap.frame
        sm = snap.system
        fps_status = "ok" if fm.budget_pct <= 85 else ("warn" if fm.budget_pct <= 115 else "err")
        self.card_fps.set_data(
            value=f"{fm.fps:.1f} FPS",
            sub=f"p95 {fm.p95_ms:.1f}ms · bdg {fm.budget_pct:.0f}% · jank {fm.jank_count}",
            series=snap.history_fps,
            max_scale=max(60.0, float(snap.target_fps)),
            status=fps_status,
        )

        cpu_status = "ok" if sm.cpu_sys_pct < 60 else ("warn" if sm.cpu_sys_pct < 82 else "err")
        gpu_txt = "n/d" if sm.gpu_busy_pct is None else f"{sm.gpu_busy_pct:.0f}%"
        self.card_cpu.set_data(
            value=f"{sm.cpu_sys_pct:.1f}%",
            sub=f"proc {sm.cpu_proc_pct:.1f}% · thr {sm.threads} · GPU {gpu_txt}",
            series=snap.history_cpu,
            max_scale=100.0,
            status=cpu_status,
        )

        ram_status = "ok" if sm.ram_sys_pct < 75 else ("warn" if sm.ram_sys_pct < 90 else "err")
        self.card_ram.set_data(
            value=f"{sm.rss_mb:.0f} MB",
            sub=f"HWM {sm.hwm_mb:.0f}MB · Sys {sm.ram_sys_pct:.0f}% · gc {sm.gc_gen0}/{sm.gc_gen1}",
            series=snap.history_rss,
            max_scale=max(256.0, sm.hwm_mb * 1.2),
            status=ram_status,
        )

        self.card_gov.set_data(
            value=f"LOD {int(snap.lod)}",
            sub=f"poll {snap.poll_ms}ms · idle {snap.idle_sec:.0f}s · cull {fm.redraws_culled}",
            series=snap.history_frame_ms,
            max_scale=max(16.7, fm.budget_ms),
            status="ok" if snap.tier == EffectiveTier.ACTIVE else "warn",
        )

        self._append_new_logs()


class ReceptionGovernorQt(QObject):
    """Conector Qt: master timer coalescido, eventFilter O(1), aba opcional, overlay e atalhos."""

    TAB_TITLE = "⚡ Desempenho & Logs"
    _INPUT_EVENTS = frozenset(
        (
            QEvent.Type.MouseMove,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
            QEvent.Type.Wheel,
        )
    )

    def __init__(
        self,
        main_window: QWidget,
        *,
        governor: ResourceGovernor | None = None,
        auto_show_tab: bool = False,
    ) -> None:
        super().__init__(main_window)
        self._win = main_window
        self._gov = governor or get_resource_governor()
        self._tokens: dict[str, Any] = {}
        self._tab_widget: QTabWidget | None = self._find_main_tabs(main_window)
        self._dialog: QDialog | None = None
        self._tab = PerfMonitorTab(self._gov, self)
        self._hud = PerfLogHudOverlay(main_window)
        self._shortcuts: list[QShortcut] = []
        self._attached = True
        self._last_input_ping = 0.0

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self._win.installEventFilter(self)

        # Timer mestre coalescido (único)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_now)
        self._timer.start(500)

        self._install_shortcuts()
        self._sync_theme()

        if auto_show_tab:
            self.set_tab_open(True)

        self.refresh_now()

    @property
    def governor(self) -> ResourceGovernor:
        return self._gov

    @property
    def tab(self) -> PerfMonitorTab:
        return self._tab

    @property
    def hud(self) -> PerfLogHudOverlay:
        return self._hud

    @staticmethod
    def _find_main_tabs(win: QWidget) -> QTabWidget | None:
        best: QTabWidget | None = None
        best_area = 0
        for tw in win.findChildren(QTabWidget):
            area = max(0, tw.width()) * max(0, tw.height())
            if tw.count() >= 2 and area >= best_area:
                best = tw
                best_area = area
        return best

    def _install_shortcuts(self) -> None:
        bindings = (
            ("Ctrl+Shift+M", self.toggle_tab),
            ("Ctrl+Shift+L", self.toggle_hud),
            ("Ctrl+Shift+R", self.toggle_reception),
        )
        for seq, slot in bindings:
            sc = QShortcut(QKeySequence(seq), self._win)
            sc.activated.connect(slot)
            self._shortcuts.append(sc)

    def _sync_theme(self) -> None:
        is_light = detect_light_theme(self._win, self._tokens)
        self._tab.apply_theme(is_light=is_light)
        self._hud.set_light_theme(is_light)

    def set_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        self._sync_theme()

    def is_tab_open(self) -> bool:
        if self._tab_widget is not None:
            return self._tab_widget.indexOf(self._tab) >= 0
        return self._dialog is not None and self._dialog.isVisible()

    def set_tab_open(self, open_flag: bool) -> None:
        if self._tab_widget is None:
            self._tab_widget = self._find_main_tabs(self._win)
        if self._tab_widget is not None:
            idx = self._tab_widget.indexOf(self._tab)
            if open_flag:
                if idx < 0:
                    idx = self._tab_widget.addTab(self._tab, self.TAB_TITLE)
                self._tab_widget.setCurrentIndex(idx)
            elif idx >= 0:
                self._tab_widget.removeTab(idx)
            self.refresh_now()
            return

        # Fallback limpo: janela opcional acoplada se a UI principal usar QStackedWidget customizado
        if open_flag:
            if self._dialog is None:
                dlg = QDialog(self._win)
                dlg.setWindowTitle(f"Synth-Prompt · {self.TAB_TITLE}")
                dlg.resize(980, 560)
                lay = QVBoxLayout(dlg)
                lay.setContentsMargins(0, 0, 0, 0)
                lay.addWidget(self._tab)
                self._dialog = dlg
            self._dialog.show()
            self._dialog.raise_()
            self._dialog.activateWindow()
        elif self._dialog is not None:
            self._dialog.hide()
        self.refresh_now()

    def toggle_tab(self) -> None:
        self.set_tab_open(not self.is_tab_open())

    def set_hud_visible(self, visible: bool) -> None:
        self._tab.btn_hud.blockSignals(True)
        self._tab.btn_hud.setChecked(bool(visible))
        self._tab.btn_hud.blockSignals(False)
        if visible:
            self._hud.reposition()
            self._hud.show()
            self._hud.raise_()
        else:
            self._hud.hide()
        self.refresh_now()

    def toggle_hud(self) -> None:
        self.set_hud_visible(not self._hud.isVisible())

    def set_hud_corner(self, corner: str) -> None:
        self._hud.set_corner(corner)

    def toggle_reception(self) -> None:
        self._gov.toggle_reception()
        self.refresh_now()

    def log_snapshot_now(self) -> None:
        snap = self._gov.tick(
            window_active=self._win.isActiveWindow(),
            minimized=self._win.isMinimized(),
            tab_visible=self._tab.is_tab_actively_visible,
            hud_visible=self._hud.isVisible(),
        )
        self._gov.log_benchmark_snapshot(snap)
        self._tab.update_snapshot(snap)
        self._hud.set_snapshot(snap)

    def trim_memory_now(self) -> None:
        self._gov.trim_memory(reason="Botão Trim RAM")
        self.refresh_now()

    def on_tab_visibility_changed(self, _visible: bool) -> None:
        self.refresh_now()

    def refresh_now(self) -> None:
        if not self._attached:
            return
        self._sync_theme()
        tab_vis = self._tab.is_tab_actively_visible
        hud_vis = self._hud.isVisible()
        snap = self._gov.tick(
            window_active=self._win.isActiveWindow(),
            minimized=self._win.isMinimized(),
            tab_visible=tab_vis,
            hud_visible=hud_vis,
            sample_system=True,
        )
        if tab_vis:
            self._tab.update_snapshot(snap)
        if hud_vis:
            self._hud.set_snapshot(snap)
            self._hud.raise_()
        if self._timer.interval() != snap.poll_ms:
            self._timer.setInterval(snap.poll_ms)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        etype = event.type()
        if etype in self._INPUT_EVENTS:
            now = time.monotonic()
            # Throttle para manter overhead próximo de zero durante movimento contínuo do mouse
            if now - self._last_input_ping >= 0.25:
                self._last_input_ping = now
                woke = self._gov.mark_user_input(now)
                if woke:
                    self._timer.setInterval(250)
                    QTimer.singleShot(0, self.refresh_now)
        elif obj is self._win:
            if etype == QEvent.Type.Paint:
                self._gov.record_paint_timestamp()
            elif etype == QEvent.Type.Resize and self._hud.isVisible():
                self._hud.reposition()
            elif etype in (QEvent.Type.WindowStateChange, QEvent.Type.ApplicationActivate, QEvent.Type.ApplicationDeactivate):
                QTimer.singleShot(0, self.refresh_now)
        return False

    def detach(self) -> None:
        self._attached = False
        self._timer.stop()
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
            except RuntimeError:
                pass
        try:
            self._win.removeEventFilter(self)
        except RuntimeError:
            pass
        self._hud.hide()


def attach_perf_monitor(main_window: QWidget, *, auto_show_tab: bool = False) -> ReceptionGovernorQt:
    """Anexa (de forma idempotente) o Governador de Recursos + Aba opcional + HUD Mini-Log à janela principal."""
    existing = getattr(main_window, "_sp_reception_gov", None)
    if isinstance(existing, ReceptionGovernorQt):
        return existing
    ctrl = ReceptionGovernorQt(main_window, auto_show_tab=auto_show_tab)
    setattr(main_window, "_sp_reception_gov", ctrl)
    return ctrl
