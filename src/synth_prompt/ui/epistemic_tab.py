"""Aba UI: Motor Epistêmico Experimental (6 Lentes) + Atlas Visual Dono do Conhecimento (v1.1.0)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.epistemic_engine import (
    ENGINE_ONTOLOGY_LAYERS,
    EPISTEMIC_AXES,
    EPISTEMIC_PRESETS,
    EpistemicAxis,
    compile_epistemic_directive,
    default_epistemic_state,
    evaluate_couplings,
    intensity_tier,
)


class KnowledgeArchitectureCanvas(QWidget):
    """Diagrama vivo em QPainter mostrando: Estúdio (Dono) ↔ Bibliotecas (.zip) ↔ Agentes ↔ Motor Epistêmico ↔ Projeto (.synthproj)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(210)
        self.setMaximumHeight(250)
        self._libs_loaded = 0
        self._libs_total = 0
        self._taxon_name = "—"
        self._taxon_lib = "—"
        self._active_lenses: list[tuple[str, str]] = []
        self._project_name = "Sem_Titulo"
        self._checkpoints = 0

    def update_graph(
        self,
        *,
        libs_loaded: int,
        libs_total: int,
        taxon_name: str,
        taxon_lib: str,
        active_lenses: list[tuple[str, str]],
        project_name: str,
        checkpoints: int,
    ) -> None:
        self._libs_loaded = libs_loaded
        self._libs_total = libs_total
        self._taxon_name = taxon_name
        self._taxon_lib = taxon_lib
        self._active_lenses = active_lenses
        self._project_name = project_name
        self._checkpoints = checkpoints
        self.update()

    def _draw_node(
        self,
        p: QPainter,
        rect: QRectF,
        title: str,
        subtitle: str,
        border_hex: str,
        bg_hex: str = "#0F172A",
    ) -> None:
        p.setBrush(QColor(bg_hex))
        p.setPen(QPen(QColor(border_hex), 1.8))
        p.drawRoundedRect(rect, 10, 10)

        f_t = QFont("DejaVu Sans", 9)
        f_t.setBold(True)
        p.setFont(f_t)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(rect.x() + 8, rect.y() + 6, rect.width() - 16, 20), Qt.AlignmentFlag.AlignCenter, title)

        f_s = QFont("DejaVu Sans", 8)
        p.setFont(f_s)
        p.setPen(QColor("#CBD5E1"))
        p.drawText(QRectF(rect.x() + 8, rect.y() + 26, rect.width() - 16, rect.height() - 32),
                   Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, subtitle)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        p.fillRect(self.rect(), QColor("#070D19"))

        # Moldura sutil
        p.setPen(QPen(QColor("#1E3A5F"), 1.2))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)

        # Posições proporcionais
        core_w = min(290.0, w * 0.28)
        core_rect = QRectF((w - core_w) * 0.5, 14, core_w, 54)

        col_w = min(230.0, (w - 84) * 0.23)
        mid_y = 90.0
        node_h = 58.0

        r_libs = QRectF(18, mid_y, col_w, node_h)
        r_agent = QRectF(w * 0.5 - col_w - 14, mid_y, col_w, node_h) if w > 980 else QRectF(18 + col_w + 14, mid_y, col_w, node_h)
        r_epist = QRectF(w * 0.5 + 14, mid_y, col_w, node_h) if w > 980 else QRectF(w - 18 - col_w * 2 - 14, mid_y, col_w, node_h)
        r_proj = QRectF(w - 18 - col_w, mid_y, col_w, node_h)

        # Caso tela menor, evita sobreposição
        if w <= 980:
            gap = 12.0
            col_w = (w - 36 - gap * 3) / 4.0
            r_libs = QRectF(18, mid_y, col_w, node_h)
            r_agent = QRectF(18 + (col_w + gap), mid_y, col_w, node_h)
            r_epist = QRectF(18 + (col_w + gap) * 2, mid_y, col_w, node_h)
            r_proj = QRectF(18 + (col_w + gap) * 3, mid_y, col_w, node_h)

        build_w = min(380.0, w * 0.42)
        r_build = QRectF((w - build_w) * 0.5, h - 50, build_w, 38)

        # Conectores
        pen_link = QPen(QColor("#38BDF8"), 1.6, Qt.PenStyle.DashLine)
        p.setPen(pen_link)
        for target in (r_libs, r_agent, r_epist, r_proj):
            p.drawLine(QPointF(core_rect.center().x(), core_rect.bottom()), QPointF(target.center().x(), target.top()))

        pen_flow = QPen(QColor("#10B981"), 2.0)
        p.setPen(pen_flow)
        p.drawLine(QPointF(r_libs.right(), r_libs.center().y()), QPointF(r_agent.left(), r_agent.center().y()))
        p.drawLine(QPointF(r_agent.right(), r_agent.center().y()), QPointF(r_epist.left(), r_epist.center().y()))
        p.drawLine(QPointF(r_epist.right(), r_epist.center().y()), QPointF(r_proj.left(), r_proj.center().y()))
        p.drawLine(QPointF(r_proj.center().x(), r_proj.bottom()), QPointF(r_build.right() - 18, r_build.top()))
        p.drawLine(QPointF(r_agent.center().x(), r_agent.bottom()), QPointF(r_build.left() + 18, r_build.top()))

        # Nós
        self._draw_node(
            p, core_rect,
            "⚙️ ESTÚDIO = DONO DO CONHECIMENTO",
            "Motor central (Kernel): orquestra estado, acoplamentos e builds.",
            "#38BDF8", "#0C2446",
        )
        self._draw_node(
            p, r_libs,
            "📚 BIBLIOTECAS (.ZIP)",
            f"{self._libs_loaded}/{self._libs_total} montadas\n(módulos independentes)",
            "#60A5FA",
        )
        self._draw_node(
            p, r_agent,
            "🎭 AGENTE ATIVO (Prefab)",
            f"{self._taxon_name[:28]}\nLê: {self._taxon_lib[:24]}",
            "#F43F5E",
        )
        lens_summary = ", ".join(t[:5] for t, _ in self._active_lenses) if self._active_lenses else "Nenhuma ativa"
        self._draw_node(
            p, r_epist,
            f"🧪 EPISTÊMICO ({len(self._active_lenses)}/6)",
            lens_summary,
            "#A855F7",
        )
        self._draw_node(
            p, r_proj,
            "💾 PROJETO (.synthproj)",
            f"{self._project_name[:22]}\n{self._checkpoints} checkpoint(s)",
            "#10B981",
        )
        self._draw_node(
            p, r_build,
            "⚡ BUILD FINAL → PROMPT EXECUTÁVEL (Clipboard / Markdown)",
            "",
            "#34D399", "#063628",
        )
        p.end()


