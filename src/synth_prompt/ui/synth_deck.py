"""Seletor Zero-Digitação (substitui 'Insira seu problema aqui'), Rack de 8 Knobs Rotativos e Deck de Multi-Listas."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.ui.seed_autocomplete import PROBLEM_AXES

# ============================================================================
# MODOS DE ABUSO DE LISTAS (injeção direta no eixo estruturador)
# ============================================================================
LIST_OUTPUT_MODES: list[tuple[str, str]] = [
    (
        "📋 100% Listas (Zero Prosa)",
        "Retorne EXCLUSIVAMENTE em listas estruturadas com bullets curtos e objetivos; proibido parágrafos longos.",
    ),
    (
        "🔬 Lista 3 Blocos (Quem Resolveu / Ferramentas / Sem Solução)",
        "Retorne EXCLUSIVAMENTE em lista estruturada de 3 blocos: (1) quem já resolveu e abordagem, (2) ferramentas usadas, (3) o que permanece genuinamente sem solução.",
    ),
    (
        "✅ Checklist Binário (Pass/Fail)",
        "Entregue exclusivamente em formato de checklist executável onde cada item tem critério binário Pass/Fail verificável.",
    ),
    (
        "🔢 Passos Numerados Determinísticos",
        "Entregue exclusivamente em lista numerada sequencial com comandos exatos e resultado esperado em cada etapa.",
    ),
    (
        "⚖️ Lista de Trade-offs (Ganho / Custo / Regra)",
        "Organize exclusivamente em lista comparativa de trade-offs: o que ganha, o que paga em troca e regra objetiva de decisão.",
    ),
    (
        "🌳 Árvore Hierárquica de Decisão",
        "Estruture exclusivamente em lista aninhada de diagnóstico/decisão (Se X -> verifique Y -> aplique Z).",
    ),
    (
        "⚡ Lista Pareto 80/20 Priorizada",
        "Entregue exclusivamente uma lista ranqueada contendo apenas os 20% de ações que geram 80% do resultado real.",
    ),
    (
        "🚫 Lista Anti-Padrões (O que NÃO fazer)",
        "Liste explicitamente o que NÃO fazer, armadilhas ocultas e complexidade performática a cortar imediatamente.",
    ),
]

# ============================================================================
# LISTAS DE COMPOSIÇÃO (4 COLUNAS CLICÁVEIS)
# ============================================================================
DOMAIN_LIST: list[str] = [
    "Interface Desktop PyQt6 / UX",
    "Sistema de Prompts / IA",
    "Backend Python / API",
    "Banco de Dados / SQLite-SQL",
    "Build Linux / PyInstaller / .desktop",
    "Automação Bash / Linux Mint",
    "Design System / QSS / CSS",
    "Performance / Memória / Latência",
    "Segurança / Permissões / Clipboard",
    "Arquitetura & Refatoração",
    "Testes Automatizados (Pytest)",
    "Pesquisa & Estratégia de Produto",
]

DELIVERABLE_LISTS: list[str] = [
    "Retornar EXCLUSIVAMENTE em listas",
    "Checklist Pass/Fail verificável",
    "Lista: Quem resolveu + Ferramentas + Lacunas",
    "Lista de Trade-offs sem camuflagem",
    "Lista de Modos de Falha / Edge Cases",
    "Lista de Comandos prontos (copiar/colar)",
    "Lista Premortem (por que pode falhar)",
    "Lista Anti-Roadmap (o que NÃO fazer)",
    "Patch Python atômico + rollback",
    "Diff mínimo cirúrgico + causa raiz",
    "Especificação concreta de Design Tokens",
    "Artefato final pronto sem palestra",
]

HARD_CONSTRAINTS_LIST: list[str] = [
    "Zero prosa solta / zero rodeios",
    "Veredito completo na linha 1 (BLUF)",
    "Zero digitação desnecessária (seleção rápida)",
    "Sem abstrações especulativas / over-engineering",
    "Backup SHA-256 + py_compile + rollback",
    "Contraste WCAG 2.2 AA e hierarquia nítida",
    "Fail-closed em entradas e segredos",
    "Declarar incertezas sem inventar fatos",
    "Seguir diretrizes de design escolhidas",
    "Compatível com Linux Mint / Cinnamon / X11",
    "Consumo mínimo de RAM e 0 Hz em idle",
    "Números e parâmetros exatos (sem adjetivos vagos)",
]


@dataclass(frozen=True)
class KnobSpec:
    key: str
    label: str
    color: str
    default: int
    levels: tuple[str, str, str, str]  # 0-24, 25-49, 50-74, 75-100


KNOB_SPECS: tuple[KnobSpec, ...] = (
    KnobSpec("rigor", "RIGOR", "#38BDF8", 75, ("Livre", "Pragmático", "Cirúrgico", "Paranoico")),
    KnobSpec("listas", "LISTAS", "#10B981", 90, ("Misto", "Bullets", "Aninhado", "100% Lista")),
    KnobSpec("densidade", "DENSIDADE", "#A78BFA", 50, ("BLUF", "Enxuto", "Detalhado", "Exaustivo")),
    KnobSpec("critica", "RED TEAM", "#F43F5E", 65, ("Aliado", "Cético", "Adversarial", "Demolidor")),
    KnobSpec("pragmatismo", "CÓDIGO", "#F59E0B", 85, ("Teoria", "Arq.", "Diff/Código", "Só Artefato")),
    KnobSpec("criatividade", "ORIGEM", "#EC4899", 45, ("Ortodoxo", "Padrão", "Cross-Area", "1º Princíp.")),
    KnobSpec("seguranca", "SEGURANÇA", "#EF4444", 70, ("Básico", "Defensivo", "Hardening", "STRIDE/Max")),
    KnobSpec("profundidade", "ALCANCE", "#22D3EE", 75, ("Resumo", "Técnico", "Edge Cases", "Fronteira")),
)

KNOB_PRESETS: dict[str, tuple[str, dict[str, int]]] = {
    "lists_max": (
        "📋 100% Listas",
        {"rigor": 80, "listas": 100, "densidade": 55, "critica": 70, "pragmatismo": 85, "criatividade": 45, "seguranca": 65, "profundidade": 80},
    ),
    "surgical": (
        "⚡ Cirúrgico",
        {"rigor": 90, "listas": 85, "densidade": 30, "critica": 60, "pragmatismo": 100, "criatividade": 25, "seguranca": 75, "profundidade": 70},
    ),
    "paranoid": (
        "🛡️ Paranoico",
        {"rigor": 100, "listas": 95, "densidade": 85, "critica": 100, "pragmatismo": 85, "criatividade": 35, "seguranca": 100, "profundidade": 95},
    ),
    "research": (
        "🔬 Fronteira",
        {"rigor": 85, "listas": 95, "densidade": 75, "critica": 80, "pragmatismo": 45, "criatividade": 85, "seguranca": 40, "profundidade": 100},
    ),
    "ux_design": (
        "🎨 UX/Design",
        {"rigor": 75, "listas": 90, "densidade": 55, "critica": 70, "pragmatismo": 75, "criatividade": 80, "seguranca": 45, "profundidade": 80},
    ),
    "lazy_fast": (
        "🚀 Lazy Rápido",
        {"rigor": 65, "listas": 90, "densidade": 25, "critica": 45, "pragmatismo": 95, "criatividade": 50, "seguranca": 55, "profundidade": 60},
    ),
}


class SynthRotaryKnob(QWidget):
    """Knob rotativo estilo sintetizador (arraste vertical, scroll do mouse e duplo clique reset)."""

    valueChanged = pyqtSignal(int)

    def __init__(self, spec: KnobSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._value = spec.default
        self._dragging = False
        self._drag_start_y = 0.0
        self._drag_start_val = self._value
        self.setMinimumSize(102, 120)
        self.setMaximumSize(134, 130)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip(
            f"{spec.label}: arraste para cima/baixo ou use a roda do mouse. Duplo clique reseta ({spec.default}%)."
        )

    def value(self) -> int:
        return self._value

    def setValue(self, val: int, emit_signal: bool = True) -> None:
        clamped = max(0, min(100, int(val)))
        if clamped != self._value:
            self._value = clamped
            self.update()
            if emit_signal:
                self.valueChanged.emit(self._value)

    def level_label(self) -> str:
        idx = min(3, self._value // 25)
        return self.spec.levels[idx]

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_start_y = event.position().y()
            self._drag_start_val = self._value
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            delta = self._drag_start_y - event.position().y()
            self.setValue(int(self._drag_start_val + delta * 0.85))
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._dragging = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        self.setValue(self.spec.default)
        event.accept()

    def wheelEvent(self, event) -> None:
        step = 5 if event.angleDelta().y() > 0 else -5
        self.setValue(self._value + step)
        event.accept()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        # Placa escura de contraste para o knob se destacar em qualquer skin
        p.setBrush(QColor("#0F172A"))
        p.setPen(QPen(QColor("#334155"), 1.2))
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 10, 10)

        cx = w / 2.0
        dial_size = min(w - 22, 66)
        cy = 23.0 + dial_size / 2.0
        radius = dial_size / 2.0
        arc_rect = QRectF(cx - radius, cy - radius, dial_size, dial_size)

        # Rótulo superior nítido
        f_title = QFont("DejaVu Sans", 9)
        f_title.setBold(True)
        p.setFont(f_title)
        p.setPen(QColor("#F8FAFC"))
        p.drawText(QRectF(2, 4, w - 4, 17), Qt.AlignmentFlag.AlignCenter, self.spec.label)

        # Trilha de fundo (270 graus)
        p.setPen(QPen(QColor("#334155"), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, 225 * 16, -270 * 16)

        # Arco ativo colorido
        ratio = self._value / 100.0
        accent = QColor(self.spec.color)
        if ratio > 0:
            p.setPen(QPen(accent, 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, 225 * 16, int(-ratio * 270 * 16))

        # Corpo central de alto contraste
        inner_r = radius - 7.5
        p.setBrush(QColor("#1E293B"))
        p.setPen(QPen(QColor("#94A3B8"), 1.4))
        p.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # Ponteiro indicador
        deg = 225.0 - (ratio * 270.0)
        rad = math.radians(deg)
        px = cx + (inner_r - 3.0) * math.cos(rad)
        py = cy - (inner_r - 3.0) * math.sin(rad)
        p.setPen(QPen(accent, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx, cy), QPointF(px, py))

        # Valor percentual bem legível no centro
        f_val = QFont("DejaVu Sans Mono", 10)
        f_val.setBold(True)
        p.setFont(f_val)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(cx - 22, cy - 10, 44, 20), Qt.AlignmentFlag.AlignCenter, f"{self._value}")

        # Nível qualitativo inferior
        f_lvl = QFont("DejaVu Sans", 8)
        f_lvl.setBold(True)
        p.setFont(f_lvl)
        p.setPen(accent)
        p.drawText(QRectF(2, h - 22, w - 4, 18), Qt.AlignmentFlag.AlignCenter, self.level_label())
        p.end()


class SeedSelectorBar(QFrame):
    """Substitui o QLineEdit 'Insira seu problema aqui' por seleção pura em 3 dropdowns + ações rápidas."""

    selectionChanged = pyqtSignal()

    def __init__(
        self,
        on_open_knobs: Callable[[], None],
        on_pull_clipboard: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("seedSelectorBar")
        hl = QHBoxLayout(self)
        hl.setContentsMargins(4, 2, 4, 2)
        hl.setSpacing(6)

        lbl = QLabel("🎯 Eixo:")
        lbl.setStyleSheet("font-weight: 800;")
        hl.addWidget(lbl)

        self.cat_combo = QComboBox()
        self.cat_combo.setMinimumWidth(165)
        for cat_name in PROBLEM_AXES:
            self.cat_combo.addItem(cat_name, cat_name)
        self.cat_combo.addItem("Sem objetivo adicional", "")
        self.cat_combo.currentIndexChanged.connect(self._populate_problems)
        hl.addWidget(self.cat_combo)

        self.problem_combo = QComboBox()
        self.problem_combo.setMinimumWidth(260)
        self.problem_combo.currentIndexChanged.connect(lambda _i: self.selectionChanged.emit())
        hl.addWidget(self.problem_combo, 2)

        self.list_mode_combo = QComboBox()
        self.list_mode_combo.setMinimumWidth(200)
        self.list_mode_combo.setToolTip("Formato de lista forçado na resposta")
        for label, instruction in LIST_OUTPUT_MODES:
            self.list_mode_combo.addItem(label, instruction)
        self.list_mode_combo.addItem("Conforme persona", "")
        self.list_mode_combo.currentIndexChanged.connect(lambda _i: self.selectionChanged.emit())
        hl.addWidget(self.list_mode_combo, 1)

        btn_knobs = QPushButton("🎛️ Knobs & Listas")
        btn_knobs.setToolTip("Abrir rack de 8 Knobs e 4 Multi-Listas")
        btn_knobs.clicked.connect(on_open_knobs)
        hl.addWidget(btn_knobs)

        btn_clip = QPushButton("📋 Clipboard")
        btn_clip.setToolTip("Usar texto copiado do clipboard como contexto sem digitar")
        btn_clip.clicked.connect(on_pull_clipboard)
        hl.addWidget(btn_clip)

        self._populate_problems()

    def _populate_problems(self) -> None:
        cat = str(self.cat_combo.currentData() or "")
        entries = PROBLEM_AXES.get(cat, [])
        self.problem_combo.blockSignals(True)
        self.problem_combo.clear()
        for short_label, full_text in entries:
            self.problem_combo.addItem(short_label, full_text)
        self.problem_combo.blockSignals(False)
        self.selectionChanged.emit()

    def current_problem_text(self) -> str:
        return str(self.problem_combo.currentData() or "")

    def current_list_instruction(self) -> str:
        return str(self.list_mode_combo.currentData() or "")


class KnobsAndListsTab(QWidget):
    """Aba principal tátil: Rack de 8 Knobs Rotativos + 4 Multi-Listas clicáveis (abuso de listas)."""

    def __init__(
        self,
        studio: QWidget,
        selector_bar: SeedSelectorBar | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("always_visible", True)
        self.studio = studio
        self.selector_bar = selector_bar
        self._clipboard_ctx: str = ""
        self._taxon_directive: str = ""
        self._epistemic_directive: str = ""
        self._syncing = True
        self.knobs: dict[str, SynthRotaryKnob] = {}

        try:
            self._build_ui()
        finally:
            self._syncing = False
        if self.selector_bar is not None:
            self.selector_bar.selectionChanged.connect(self._on_top_selector_changed)
        self.synthesize_to_seed(auto_copy=False)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- RACK DE 8 KNOBS + PRESETS ---
        rack_frame = QFrame()
        rack_frame.setObjectName("skinBar")
        rv = QVBoxLayout(rack_frame)
        rv.setContentsMargins(10, 6, 10, 6)
        rv.setSpacing(6)

        preset_row = QHBoxLayout()
        title = QLabel("🎛️ RACK DE KNOBS SYNTH (arraste ou scroll — zero digitação):")
        title.setStyleSheet("font-weight: 800;")
        preset_row.addWidget(title)
        preset_row.addStretch()
        for pid, (label, values) in KNOB_PRESETS.items():
            btn = QPushButton(label)
            btn.clicked.connect(lambda _=False, vals=values: self.apply_knob_values(vals))
            preset_row.addWidget(btn)
        rv.addLayout(preset_row)

        knobs_row = QHBoxLayout()
        knobs_row.setSpacing(4)
        for spec in KNOB_SPECS:
            knob = SynthRotaryKnob(spec)
            knob.valueChanged.connect(lambda _v: self.synthesize_to_seed())
            self.knobs[spec.key] = knob
            knobs_row.addWidget(knob)
        rv.addLayout(knobs_row)
        root.addWidget(rack_frame)

        # --- 4 COLUNAS DE LISTAS CLICÁVEIS (ABUSO DE LISTAS) ---
        lists_grid = QGridLayout()
        lists_grid.setSpacing(8)

        self.list_problems = self._make_list_box(
            lists_grid, 0, "1. 🎯 Eixo / Problema (1 clique)", multi=False
        )
        for cat, entries in PROBLEM_AXES.items():
            for short_lbl, full_txt in entries:
                it = QListWidgetItem(f"[{cat.split()[0]}] {short_lbl}")
                it.setData(Qt.ItemDataRole.UserRole, full_txt)
                it.setToolTip(full_txt)
                self.list_problems.addItem(it)
        if self.list_problems.count() > 0:
            self.list_problems.setCurrentRow(0)

        self.list_domains = self._make_list_box(
            lists_grid, 1, "2. 🧩 Domínios / Alvos (multi-clique)", multi=True
        )
        for d in DOMAIN_LIST:
            self.list_domains.addItem(d)
        self.list_domains.item(0).setSelected(True)

        self.list_deliverables = self._make_list_box(
            lists_grid, 2, "3. 📋 Formatos de Lista & Entregáveis", multi=True
        )
        for d in DELIVERABLE_LISTS:
            self.list_deliverables.addItem(d)
        self.list_deliverables.item(0).setSelected(True)
        self.list_deliverables.item(1).setSelected(True)

        self.list_constraints = self._make_list_box(
            lists_grid, 3, "4. 🚫 Restrições & Regras Duras", multi=True
        )
        for c in HARD_CONSTRAINTS_LIST:
            self.list_constraints.addItem(c)
        self.list_constraints.item(0).setSelected(True)
        self.list_constraints.item(1).setSelected(True)

        root.addLayout(lists_grid, 1)

        # --- RODAPÉ: PRÉVIA SINTETIZADA (SOMENTE LEITURA) + AÇÕES ---
        foot = QFrame()
        foot.setObjectName("skinBar")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(10, 6, 10, 6)
        fl.setSpacing(8)

        self.preview_lbl = QLabel("")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #F8FAFC;")
        fl.addWidget(self.preview_lbl, 1)

        btn_clip = QPushButton("📋 +Clipboard")
        btn_clip.clicked.connect(self.pull_clipboard_context)
        btn_clear_clip = QPushButton("✖ Limpar Clip")
        btn_clear_clip.clicked.connect(self.clear_clipboard_context)
        btn_reset = QPushButton("↺ Reset Listas")
        btn_reset.clicked.connect(self._reset_lists)
        fl.addWidget(btn_clip)
        fl.addWidget(btn_clear_clip)
        fl.addWidget(btn_reset)
        root.addWidget(foot)

    def _make_list_box(
        self, grid: QGridLayout, col: int, title: str, multi: bool
    ) -> QListWidget:
        box = QWidget()
        vl = QVBoxLayout(box)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(4)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: 800;")
        lw = QListWidget()
        lw.setAlternatingRowColors(True)
        if multi:
            lw.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
            lw.itemSelectionChanged.connect(lambda: self.synthesize_to_seed())
        else:
            lw.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            lw.currentItemChanged.connect(lambda _c, _p: self.synthesize_to_seed())
        vl.addWidget(lbl)
        vl.addWidget(lw, 1)
        grid.addWidget(box, 0, col)
        return lw

    def _on_top_selector_changed(self) -> None:
        if self._syncing or self.selector_bar is None:
            return
        target = self.selector_bar.current_problem_text()
        self._syncing = True
        try:
            self.list_problems.setCurrentRow(-1)
            for i in range(self.list_problems.count()):
                it = self.list_problems.item(i)
                if it.data(Qt.ItemDataRole.UserRole) == target:
                    self.list_problems.setCurrentRow(i)
                    break
        finally:
            self._syncing = False
        self.synthesize_to_seed()

    def apply_knob_values(self, values: dict[str, int]) -> None:
        self._syncing = True
        try:
            for k, val in values.items():
                if k in self.knobs:
                    self.knobs[k].setValue(val, emit_signal=False)
        finally:
            self._syncing = False
        self.synthesize_to_seed()

    def set_taxon_context(self, directive: str, knob_values: dict[str, int]) -> None:
        self._taxon_directive = directive.strip()
        self.apply_knob_values({**{s.key: s.default for s in KNOB_SPECS}, **knob_values})

    def set_epistemic_context(self, directive: str) -> None:
        self._epistemic_directive = directive.strip()
        self.synthesize_to_seed(auto_copy=False)

    def export_state(self) -> dict:
        sel = self.selector_bar
        return {
            "knobs": {k: w.value() for k, w in self.knobs.items()},
            "problem_row": self.list_problems.currentRow(),
            "domains": [it.text() for it in self.list_domains.selectedItems()],
            "deliverables": [it.text() for it in self.list_deliverables.selectedItems()],
            "constraints": [it.text() for it in self.list_constraints.selectedItems()],
            "clipboard_ctx": self._clipboard_ctx,
            "taxon_directive": self._taxon_directive,
            "epistemic_directive": self._epistemic_directive,
            "selector": {
                "cat_idx": sel.cat_combo.currentIndex() if sel is not None else 0,
                "problem_idx": sel.problem_combo.currentIndex() if sel is not None else 0,
                "list_mode_idx": sel.list_mode_combo.currentIndex() if sel is not None else 0,
            },
        }

    def import_state(self, state: dict) -> None:
        self._syncing = True
        try:
            knobs = dict(state.get("knobs", {}))
            for k, val in knobs.items():
                if k in self.knobs:
                    self.knobs[k].setValue(int(val), emit_signal=False)

            sel_data = dict(state.get("selector", {}))
            if self.selector_bar is not None and sel_data:
                ci = int(sel_data.get("cat_idx", 0))
                if 0 <= ci < self.selector_bar.cat_combo.count():
                    self.selector_bar.cat_combo.blockSignals(True)
                    self.selector_bar.cat_combo.setCurrentIndex(ci)
                    self.selector_bar.cat_combo.blockSignals(False)
                    self.selector_bar._populate_problems()
                pi = int(sel_data.get("problem_idx", 0))
                if 0 <= pi < self.selector_bar.problem_combo.count():
                    self.selector_bar.problem_combo.blockSignals(True)
                    self.selector_bar.problem_combo.setCurrentIndex(pi)
                    self.selector_bar.problem_combo.blockSignals(False)
                li = int(sel_data.get("list_mode_idx", 0))
                if 0 <= li < self.selector_bar.list_mode_combo.count():
                    self.selector_bar.list_mode_combo.blockSignals(True)
                    self.selector_bar.list_mode_combo.setCurrentIndex(li)
                    self.selector_bar.list_mode_combo.blockSignals(False)

            pr = int(state.get("problem_row", self.list_problems.currentRow()))
            if -1 <= pr < self.list_problems.count():
                self.list_problems.setCurrentRow(pr)

            for lw, key in (
                (self.list_domains, "domains"),
                (self.list_deliverables, "deliverables"),
                (self.list_constraints, "constraints"),
            ):
                if key in state:
                    targets = {str(x) for x in state.get(key, [])}
                    lw.clearSelection()
                    for i in range(lw.count()):
                        it = lw.item(i)
                        if it.text() in targets:
                            it.setSelected(True)

            self._clipboard_ctx = str(state.get("clipboard_ctx", ""))
            if "taxon_directive" in state:
                self._taxon_directive = str(state.get("taxon_directive", ""))
            if "epistemic_directive" in state:
                self._epistemic_directive = str(state.get("epistemic_directive", ""))
        finally:
            self._syncing = False
        self.synthesize_to_seed(auto_copy=False)

    def apply_mode_patch(self, mode_id: str) -> None:
        if mode_id == "ultra_paranoid":
            self.apply_knob_values(KNOB_PRESETS["paranoid"][1])
        else:
            self.apply_knob_values(KNOB_PRESETS["lazy_fast"][1])

    def pull_clipboard_context(self) -> None:
        cb = QApplication.clipboard()
        if cb is None:
            return
        raw = " ".join(cb.text().split())
        if not raw:
            return
        self._clipboard_ctx = raw[:360] + ("…" if len(raw) > 360 else "")
        self.synthesize_to_seed()

    def clear_clipboard_context(self) -> None:
        self._clipboard_ctx = ""
        self.synthesize_to_seed()

    def _reset_lists(self) -> None:
        self._syncing = True
        try:
            self.list_domains.clearSelection()
            self.list_deliverables.clearSelection()
            self.list_constraints.clearSelection()
            self.list_domains.item(0).setSelected(True)
            self.list_deliverables.item(0).setSelected(True)
            self.list_constraints.item(0).setSelected(True)
            self._clipboard_ctx = ""
        finally:
            self._syncing = False
        self.synthesize_to_seed()

    def build_synthesized_seed(self) -> str:
        cur_prob = self.list_problems.currentItem()
        problem_txt = (
            str(cur_prob.data(Qt.ItemDataRole.UserRole))
            if cur_prob is not None
            else (self.selector_bar.current_problem_text() if self.selector_bar else "")
        )
        list_mode = self.selector_bar.current_list_instruction() if self.selector_bar else ""

        domains = [it.text() for it in self.list_domains.selectedItems()]
        deliverables = [it.text() for it in self.list_deliverables.selectedItems()]
        constraints = [it.text() for it in self.list_constraints.selectedItems()]

        knobs_summary = ", ".join(
            f"{k.spec.label}={k.value()}%({k.level_label()})"
            for k in self.knobs.values()
        )

        parts: list[str] = []
        if self._taxon_directive:
            parts.append(self._taxon_directive)
        if self._epistemic_directive:
            parts.append(self._epistemic_directive)
        if problem_txt:
            parts.append(problem_txt)
        if list_mode:
            parts.append(list_mode)
        if domains:
            parts.append("DOMÍNIOS: " + "; ".join(domains))
        if deliverables:
            parts.append("ENTREGÁVEIS EM LISTA: " + "; ".join(deliverables))
        if constraints:
            parts.append("REGRAS DURAS: " + "; ".join(constraints))
        parts.append(f"KNOBS[{knobs_summary}]")
        if self._clipboard_ctx:
            parts.append(f"CONTEXTO CLIPBOARD: {self._clipboard_ctx}")
        return " | ".join(parts)

    def synthesize_to_seed(self, auto_copy: bool | None = None) -> None:
        if self._syncing:
            return
        self.studio._persona_knobs = tuple((key, knob.value()) for key, knob in self.knobs.items())
        text = self.build_synthesized_seed()
        self.preview_lbl.setText(f"🎛️ Sintetizado: {text}")

        seed_input = getattr(self.studio, "seed_input", None)
        if isinstance(seed_input, QLineEdit):
            seed_input.blockSignals(True)
            seed_input.setText(text)
            seed_input.blockSignals(False)

        if hasattr(self.studio, "recompile_prompt"):
            if auto_copy is None:
                auto_copy = bool(
                    hasattr(self.studio, "auto_copy_chk")
                    and self.studio.auto_copy_chk.isChecked()
                )
            self.studio.recompile_prompt(auto_copy=auto_copy)


def _find_layout_containing(layout: QLayout | None, target: QWidget) -> QLayout | None:
    if layout is None:
        return None
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item is None:
            continue
        if item.widget() is target:
            return layout
        sub = _find_layout_containing(item.layout(), target)
        if sub is not None:
            return sub
        w = item.widget()
        if w is not None and w.layout() is not None:
            sub_w = _find_layout_containing(w.layout(), target)
            if sub_w is not None:
                return sub_w
    return None


def replace_seed_input_with_selector(
    studio: QWidget,
    on_open_knobs: Callable[[], None],
    on_pull_clipboard: Callable[[], None],
) -> SeedSelectorBar | None:
    """Remove visualmente 'Insira seu problema aqui' e coloca a barra de seleção pura no lugar."""
    seed_input = getattr(studio, "seed_input", None)
    if not isinstance(seed_input, QLineEdit):
        return None

    # Limpa placeholder e esconde o campo digitável (mantém em memória p/ compatibilidade total)
    seed_input.setPlaceholderText("")
    seed_input.setVisible(False)
    seed_input.hide()

    # Atualiza qualquer QLabel residual que mencione "Insira seu problema"
    for lbl in studio.findChildren(QLabel):
        if "insira seu problema" in lbl.text().lower():
            lbl.setText("🎯 Selecione o eixo:")

    selector = SeedSelectorBar(
        on_open_knobs=on_open_knobs,
        on_pull_clipboard=on_pull_clipboard,
        parent=seed_input.parentWidget() or studio,
    )
    host_layout = _find_layout_containing(studio.layout(), seed_input)
    if host_layout is not None:
        host_layout.replaceWidget(seed_input, selector)
    return selector
