"""Seletor Zero-Digitação (substitui 'Insira seu problema aqui'), Rack de 8 Knobs Rotativos e Deck de Multi-Listas."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient, QLinearGradient, QBrush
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
    QPlainTextEdit,
    QToolButton,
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
        self.setMinimumSize(78, 108)
        self.setMaximumHeight(118)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(spec.label)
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

    def apply_tokens(self, tokens: dict) -> None:
        self._rack_tokens = dict(tokens)
        self.update()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_Left):
            self.setValue(self.value() + (1 if key in (Qt.Key.Key_Up, Qt.Key.Key_Right) else -1))
            event.accept()
        elif key in (Qt.Key.Key_Home, Qt.Key.Key_End):
            self.setValue(0 if key == Qt.Key.Key_Home else 100)
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = getattr(self, "_rack_tokens", {})
        light = bool(t.get("is_light", False))
        toon = t.get("id") == "poiesis"
        fg = QColor(t.get("text", "#e4e8e5"))
        muted = QColor(t.get("muted", "#a5b1b3"))
        accent = QColor(self.spec.color)
        # Preserve channel identity, but keep the accent legible on paper.
        if light:
            accent = accent.darker(185)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h * .48
        r = max(8., min((w - 16.) / 2., (h - 48.) / 2., 35.))
        rect = QRectF(cx-r, cy-r, 2*r, 2*r)
        ratio = self.value()/100.
        def point(rad, a):
            ang = math.radians(a)
            return QPointF(cx+rad*math.cos(ang), cy-rad*math.sin(ang))
        def ring(rad, fill, edge=None, width=1.):
            p.setBrush(QBrush(fill))
            p.setPen(QPen(edge, width) if edge is not None else Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), rad, rad)
        # Fixed 270-degree scale, thin track and luminous active segment.
        track = QColor("#bcb7ad" if light else "#3c464a")
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(track, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawArc(rect, 225*16, -270*16)
        if ratio:
            if not light:
                glow = QColor(accent); glow.setAlpha(32)
                p.setPen(QPen(glow, 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                p.drawArc(rect, 225*16, int(-270*16*ratio))
            p.setPen(QPen(accent, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(rect, 225*16, int(-270*16*ratio))
        for i in range(11):
            a = 225 - 27*i
            p.setPen(QPen(muted, 1.2 if i % 5 == 0 else .7))
            p.drawLine(point(r+3,a), point(r+(6 if i%5==0 else 4.5),a))
        # Matte instrument cap: separate seat, bevel, face, center.
        cap = r*.77
        shade = QColor(0,0,0,70 if light else 135)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(shade)
        p.drawEllipse(QPointF(cx+1.7,cy+2.8), cap+1.2,cap+1.2)
        bevel = QLinearGradient(cx-cap,cy-cap,cx+cap,cy+cap)
        for pos,color in ((0,"#8e8c84" if light else "#697177"),(.32,"#66645e" if light else "#42494e"),(.65,"#242421" if light else "#171b1e"),(1,"#4f4e49" if light else "#30383c")):
            bevel.setColorAt(pos,QColor(color))
        ring(cap,bevel,QColor("#343532" if light else "#0e1113"),1.)
        face = QRadialGradient(QPointF(cx-cap*.25,cy-cap*.32),cap*1.55)
        face.setColorAt(0,QColor("#62625d" if light else "#444a50"))
        if toon:
            face.setColorAt(.49,QColor("#3b444d")); face.setColorAt(.51,QColor("#2c323a"))
        face.setColorAt(1,QColor("#252523" if light else "#1b2024"))
        ring(cap*.87,face,QColor("#343635" if light else "#15191b"),1.)
        ring(cap*.63,QColor("#2c2e2c" if light else "#252b30"),QColor("#555b5e"),.7)
        a = 225-270*ratio
        p.setPen(QPen(QColor("#101213"),4.,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawLine(point(cap*.72,a),point(cap*.91,a))
        p.setPen(QPen(QColor("#f4f1e8"),2.,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawLine(point(cap*.72,a),point(cap*.91,a))
        font = QFont("DejaVu Sans Mono", 10); font.setBold(True)
        p.setFont(font); p.setPen(QColor("#f5f2e9"))
        p.drawText(QRectF(cx-cap,cy-10,cap*2,20),Qt.AlignmentFlag.AlignCenter,str(self.value()))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(accent,1.))
            p.drawEllipse(QPointF(cx,cy),r+7,r+7)
        font = QFont("DejaVu Sans", 8); font.setBold(True); p.setFont(font); p.setPen(fg)
        label = p.fontMetrics().elidedText(self.spec.label,Qt.TextElideMode.ElideRight,max(1,w-4))
        p.drawText(QRectF(2,1,w-4,17),Qt.AlignmentFlag.AlignCenter,label)
        font.setBold(False); p.setFont(font); p.setPen(accent)
        label = p.fontMetrics().elidedText(self.level_label(),Qt.TextElideMode.ElideRight,max(1,w-4))
        p.drawText(QRectF(2,h-19,w-4,17),Qt.AlignmentFlag.AlignCenter,label)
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
    """Rack de operadores, tarefa explícita e listas."""
    intentChanged = pyqtSignal()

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
        self.setObjectName("modularRack")
        self._rack_modules = []
        rack_frame = QFrame()
        rack_frame.setObjectName("modularDrive")
        rv = QVBoxLayout(rack_frame)
        rv.setContentsMargins(10, 7, 10, 7)
        rv.setSpacing(4)
        preset_row = QHBoxLayout()
        title = QLabel("DRIVE  /  08 OPERADORES")
        title.setObjectName("rackHeading")
        preset_row.addWidget(title)
        preset_row.addStretch()
        preset = QComboBox()
        preset.setToolTip("Escolha um preset e clique Aplicar. Não altera os valores até confirmar.")
        preset.addItem("Preset de operação…", "")
        for pid, (label, values) in KNOB_PRESETS.items():
            preset.addItem(label, pid)
        apply = QPushButton("Aplicar")
        apply.setEnabled(False)
        preset.currentIndexChanged.connect(lambda: apply.setEnabled(bool(preset.currentData())))
        def apply_preset():
            pid = preset.currentData()
            if pid in KNOB_PRESETS:
                self.apply_knob_values(KNOB_PRESETS[pid][1])
                preset.setCurrentIndex(0)
        apply.clicked.connect(apply_preset)
        preset_row.addWidget(preset)
        preset_row.addWidget(apply)
        rv.addLayout(preset_row)
        knobs_row = QHBoxLayout()
        knobs_row.setSpacing(3)
        for spec in KNOB_SPECS:
            knob = SynthRotaryKnob(spec)
            knob.valueChanged.connect(lambda _v: self.synthesize_to_seed())
            self.knobs[spec.key] = knob
            knobs_row.addWidget(knob, 1)
        rv.addLayout(knobs_row)
        root.addWidget(rack_frame)

        intent_head = QHBoxLayout()
        intent_title = QLabel("TAREFA / INTENT")
        intent_title.setObjectName("rackHeading")
        intent_head.addWidget(intent_title)
        intent_head.addStretch()
        self.intent_count = QLabel("0 caracteres")
        intent_head.addWidget(self.intent_count)
        paste_task = QPushButton("Colar tarefa")
        paste_task.setToolTip("Substituir a tarefa pelo texto do clipboard, sem truncamento.")
        intent_head.addWidget(paste_task)
        root.addLayout(intent_head)
        self.intent_edit = QPlainTextEdit()
        self.intent_edit.setPlaceholderText('Ex.: Crie hello.py que imprima "Hello, World!". Cole ou digite a tarefa aqui.')
        self.intent_edit.setMaximumHeight(90)
        self.intent_edit.setMinimumHeight(54)
        self.intent_edit.setAccessibleName("Tarefa explícita do operador")
        self.intent_edit.textChanged.connect(self._on_intent_changed)
        paste_task.clicked.connect(lambda: self.intent_edit.setPlainText(QApplication.clipboard().text()))
        root.addWidget(self.intent_edit)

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

        foot = QFrame()
        foot.setObjectName("modularFoot")
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(8, 5, 8, 5)
        fv.setSpacing(4)
        fl = QHBoxLayout()
        self._seed_summary = QLabel("Síntese")
        self._seed_summary.setObjectName("rackSummary")
        fl.addWidget(self._seed_summary, 1)
        preview_toggle = QToolButton()
        preview_toggle.setText("Prévia")
        preview_toggle.setCheckable(True)
        preview_toggle.setToolTip("Mostrar ou ocultar a síntese integral. O prompt final permanece na aba Saída.")
        fl.addWidget(preview_toggle)
        btn_clip = QPushButton("+ Contexto")
        btn_clip.setToolTip("Contexto auxiliar legado (até 360 caracteres). Para a tarefa integral, use TAREFA / INTENT.")
        btn_clip.clicked.connect(self.pull_clipboard_context)
        btn_clear_clip = QPushButton("Limpar contexto")
        btn_clear_clip.clicked.connect(self.clear_clipboard_context)
        btn_reset = QPushButton("Reset listas")
        btn_reset.clicked.connect(self._reset_lists)
        for btn in (btn_clip, btn_clear_clip, btn_reset):
            fl.addWidget(btn)
        fv.addLayout(fl)
        self.preview_lbl = QPlainTextEdit()
        self.preview_lbl.setReadOnly(True)
        self.preview_lbl.setMaximumHeight(116)
        self.preview_lbl.setObjectName("rackPreview")
        self.preview_lbl.hide()
        preview_toggle.toggled.connect(self.preview_lbl.setVisible)
        fv.addWidget(self.preview_lbl)
        root.addWidget(foot)
        self.apply_skin_tokens({})

    def _make_list_box(
        self, grid: QGridLayout, col: int, title: str, multi: bool
    ) -> QListWidget:
        names = ("Objetivo", "Domínios", "Entregáveis", "Restrições")
        box = QFrame()
        box.setObjectName("rackModule")
        vl = QVBoxLayout(box)
        vl.setContentsMargins(7, 7, 7, 6)
        vl.setSpacing(5)
        head = QHBoxLayout()
        lbl = QLabel(f"0{col+1}  /  {names[col].upper()}")
        lbl.setObjectName("rackModuleHeading")
        lbl.setToolTip(title)
        count = QLabel("00")
        count.setObjectName("rackCount")
        count.setToolTip("Total de itens selecionados, inclusive os ocultos por filtro")
        head.addWidget(lbl, 1)
        head.addWidget(count)
        vl.addLayout(head)
        lw = QListWidget()
        lw.setObjectName("rackList")
        lw.setMinimumWidth(0)
        lw.setWordWrap(True)
        lw.setTextElideMode(Qt.TextElideMode.ElideNone)
        lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lw.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        lw.setAlternatingRowColors(False)
        lw.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection if multi else QAbstractItemView.SelectionMode.SingleSelection)
        if multi:
            lw.itemSelectionChanged.connect(lambda: self.synthesize_to_seed())
        else:
            lw.currentItemChanged.connect(lambda _c, _p: self.synthesize_to_seed())
        def refresh_count():
            count.setText(f"{len(lw.selectedItems()):02d}")
        lw.itemSelectionChanged.connect(refresh_count)
        if col == 0:
            search = QLineEdit()
            search.setPlaceholderText("Filtrar objetivos…")
            search.setClearButtonEnabled(True)
            search.setToolTip("Filtra a exibição sem apagar a seleção.")
            def filter_rows(text):
                needle = text.casefold().strip()
                for i in range(lw.count()):
                    item = lw.item(i)
                    item.setHidden(bool(needle and needle not in item.text().casefold() and needle not in str(item.data(Qt.ItemDataRole.UserRole) or "").casefold()))
            search.textChanged.connect(filter_rows)
            vl.addWidget(search)
        vl.addWidget(lw, 1)
        grid.addWidget(box, 0, col)
        grid.setColumnStretch(col, 1)
        self._rack_modules.append((box, lbl, count, lw))
        return lw

    def apply_skin_tokens(self, tokens: dict) -> None:
        # Local styles: only the modular rack, never the entire application.
        t = dict(tokens)
        light = bool(t.get("is_light", False))
        toon = t.get("id") == "poiesis"
        fg = t.get("text", "#e6e9e7")
        muted = t.get("muted", "#aeb9ba")
        border = "#c8c2b7" if light else "#394346"
        base = "#e8e4db" if light else "#202629"
        inset = "#f5f1e7" if light else "#171c1f"
        accents = ("#45627f", "#34705d", "#835d25", "#923b58") if light else ("#91aee0", "#78c9ac", "#e4b878", "#d69bbf")
        surfaces = ("#e2e7ea", "#e0e8df", "#eee5d5", "#eee0e5") if light else (("#263a51", "#25433d", "#45382a", "#493044") if toon else ("#253039", "#23332f", "#342e25", "#352b35"))
        self.setStyleSheet(f"""
            QFrame#modularDrive, QFrame#modularFoot {{ background:{base}; border:1px solid {border}; border-radius:5px; }}
            QLabel#rackHeading {{ color:{fg}; font-size:11px; font-weight:700; }}
            QLabel#rackSummary {{ color:{muted}; font-family:DejaVu Sans Mono; font-size:11px; }}
            QPlainTextEdit#rackPreview {{ background:{inset}; color:{fg}; border:1px solid {border}; font-family:DejaVu Sans Mono; font-size:11px; }}
        """)
        for knob in self.knobs.values():
            knob.apply_tokens(t)
        for (box, lbl, count, lw), accent, surface in zip(self._rack_modules, accents, surfaces):
            selected = "#d0d8d1" if light else "#3c4a4a"
            # Make selection explicit via a rail plus distinct surface, not color alone.
            box.setStyleSheet(f"""
                QFrame#rackModule {{ background:{surface}; border:1px solid {border}; border-radius:5px; }}
                QLabel#rackModuleHeading {{ color:{accent}; font-weight:700; font-size:11px; }}
                QLabel#rackCount {{ color:{fg}; background:{inset}; padding:2px 5px; border-radius:3px; font-family:DejaVu Sans Mono; }}
                QListWidget#rackList {{ background:{inset}; color:{fg}; border:none; border-radius:3px; outline:0; }}
                QListWidget#rackList::item {{ color:{fg}; padding:5px 5px 5px 7px; border-left:3px solid transparent; }}
                QListWidget#rackList::item:hover {{ background:{surface}; }}
                QListWidget#rackList::item:selected {{ background:{selected}; color:{fg}; border-left:3px solid {accent}; font-weight:600; }}
                QListWidget#rackList::item:focus {{ border-bottom:1px solid {accent}; }}
                QLineEdit {{ background:{inset}; color:{fg}; border:1px solid {border}; padding:4px; }}
            """)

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
            "operator_intent": self.intent_edit.toPlainText(),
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
            self.intent_edit.setPlainText(str(state.get("operator_intent", "")))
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

    def _on_intent_changed(self) -> None:
        self.intent_count.setText(f"{len(self.intent_edit.toPlainText())} caracteres")
        if not self._syncing:
            self.synthesize_to_seed(auto_copy=False)
            self.intentChanged.emit()

    def clear_intent_silently(self) -> None:
        self.intent_edit.blockSignals(True)
        try:
            self.intent_edit.clear()
            self.intent_count.setText("0 caracteres")
            self.studio._operator_intent = ""
        finally:
            self.intent_edit.blockSignals(False)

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
        self.studio._operator_intent = self.intent_edit.toPlainText()
        self.studio._persona_knobs = tuple((key, knob.value()) for key, knob in self.knobs.items())
        text = self.build_synthesized_seed()
        if self.preview_lbl.toPlainText() != text:
            self.preview_lbl.setPlainText(text)
        self._seed_summary.setText(f"Síntese · {len(text.split())} palavras")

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