class _AxisCard(QFrame):
    """Cartão de uma lente epistêmica (Toggle ON/OFF + Slider 0–100% + Operadores clicáveis)."""

    changed = pyqtSignal()

    def __init__(self, axis: EpistemicAxis, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.axis = axis
        self._syncing = True
        self.setObjectName("skinBar")
        self.setStyleSheet(f"QFrame#skinBar {{ border: 1.5px solid {axis.color}; border-radius: 8px; }}")

        vl = QVBoxLayout(self)
        vl.setContentsMargins(10, 8, 10, 8)
        vl.setSpacing(6)

        hdr = QHBoxLayout()
        self.btn_toggle = QPushButton(f"{axis.icon} {axis.title}")
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.toggled.connect(self._emit_if_ready)
        hdr.addWidget(self.btn_toggle)

        self.val_lbl = QLabel("0%")
        self.val_lbl.setStyleSheet(f"font-weight: 900; color: {axis.color}; min-width: 72px;")
        self.val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        hdr.addWidget(self.val_lbl)
        vl.addLayout(hdr)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.valueChanged.connect(self._on_slider)
        vl.addWidget(self.slider)

        meta = QLabel(axis.short_metaphor)
        meta.setWordWrap(True)
        meta.setStyleSheet("color: #CBD5E1; font-size: 11.5px;")
        vl.addWidget(meta)

        self.concept_list = QListWidget()
        self.concept_list.setAlternatingRowColors(True)
        self.concept_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.concept_list.setMinimumHeight(115)
        for c in axis.concepts:
            self.concept_list.addItem(c)
        self.concept_list.itemSelectionChanged.connect(self._emit_if_ready)
        vl.addWidget(self.concept_list, 1)

        self._syncing = False

    def _on_slider(self, val: int) -> None:
        self.val_lbl.setText(f"{val}% {intensity_tier(val)[:4]}")
        if not self._syncing:
            if val > 0 and not self.btn_toggle.isChecked():
                self._syncing = True
                self.btn_toggle.setChecked(True)
                self._syncing = False
            elif val == 0 and self.btn_toggle.isChecked():
                self._syncing = True
                self.btn_toggle.setChecked(False)
                self._syncing = False
            self.changed.emit()

    def _emit_if_ready(self) -> None:
        if not self._syncing:
            self.changed.emit()

    def export_axis_state(self) -> dict[str, Any]:
        return {
            "enabled": self.btn_toggle.isChecked(),
            "intensity": self.slider.value(),
            "concepts": [it.text() for it in self.concept_list.selectedItems()],
        }

    def import_axis_state(self, data: dict[str, Any]) -> None:
        self._syncing = True
        try:
            enabled = bool(data.get("enabled", False))
            intensity = max(0, min(100, int(data.get("intensity", self.axis.default_intensity))))
            concepts = {str(c) for c in data.get("concepts", [])}
            self.btn_toggle.setChecked(enabled)
            self.slider.setValue(intensity)
            self.val_lbl.setText(f"{intensity}% {intensity_tier(intensity)[:4]}")
            self.concept_list.clearSelection()
            for i in range(self.concept_list.count()):
                it = self.concept_list.item(i)
                if it.text() in concepts:
                    it.setSelected(True)
        finally:
            self._syncing = False


class EpistemicAndAtlasTab(QWidget):
    """Motor Epistêmico Experimental (6 lentes) + Acoplamentos + Atlas Dono do Conhecimento."""

    directiveChanged = pyqtSignal(str)
    projectNotesChanged = pyqtSignal(str)

    def __init__(
        self,
        on_inject_directive: Callable[[str, bool], None],
        on_restore_checkpoint: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_inject_directive = on_inject_directive
        self._on_restore_checkpoint = on_restore_checkpoint
        self._cards: dict[str, _AxisCard] = {}
        self._syncing = True

        self._build_ui()
        self.import_state(default_epistemic_state())
        self._syncing = False
        self._recompute_preview(emit_signal=False)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # Barra de presets epistêmicos
        preset_bar = QFrame()
        preset_bar.setObjectName("skinBar")
        ph = QHBoxLayout(preset_bar)
        ph.setContentsMargins(10, 6, 10, 6)
        ph.setSpacing(6)
        lbl = QLabel("🧪 Lentes Epistêmicas:")
        lbl.setStyleSheet("font-weight: 900;")
        ph.addWidget(lbl)
        for pid, (label, values) in EPISTEMIC_PRESETS.items():
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, vals=values: self._apply_preset(vals))
            ph.addWidget(b)
        ph.addStretch()
        self.badge_lbl = QLabel("0/6 ativas")
        self.badge_lbl.setStyleSheet("font-weight: 800; color: #38BDF8;")
        ph.addWidget(self.badge_lbl)
        root.addWidget(preset_bar)

        sub = QTabWidget()

        # --- Sub-aba 1: Grid 2x3 das 6 Lentes Experimentais ---
        tab_lenses = QWidget()
        grid = QGridLayout(tab_lenses)
        grid.setContentsMargins(6, 6, 6, 6)
        grid.setSpacing(10)
        for idx, axis in enumerate(EPISTEMIC_AXES):
            card = _AxisCard(axis)
            card.changed.connect(self._on_card_changed)
            self._cards[axis.id] = card
            grid.addWidget(card, idx // 3, idx % 3)
        sub.addTab(tab_lenses, "🔬 6 Lentes Experimentais")

        # --- Sub-aba 2: Acoplamentos, Notas do Projeto & Diretiva Compilada ---
        tab_synth = QWidget()
        sv = QVBoxLayout(tab_synth)
        sv.setContentsMargins(8, 8, 8, 8)
        sv.setSpacing(8)

        sv.addWidget(QLabel("⚡ Acoplamentos Emergentes Detectados entre as Lentes Ativas:"))
        self.couplings_lbl = QLabel("Ative 2 ou mais lentes para gerar acoplamentos.")
        self.couplings_lbl.setWordWrap(True)
        self.couplings_lbl.setStyleSheet(
            "padding: 10px; border: 1px solid #475569; border-radius: 6px; background: #0F172A; font-weight: 600;"
        )
        sv.addWidget(self.couplings_lbl)

        sv.addWidget(QLabel("📝 Notas / Intenção do Projeto (salvo dentro do .synthproj):"))
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Registre objetivos, hipóteses abertas ou decisões deste projeto...")
        self.notes_edit.setMaximumHeight(110)
        self.notes_edit.textChanged.connect(self._on_notes_changed)
        sv.addWidget(self.notes_edit)

        sv.addWidget(QLabel("🧬 Diretiva Epistêmica Compilada (injetada automaticamente no Articulador):"))
        self.directive_preview = QPlainTextEdit()
        self.directive_preview.setReadOnly(True)
        sv.addWidget(self.directive_preview, 1)

        srow = QHBoxLayout()
        btn_inject_merge = QPushButton("🧪 Mesclar no Articulador")
        btn_inject_merge.clicked.connect(lambda: self._on_inject_directive(self.compile_current_directive(), True))
        btn_inject_only = QPushButton("🎯 Usar Só Diretiva Epistêmica")
        btn_inject_only.clicked.connect(lambda: self._on_inject_directive(self.compile_current_directive(), False))
        srow.addStretch()
        srow.addWidget(btn_inject_merge)
        srow.addWidget(btn_inject_only)
        sv.addLayout(srow)
        sub.addTab(tab_synth, "⚡ Acoplamentos & Notas do Projeto")

        # --- Sub-aba 3: Atlas Dono do Conhecimento (Motor de Jogos) ---
        tab_atlas = QWidget()
        av = QVBoxLayout(tab_atlas)
        av.setContentsMargins(8, 8, 8, 8)
        av.setSpacing(8)

        self.arch_canvas = KnowledgeArchitectureCanvas()
        av.addWidget(self.arch_canvas)

        hdr_row = QHBoxLayout()
        hdr_row.addWidget(QLabel("📚 Camadas do Motor & Bibliotecas (.ZIP) Atualmente Reconhecidas:"))
        hdr_row.addStretch()
        if self._on_restore_checkpoint is not None:
            btn_cp = QPushButton("🔖 Restaurar Checkpoint")
            btn_cp.clicked.connect(self._on_restore_checkpoint)
            hdr_row.addWidget(btn_cp)
        av.addLayout(hdr_row)

        self.layers_table = QTableWidget(len(ENGINE_ONTOLOGY_LAYERS), 4)
        self.layers_table.setHorizontalHeaderLabels(["Camada (Motor)", "No Estúdio", "Formato", "Papel Real"])
        self.layers_table.verticalHeader().setVisible(False)
        self.layers_table.setAlternatingRowColors(True)
        self.layers_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.layers_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for r, row_vals in enumerate(ENGINE_ONTOLOGY_LAYERS):
            for c, txt in enumerate(row_vals):
                self.layers_table.setItem(r, c, QTableWidgetItem(txt))
            self.layers_table.setRowHeight(r, 34)
        self.layers_table.setMaximumHeight(235)
        av.addWidget(self.layers_table)

        self.libs_table = QTableWidget(0, 4)
        self.libs_table.setHorizontalHeaderLabels(["Status", "Biblioteca / Família", "Origem", "Agentes / Táxons"])
        self.libs_table.verticalHeader().setVisible(False)
        self.libs_table.setAlternatingRowColors(True)
        self.libs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.libs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.libs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        av.addWidget(self.libs_table, 1)
        sub.addTab(tab_atlas, "📚 Atlas (Dono do Conhecimento)")

        self.sub_tabs = sub
        root.addWidget(sub, 1)

    def show_atlas_subtab(self) -> None:
        self.sub_tabs.setCurrentIndex(2)

    def summary_badge(self) -> str:
        active = [c.axis.title[:4] for c in self._cards.values() if c.btn_toggle.isChecked() and c.slider.value() > 0]
        if not active:
            return ""
        return f"🧪 {len(active)}/6 ({'/'.join(active[:3])}{'…' if len(active) > 3 else ''})"

    def _apply_preset(self, values: dict[str, int]) -> None:
        self._syncing = True
        try:
            for aid, val in values.items():
                if aid in self._cards:
                    card = self._cards[aid]
                    cur = card.export_axis_state()
                    cur["enabled"] = val > 0
                    cur["intensity"] = val
                    if val > 0 and not cur["concepts"]:
                        cur["concepts"] = list(card.axis.concepts[:2])
                    card.import_axis_state(cur)
        finally:
            self._syncing = False
        self._recompute_preview(emit_signal=True)

    def _on_card_changed(self) -> None:
        if not self._syncing:
            self._recompute_preview(emit_signal=True)

    def _on_notes_changed(self) -> None:
        if not self._syncing:
            self.projectNotesChanged.emit(self.notes_edit.toPlainText())

    def export_state(self) -> dict[str, Any]:
        return {
            "axes": {aid: card.export_axis_state() for aid, card in self._cards.items()},
            "notes": self.notes_edit.toPlainText(),
        }

    def import_state(self, state: dict[str, Any]) -> None:
        axes_data = dict(state.get("axes", {}))
        self._syncing = True
        try:
            for aid, card in self._cards.items():
                if aid in axes_data and isinstance(axes_data[aid], dict):
                    card.import_axis_state(axes_data[aid])
            if "notes" in state:
                self.notes_edit.setPlainText(str(state.get("notes", "")))
        finally:
            self._syncing = False
        self._recompute_preview(emit_signal=True)

    def compile_current_directive(self) -> str:
        return compile_epistemic_directive(self.export_state())

    def _recompute_preview(self, emit_signal: bool) -> None:
        directive = self.compile_current_directive()
        self.directive_preview.setPlainText(directive or "(Nenhuma lente epistêmica ativa no momento.)")

        active_ids = {
            aid for aid, card in self._cards.items()
            if card.btn_toggle.isChecked() and card.slider.value() > 0
        }
        self.badge_lbl.setText(f"{len(active_ids)}/6 lentes ativas")
        couplings = evaluate_couplings(active_ids)
        if couplings:
            self.couplings_lbl.setText("\n".join(f"✦ {name}: {desc}" for name, desc in couplings))
        else:
            self.couplings_lbl.setText("Ative 2 ou mais lentes compatíveis para formar acoplamentos emergentes.")

        if emit_signal:
            self.directiveChanged.emit(directive)

    def refresh_atlas(
        self,
        registry: Any,
        active_taxon: Any,
        project_name: str,
        project_path: Path | None,
        checkpoint_count: int,
    ) -> None:
        # Popula tabela de bibliotecas reais do registro
        rows: list[tuple[str, str, str, str]] = []
        loaded_cnt = 0
        total_cnt = 0
        for kingdom in registry.kingdoms():
            for fid, fname, loaded, _cnt, src_zip in registry.families_in_kingdom(kingdom):
                total_cnt += 1
                if loaded:
                    loaded_cnt += 1
                archs = registry.archetypes_in_family(fid)
                rows.append((
                    "● MONTADA" if loaded else "○ DESCARREGADA",
                    fname,
                    "Built-in" if src_zip == "builtin" else f".ZIP: {src_zip}",
                    ", ".join(archs),
                ))

        self.libs_table.setRowCount(len(rows))
        for r, vals in enumerate(rows):
            for c, txt in enumerate(vals):
                item = QTableWidgetItem(txt)
                if c == 0:
                    item.setForeground(QColor("#34D399" if "MONTADA" in txt else "#94A3B8"))
                self.libs_table.setItem(r, c, item)
            self.libs_table.setRowHeight(r, 34)

        active_lenses = [
            (card.axis.title, card.axis.color)
            for card in self._cards.values()
            if card.btn_toggle.isChecked() and card.slider.value() > 0
        ]
        proj_disp = f"{project_name}" + (f" ({project_path.name})" if project_path else " [não salvo]")
        self.arch_canvas.update_graph(
            libs_loaded=loaded_cnt,
            libs_total=total_cnt,
            taxon_name=f"{active_taxon.archetype}",
            taxon_lib=active_taxon.family_name.split("(")[0].strip(),
            active_lenses=active_lenses,
            project_name=proj_disp,
            checkpoints=checkpoint_count,
        )
