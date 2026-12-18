#!/usr/bin/env python3
"""
SYNTH-PROMPT // Meta-Prompt Engineering Studio
Interface modular: Atuação por Categoria, Equipes (Multi-Agente), Auditoria Pesada e Gerador de Exemplos.
"""

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QPoint, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSlider,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.config import DATA_DIR, LIBRARY_FILE, UI_DIR
from synth_prompt.core.engine import (
    TEAM_MODES,
    PromptConfig,
    compile_prompt,
    estimate_stats,
    generate_example_prompt,
    load_registry,
)
from synth_prompt.core.audit_store import open_db, sync_library_snapshot
from synth_prompt.core.storage import load_presets, save_presets
from synth_prompt.system.clipboard import copy_text
from synth_prompt.ui.knob import RotaryKnob
from synth_prompt.ui.output_preferences import xclip_enabled
from dataclasses import replace as replace_config

LEGACY_LIBRARY_PATH = Path.home() / ".synth_prompt_library.json"
COPY_BTN_LABEL = "⚡ COPIAR PROMPT  (Ctrl+Enter)"


class SynthPromptWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SYNTH-PROMPT // Meta-Prompt Studio")
        self.resize(1440, 880)
        self.setMinimumSize(1120, 720)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._drag_pos: QPoint | None = None
        self._anim_phase = 0.0
        self._bg_alpha = 244
        self._loading = False
        self._startup_warning = ""
        self._rng = random.Random()

        self.registry = self._load_safe_registry()
        self.library: list[dict[str, Any]] = load_presets(
            path=LIBRARY_FILE,
            defaults=self.registry.get("default_presets", []),
            legacy_path=LEGACY_LIBRARY_PATH,
        )
        self._audit_db_path = LIBRARY_FILE.with_suffix(".db")
        try:
            _conn = open_db(self._audit_db_path)
            try:
                sync_library_snapshot(_conn, self.library, source="library", actor="startup", reason="init sync")
            finally:
                _conn.close()
        except Exception as exc:
            msg = f"Aviso: audit_db indisponível ({exc})."
            self._startup_warning = f"{self._startup_warning} | {msg}" if self._startup_warning else msg

        self.agent_order: list[str] = [
            a["id"] for a in self.registry.get("agents", []) if a.get("default", False)
        ]
        self.custom_roles: list[tuple[str, str]] = []
        self._active_category_filter = "all"
        self._last_example_meta: dict[str, Any] | None = None
        self._last_example_cfg: PromptConfig | None = None

        self.agent_buttons: dict[str, QPushButton] = {}
        self.category_buttons: dict[str, QPushButton] = {}
        self.phrase_buttons: dict[str, QPushButton] = {}
        self.extra_buttons: dict[str, QPushButton] = {}
        self.audit_phase_checks: dict[str, QCheckBox] = {}
        self.audit_rule_checks: dict[str, QCheckBox] = {}
        self._agent_meta_by_id: dict[str, dict[str, Any]] = {
            a["id"]: a for a in self.registry.get("agents", [])
        }
        self._impl_keys: list[str] = list(self.registry.get("implementation_types", {}).keys())

        self._build_ui()
        self._load_stylesheet()
        self._setup_shortcuts()
        self._refresh_library_list()
        self._refresh_sidebar_examples()
        self._refresh_team_pipeline_list()
        self._apply_category_filter("all")
        self._generate_new_example(use_current_seed=False)
        self.recompile_prompt(auto_copy=False)

        if self._startup_warning:
            self.status_lbl.setText(self._startup_warning)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_animation)
        self._timer.start(36)

    def _load_safe_registry(self) -> dict[str, Any]:
        try:
            return load_registry()
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            self._startup_warning = f"Aviso: override registry.json ignorado ({exc})."
            return load_registry(override_path=Path("/nonexistent/synth_override.json"))

    def _load_stylesheet(self) -> None:
        qss_path = UI_DIR / "styles.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _setup_shortcuts(self) -> None:
        for seq in ("Ctrl+Return", "Ctrl+Enter"):
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(self.copy_prompt)

    def _tick_animation(self) -> None:
        if not self.isVisible() or not self.isActiveWindow():
            return
        self._anim_phase = (self._anim_phase + 0.035) % (2 * math.pi)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)

        audit_on = hasattr(self, "audit_master_chk") and self.audit_master_chk.isChecked()
        a = self._bg_alpha
        bg = QLinearGradient(0, 0, self.width(), self.height())
        if audit_on:
            bg.setColorAt(0.0, QColor(20, 14, 18, a))
            bg.setColorAt(0.5, QColor(18, 19, 34, max(220, a - 4)))
            bg.setColorAt(1.0, QColor(28, 16, 14, a))
        else:
            bg.setColorAt(0.0, QColor(11, 16, 28, a))
            bg.setColorAt(0.5, QColor(15, 22, 38, max(220, a - 4)))
            bg.setColorAt(1.0, QColor(18, 14, 34, a))
        p.fillPath(path, bg)

        shift = (math.sin(self._anim_phase) + 1.0) / 2.0
        border = QLinearGradient(
            rect.left() + rect.width() * shift * 0.4,
            rect.top(),
            rect.right() - rect.width() * (1 - shift) * 0.4,
            rect.bottom(),
        )
        if audit_on:
            border.setColorAt(0.0, QColor(245, 158, 11, 200))
            border.setColorAt(0.5, QColor(251, 113, 133, 175))
            border.setColorAt(1.0, QColor(245, 158, 11, 200))
        else:
            border.setColorAt(0.0, QColor(56, 189, 248, 180))
            border.setColorAt(0.5, QColor(167, 139, 250, 155))
            border.setColorAt(1.0, QColor(45, 212, 191, 180))
        p.setPen(QPen(border, 1.8))
        p.drawPath(path)

    @staticmethod
    def _set_qt_clipboard(text: str) -> None:
        qt_cb = QApplication.clipboard()
        if qt_cb is not None:
            qt_cb.setText(text)

    @staticmethod
    def _sync_toggle_label(btn: QPushButton) -> None:
        marker = "●" if btn.isChecked() else "○"
        btn.setText(f"{marker}  {btn.property('baseLabel')}")

    def _on_control_changed(self, *_args) -> None:
        if not self._loading:
            self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())

    def _on_agent_toggled(self, agent_id: str, btn: QPushButton) -> None:
        self._sync_toggle_label(btn)
        if btn.isChecked():
            if agent_id not in self.agent_order:
                self.agent_order.append(agent_id)
        else:
            self.agent_order = [x for x in self.agent_order if x != agent_id]
        if not self._loading:
            self._refresh_team_pipeline_list()
            self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())

    def _on_generic_toggle(self, btn: QPushButton) -> None:
        self._sync_toggle_label(btn)
        self._on_control_changed()

    def _on_opacity_changed(self, value: int) -> None:
        self._bg_alpha = int(value)
        self.update()

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    # --------------------------------------------------------------------------
    # CONSTRUÇÃO DA INTERFACE
    # --------------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        root.addLayout(self._build_header())
        root.addWidget(self._build_command_deck())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        splitter.addWidget(self._build_left_sidebar())
        splitter.addWidget(self._build_center_tabs())
        splitter.addWidget(self._build_output_panel())
        splitter.setSizes([255, 645, 510])
        root.addWidget(splitter, 1)

        footer = QHBoxLayout()
        self.status_lbl = QLabel(
            f"Pronto  •  Registry: {DATA_DIR / 'registry.json'}  •  Biblioteca: {LIBRARY_FILE}"
        )
        self.status_lbl.setObjectName("mutedNote")
        grip = QSizeGrip(self)
        grip.setFixedSize(16, 16)
        footer.addWidget(self.status_lbl)
        footer.addStretch()
        footer.addWidget(grip)
        root.addLayout(footer)

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("◈ SYNTH-PROMPT")
        title.setObjectName("appTitle")
        subtitle = QLabel("STUDIO v0.3  •  ATUAÇÃO  •  EQUIPES  •  AUDITORIA  •  EXEMPLOS")
        subtitle.setObjectName("appSubtitle")

        self.header_mode_badge = QLabel("EQUIPE")
        self.header_mode_badge.setObjectName("modePillTeam")

        self.header_audit_badge = QLabel("AUDITORIA OFF")
        self.header_audit_badge.setObjectName("auditBadgeOff")

        op_lbl = QLabel("Vidro")
        op_lbl.setObjectName("mutedNote")
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(224, 255)
        self.opacity_slider.setValue(self._bg_alpha)
        self.opacity_slider.setFixedWidth(72)
        self.opacity_slider.setToolTip("Opacidade do fundo translúcido (texto permanece nítido)")
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)

        btn_min = QPushButton("—")
        btn_min.setObjectName("winBtn")
        btn_min.setFixedSize(28, 25)
        btn_min.clicked.connect(self.showMinimized)

        btn_max = QPushButton("□")
        btn_max.setObjectName("winBtn")
        btn_max.setFixedSize(28, 25)
        btn_max.clicked.connect(self._toggle_maximize)

        btn_close = QPushButton("✕")
        btn_close.setObjectName("winCloseBtn")
        btn_close.setFixedSize(28, 25)
        btn_close.clicked.connect(self.close)

        header.addWidget(title)
        header.addWidget(subtitle)
        header.addStretch()
        header.addWidget(self.header_mode_badge)
        header.addWidget(self.header_audit_badge)
        header.addWidget(op_lbl)
        header.addWidget(self.opacity_slider)
        header.addWidget(btn_min)
        header.addWidget(btn_max)
        header.addWidget(btn_close)
        return header

    def _build_command_deck(self) -> QFrame:
        deck = QFrame()
        deck.setObjectName("glassCard")
        vbox = QVBoxLayout(deck)
        vbox.setContentsMargins(12, 9, 12, 9)
        vbox.setSpacing(7)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        seed_tag = QLabel("MICRO-SEED ▸")
        seed_tag.setObjectName("accentTag")

        self.seed_input = QLineEdit()
        self.seed_input.setObjectName("seedInput")
        self.seed_input.setPlaceholderText(
            "Descreva seu problema/cena em poucas palavras (ou carregue um exemplo)..."
        )
        self.seed_input.textChanged.connect(self._on_control_changed)

        btn_clear_seed = QPushButton("✕")
        btn_clear_seed.setObjectName("winBtn")
        btn_clear_seed.setFixedSize(28, 32)
        btn_clear_seed.setToolTip("Limpar seed")
        btn_clear_seed.clicked.connect(self.seed_input.clear)

        self.impl_combo = QComboBox()
        self.impl_combo.addItem("Automático (persona)", "__persona__")
        for key, meta in self.registry.get("implementation_types", {}).items():
            self.impl_combo.addItem(meta.get("label", key), key)
        self.impl_combo.setMinimumWidth(195)
        self.impl_combo.setToolTip("Tipo de implementação / entregável desejado")
        self.impl_combo.currentIndexChanged.connect(self._on_control_changed)

        self.model_combo = QComboBox()
        self.model_combo.addItems(list(self.registry.get("models", {}).keys()))
        self.model_combo.setMinimumWidth(220)
        self.model_combo.currentIndexChanged.connect(self._on_control_changed)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Automático (persona)")
        self.theme_combo.addItems(list(self.registry.get("themes", {}).keys()))
        self.theme_combo.setMinimumWidth(200)
        self.theme_combo.currentIndexChanged.connect(self._on_control_changed)

        row1.addWidget(seed_tag)
        row1.addWidget(self.seed_input, 2)
        row1.addWidget(btn_clear_seed)
        row1.addWidget(self.impl_combo)
        row1.addWidget(self.model_combo)
        row1.addWidget(self.theme_combo)
        vbox.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)

        self.knob_ee = RotaryKnob("EXPLORE ⇄ EXPLOIT", "Explore", "Exploit", "#38bdf8", 65)
        self.knob_brutal = RotaryKnob("BRUTALISMO", "Suave", "Brutal", "#fb7185", 85)
        self.knob_rigor = RotaryKnob("RIGOR CRÍTICO", "Ágil", "Implacável", "#a78bfa", 75)
        self.knob_density = RotaryKnob("DENSIDADE", "Cirúrgico", "Total", "#34d399", 80)
        for knob in (self.knob_ee, self.knob_brutal, self.knob_rigor, self.knob_density):
            knob.valueChanged.connect(self._on_control_changed)
            row2.addWidget(knob)

        controls_col = QVBoxLayout()
        controls_col.setSpacing(6)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.work_mode_group = QButtonGroup(self)
        self.btn_solo = QPushButton("● Solo (1 Atuação)")
        self.btn_solo.setCheckable(True)
        self.btn_solo.setObjectName("catPillBtn")
        self.btn_team = QPushButton("👥 Equipe (Multi-Agente)")
        self.btn_team.setCheckable(True)
        self.btn_team.setChecked(True)
        self.btn_team.setObjectName("catPillBtn")
        self.work_mode_group.addButton(self.btn_solo)
        self.work_mode_group.addButton(self.btn_team)
        self.btn_solo.toggled.connect(self._on_work_mode_changed)

        self.btn_audit_quick = QPushButton("🛡️ Auditoria Pesada")
        self.btn_audit_quick.setCheckable(True)
        self.btn_audit_quick.setObjectName("auditToggleBtn")
        self.btn_audit_quick.toggled.connect(self._sync_audit_from_quick_btn)

        mode_row.addWidget(self.btn_solo)
        mode_row.addWidget(self.btn_team)
        mode_row.addWidget(self.btn_audit_quick)
        mode_row.addStretch()
        controls_col.addLayout(mode_row)

        quick_grid = QGridLayout()
        quick_grid.setSpacing(5)
        quick_specs = (
            ("✦ Explorador", "explorer", 0, 0),
            ("⚡ Brutalista", "brutalist", 0, 1),
            ("🛡️ Auditoria", "audit", 1, 0),
            ("🎬 Direção AAA", "director", 1, 1),
        )
        for label, key, r, c in quick_specs:
            b = QPushButton(label)
            b.setObjectName("pillActionBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _ch=False, k=key: self._apply_quick_preset(k))
            quick_grid.addWidget(b, r, c)
        controls_col.addLayout(quick_grid)

        row2.addSpacing(8)
        row2.addLayout(controls_col, 1)
        vbox.addLayout(row2)
        return deck

    def _build_left_sidebar(self) -> QTabWidget:
        tabs = QTabWidget()
        tabs.setMinimumWidth(220)

        lib_page = QWidget()
        lib_layout = QVBoxLayout(lib_page)
        lib_layout.setContentsMargins(9, 9, 9, 9)
        lib_layout.setSpacing(7)

        self.lib_search = QLineEdit()
        self.lib_search.setPlaceholderText("Filtrar presets...")
        self.lib_search.textChanged.connect(self._refresh_library_list)
        lib_layout.addWidget(self.lib_search)

        self.lib_list = QListWidget()
        self.lib_list.itemClicked.connect(self._load_preset_from_item)
        lib_layout.addWidget(self.lib_list, 1)

        lib_btns = QHBoxLayout()
        btn_save = QPushButton("+ Salvar")
        btn_save.setObjectName("secondaryBtn")
        btn_save.clicked.connect(self._save_current_preset)
        btn_del = QPushButton("Remover")
        btn_del.setObjectName("dangerBtn")
        btn_del.clicked.connect(self._delete_selected_preset)
        lib_btns.addWidget(btn_save)
        lib_btns.addWidget(btn_del)
        lib_layout.addLayout(lib_btns)
        tabs.addTab(lib_page, "📚 Presets")

        ex_page = QWidget()
        ex_layout = QVBoxLayout(ex_page)
        ex_layout.setContentsMargins(9, 9, 9, 9)
        ex_layout.setSpacing(7)

        self.sidebar_ex_search = QLineEdit()
        self.sidebar_ex_search.setPlaceholderText("Buscar exemplo...")
        self.sidebar_ex_search.textChanged.connect(self._refresh_sidebar_examples)
        ex_layout.addWidget(self.sidebar_ex_search)

        self.sidebar_ex_list = QListWidget()
        self.sidebar_ex_list.itemClicked.connect(self._load_sidebar_example)
        ex_layout.addWidget(self.sidebar_ex_list, 1)

        btn_rand_side = QPushButton("🎲 Sortear & Aplicar")
        btn_rand_side.setObjectName("secondaryBtn")
        btn_rand_side.clicked.connect(lambda: self._generate_and_apply_example(False))
        ex_layout.addWidget(btn_rand_side)
        tabs.addTab(ex_page, "✨ Exemplos")

        return tabs

    def _build_center_tabs(self) -> QTabWidget:
        self.center_tabs = QTabWidget()
        self.center_tabs.addTab(self._build_roles_tab(), "🎭 Atuação")
        self.center_tabs.addTab(self._build_teams_tab(), "👥 Equipes")
        self.center_tabs.addTab(self._build_audit_tab(), "🛡️ Auditoria")
        self.center_tabs.addTab(self._build_generator_tab(), "✨ Gerador")
        return self.center_tabs

    def _build_roles_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("transparentScroll")

        container = QWidget()
        container.setObjectName("transparentWidget")
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(10)

        cat_card = QFrame()
        cat_card.setObjectName("glassCard")
        cat_layout = QVBoxLayout(cat_card)
        cat_layout.setContentsMargins(11, 9, 11, 9)
        cat_layout.setSpacing(6)

        cat_hdr = QHBoxLayout()
        cat_lbl = QLabel("FILTRAR POR TIPO DE ATUAÇÃO")
        cat_lbl.setObjectName("sectionTitle")
        self.active_roles_lbl = QLabel("0 selecionadas")
        self.active_roles_lbl.setObjectName("mutedNote")
        cat_hdr.addWidget(cat_lbl)
        cat_hdr.addStretch()
        cat_hdr.addWidget(self.active_roles_lbl)
        cat_layout.addLayout(cat_hdr)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(5)
        all_btn = QPushButton("Todos")
        all_btn.setCheckable(True)
        all_btn.setChecked(True)
        all_btn.setObjectName("catPillBtn")
        all_btn.clicked.connect(lambda: self._apply_category_filter("all"))
        self.category_buttons["all"] = all_btn
        pills_row.addWidget(all_btn)

        for cat in self.registry.get("role_categories", []):
            cb = QPushButton(cat["label"])
            cb.setCheckable(True)
            cb.setObjectName("catPillBtn")
            cb.clicked.connect(lambda _ch=False, cid=cat["id"]: self._apply_category_filter(cid))
            self.category_buttons[cat["id"]] = cb
            pills_row.addWidget(cb)
        pills_row.addStretch()
        cat_layout.addLayout(pills_row)
        vbox.addWidget(cat_card)

        roles_card = QFrame()
        roles_card.setObjectName("glassCard")
        roles_vbox = QVBoxLayout(roles_card)
        roles_vbox.setContentsMargins(11, 10, 11, 10)
        roles_vbox.setSpacing(7)

        self.roles_grid = QGridLayout()
        self.roles_grid.setSpacing(7)
        for idx, ag in enumerate(self.registry.get("agents", [])):
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setChecked(bool(ag.get("default", False)))
            btn.setProperty("baseLabel", f"{ag['name']}  [{ag['tag']}]")
            btn.setProperty("category", ag.get("category", "engenharia"))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(ag.get("mission", ""))
            btn.setObjectName("agentBtn")
            self._sync_toggle_label(btn)
            btn.toggled.connect(
                lambda _checked, aid=ag["id"], b=btn: self._on_agent_toggled(aid, b)
            )
            self.agent_buttons[ag["id"]] = btn
            self.roles_grid.addWidget(btn, idx // 2, idx % 2)
        roles_vbox.addLayout(self.roles_grid)

        judge_note = QLabel(
            "⚖ Em modo Equipe, você permanece no final como Juiz Final (utilidade, estética e valor prático)."
        )
        judge_note.setObjectName("mutedNote")
        roles_vbox.addWidget(judge_note)
        vbox.addWidget(roles_card)

        phrases_card = QFrame()
        phrases_card.setObjectName("glassCard")
        ph_vbox = QVBoxLayout(phrases_card)
        ph_vbox.setContentsMargins(11, 10, 11, 10)
        ph_vbox.setSpacing(5)
        ph_title = QLabel("FRASES DE PODER (INJEÇÃO INSTANTÂNEA)")
        ph_title.setObjectName("sectionTitle")
        ph_vbox.addWidget(ph_title)

        for ph in self.registry.get("power_phrases", []):
            pbtn = QPushButton()
            pbtn.setCheckable(True)
            pbtn.setChecked(bool(ph.get("default", False)))
            pbtn.setProperty("baseLabel", ph["label"])
            pbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            pbtn.setToolTip(ph.get("text", ""))
            pbtn.setObjectName("phraseBtn")
            self._sync_toggle_label(pbtn)
            pbtn.toggled.connect(lambda _ch, b=pbtn: self._on_generic_toggle(b))
            self.phrase_buttons[ph["id"]] = pbtn
            ph_vbox.addWidget(pbtn)
        vbox.addWidget(phrases_card)

        extras_card = QFrame()
        extras_card.setObjectName("glassCard")
        ex_vbox = QVBoxLayout(extras_card)
        ex_vbox.setContentsMargins(11, 10, 11, 10)
        ex_vbox.setSpacing(5)
        ex_title = QLabel("MÓDULOS ESTRUTURAIS EXTRAS")
        ex_title.setObjectName("sectionTitle")
        ex_vbox.addWidget(ex_title)

        for ex in self.registry.get("extra_blocks", []):
            ebtn = QPushButton()
            ebtn.setCheckable(True)
            ebtn.setChecked(bool(ex.get("default", False)))
            ebtn.setProperty("baseLabel", ex["label"])
            ebtn.setCursor(Qt.CursorShape.PointingHandCursor)
            ebtn.setToolTip(ex.get("text", ""))
            ebtn.setObjectName("extraBtn")
            self._sync_toggle_label(ebtn)
            ebtn.toggled.connect(lambda _ch, b=ebtn: self._on_generic_toggle(b))
            self.extra_buttons[ex["id"]] = ebtn
            ex_vbox.addWidget(ebtn)
        vbox.addWidget(extras_card)
        vbox.addStretch()

        scroll.setWidget(container)
        return scroll

    def _build_teams_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("transparentScroll")

        container = QWidget()
        container.setObjectName("transparentWidget")
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(10)

        coord_card = QFrame()
        coord_card.setObjectName("glassCard")
        coord_vbox = QVBoxLayout(coord_card)
        coord_vbox.setContentsMargins(12, 10, 12, 10)
        coord_vbox.setSpacing(7)

        coord_title = QLabel("MODO DE COORDENAÇÃO DA EQUIPE")
        coord_title.setObjectName("sectionTitle")
        coord_vbox.addWidget(coord_title)

        coord_row = QHBoxLayout()
        self.team_mode_combo = QComboBox()
        for key, meta in TEAM_MODES.items():
            self.team_mode_combo.addItem(meta["label"], key)
        self.team_mode_combo.currentIndexChanged.connect(self._on_control_changed)
        coord_row.addWidget(self.team_mode_combo, 1)

        btn_clear_team = QPushButton("Limpar Equipe")
        btn_clear_team.setObjectName("dangerBtn")
        btn_clear_team.clicked.connect(self._clear_team)
        coord_row.addWidget(btn_clear_team)
        coord_vbox.addLayout(coord_row)
        vbox.addWidget(coord_card)

        squads_card = QFrame()
        squads_card.setObjectName("glassCard")
        sq_vbox = QVBoxLayout(squads_card)
        sq_vbox.setContentsMargins(12, 10, 12, 10)
        sq_vbox.setSpacing(7)
        sq_title = QLabel("SQUADS PRONTOS (1 CLIQUE)")
        sq_title.setObjectName("sectionTitle")
        sq_vbox.addWidget(sq_title)

        sq_grid = QGridLayout()
        sq_grid.setSpacing(7)
        for idx, team in enumerate(self.registry.get("teams", [])):
            btn = QPushButton(f"👥  {team['name']}")
            btn.setObjectName("teamCardBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(team.get("desc", ""))
            btn.clicked.connect(lambda _ch=False, t=team: self._apply_team_template(t))
            sq_grid.addWidget(btn, idx // 2, idx % 2)
        sq_vbox.addLayout(sq_grid)
        vbox.addWidget(squads_card)

        pipe_card = QFrame()
        pipe_card.setObjectName("glassCard")
        pipe_vbox = QVBoxLayout(pipe_card)
        pipe_vbox.setContentsMargins(12, 10, 12, 10)
        pipe_vbox.setSpacing(7)
        pipe_title = QLabel("PIPELINE ORDENADO DA EQUIPE ATUAL")
        pipe_title.setObjectName("sectionTitle")
        pipe_vbox.addWidget(pipe_title)

        self.team_pipeline_list = QListWidget()
        self.team_pipeline_list.setMinimumHeight(150)
        pipe_vbox.addWidget(self.team_pipeline_list)

        ord_row = QHBoxLayout()
        btn_up = QPushButton("▲ Subir")
        btn_up.setObjectName("pillActionBtn")
        btn_up.clicked.connect(lambda: self._move_pipeline_item(-1))
        btn_down = QPushButton("▼ Descer")
        btn_down.setObjectName("pillActionBtn")
        btn_down.clicked.connect(lambda: self._move_pipeline_item(1))
        btn_rm = QPushButton("✕ Remover")
        btn_rm.setObjectName("dangerBtn")
        btn_rm.clicked.connect(self._remove_pipeline_item)
        ord_row.addWidget(btn_up)
        ord_row.addWidget(btn_down)
        ord_row.addWidget(btn_rm)
        ord_row.addStretch()
        pipe_vbox.addLayout(ord_row)
        vbox.addWidget(pipe_card)

        custom_card = QFrame()
        custom_card.setObjectName("glassCard")
        cu_vbox = QVBoxLayout(custom_card)
        cu_vbox.setContentsMargins(12, 10, 12, 10)
        cu_vbox.setSpacing(7)
        cu_title = QLabel("ADICIONAR MEMBRO CUSTOMIZADO À EQUIPE")
        cu_title.setObjectName("sectionTitle")
        cu_vbox.addWidget(cu_title)

        cu_row = QHBoxLayout()
        self.custom_role_name = QLineEdit()
        self.custom_role_name.setPlaceholderText("Cargo (ex: Engenheiro Vulkan)")
        self.custom_role_mission = QLineEdit()
        self.custom_role_mission.setPlaceholderText("Missão (ex: Auditar barrier/synchronization2 e memory aliasing)")
        btn_add_custom = QPushButton("+ Adicionar")
        btn_add_custom.setObjectName("secondaryBtn")
        btn_add_custom.clicked.connect(self._add_custom_role)
        cu_row.addWidget(self.custom_role_name, 1)
        cu_row.addWidget(self.custom_role_mission, 2)
        cu_row.addWidget(btn_add_custom)
        cu_vbox.addLayout(cu_row)
        vbox.addWidget(custom_card)
        vbox.addStretch()

        scroll.setWidget(container)
        return scroll

    def _build_audit_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("transparentScroll")

        container = QWidget()
        container.setObjectName("transparentWidget")
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(10)

        proto = self.registry.get("audit_protocol", {})

        self.audit_hero_card = QFrame()
        self.audit_hero_card.setObjectName("auditHeroOff")
        hero_vbox = QVBoxLayout(self.audit_hero_card)
        hero_vbox.setContentsMargins(12, 10, 12, 10)
        hero_vbox.setSpacing(7)

        hero_top = QHBoxLayout()
        self.audit_master_chk = QCheckBox("ATIVAR MODO AUDITORIA PESADA (Protocolo Adversarial)")
        self.audit_master_chk.setStyleSheet("font-weight: 800; color: #fde68a; font-size: 13px;")
        self.audit_master_chk.toggled.connect(self._on_audit_master_toggled)
        hero_top.addWidget(self.audit_master_chk)
        hero_top.addStretch()

        btn_audit_all = QPushButton("Selecionar Tudo")
        btn_audit_all.setObjectName("pillActionBtn")
        btn_audit_all.clicked.connect(lambda: self._set_all_audit(True))
        btn_audit_none = QPushButton("Limpar")
        btn_audit_none.setObjectName("pillActionBtn")
        btn_audit_none.clicked.connect(lambda: self._set_all_audit(False))
        hero_top.addWidget(btn_audit_all)
        hero_top.addWidget(btn_audit_none)
        hero_vbox.addLayout(hero_top)

        depth_row = QHBoxLayout()
        depth_lbl = QLabel("Profundidade da Auditoria:")
        depth_lbl.setObjectName("mutedNote")
        self.audit_depth_combo = QComboBox()
        for key, meta in proto.get("depths", {}).items():
            self.audit_depth_combo.addItem(meta.get("label", key), key)
        idx_pad = self.audit_depth_combo.findData("padrao")
        if idx_pad >= 0:
            self.audit_depth_combo.setCurrentIndex(idx_pad)
        self.audit_depth_combo.currentIndexChanged.connect(self._on_control_changed)
        depth_row.addWidget(depth_lbl)
        depth_row.addWidget(self.audit_depth_combo, 1)
        hero_vbox.addLayout(depth_row)
        vbox.addWidget(self.audit_hero_card)

        phases_card = QFrame()
        phases_card.setObjectName("glassCard")
        ph_vbox = QVBoxLayout(phases_card)
        ph_vbox.setContentsMargins(12, 10, 12, 10)
        ph_vbox.setSpacing(6)
        ph_title = QLabel("5 FASES OBRIGATÓRIAS ANTES DE IMPLEMENTAR")
        ph_title.setObjectName("sectionTitle")
        ph_vbox.addWidget(ph_title)

        for phase in proto.get("phases", []):
            chk = QCheckBox(phase["label"])
            chk.setChecked(bool(phase.get("default", True)))
            chk.setToolTip(phase["text"])
            chk.toggled.connect(self._on_control_changed)
            desc = QLabel(phase["text"])
            desc.setWordWrap(True)
            desc.setObjectName("mutedNote")
            desc.setContentsMargins(24, 0, 0, 4)
            self.audit_phase_checks[phase["id"]] = chk
            ph_vbox.addWidget(chk)
            ph_vbox.addWidget(desc)
        vbox.addWidget(phases_card)

        rules_card = QFrame()
        rules_card.setObjectName("glassCard")
        ru_vbox = QVBoxLayout(rules_card)
        ru_vbox.setContentsMargins(12, 10, 12, 10)
        ru_vbox.setSpacing(6)
        ru_title = QLabel("5 REGRAS OPERACIONAIS")
        ru_title.setObjectName("sectionTitle")
        ru_vbox.addWidget(ru_title)

        for rule in proto.get("rules", []):
            chk = QCheckBox(f"{rule['label']} — {rule['text']}")
            chk.setChecked(bool(rule.get("default", True)))
            chk.toggled.connect(self._on_control_changed)
            self.audit_rule_checks[rule["id"]] = chk
            ru_vbox.addWidget(chk)
        vbox.addWidget(rules_card)
        vbox.addStretch()

        scroll.setWidget(container)
        return scroll

    def _build_generator_tab(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(9)

        filt_card = QFrame()
        filt_card.setObjectName("glassCard")
        f_vbox = QVBoxLayout(filt_card)
        f_vbox.setContentsMargins(12, 10, 12, 10)
        f_vbox.setSpacing(7)

        f_title = QLabel("GERADOR DE EXEMPLOS DE PROMPTS (BASE REAL DO STUDIO)")
        f_title.setObjectName("sectionTitle")
        f_vbox.addWidget(f_title)

        f_row = QHBoxLayout()
        self.gen_cat_combo = QComboBox()
        self.gen_cat_combo.addItem("Qualquer Área", "")
        for cat in self.registry.get("role_categories", []):
            self.gen_cat_combo.addItem(cat["label"], cat["id"])

        self.gen_impl_combo = QComboBox()
        self.gen_impl_combo.addItem("Qualquer Implementação", "")
        for key, meta in self.registry.get("implementation_types", {}).items():
            self.gen_impl_combo.addItem(meta.get("label", key), key)

        self.gen_force_audit_chk = QCheckBox("Forçar Auditoria")
        f_row.addWidget(self.gen_cat_combo, 1)
        f_row.addWidget(self.gen_impl_combo, 1)
        f_row.addWidget(self.gen_force_audit_chk)
        f_vbox.addLayout(f_row)

        btn_row = QHBoxLayout()
        btn_gen_rand = QPushButton("🎲 Sortear Exemplo")
        btn_gen_rand.setObjectName("secondaryBtn")
        btn_gen_rand.clicked.connect(lambda: self._generate_new_example(use_current_seed=False))

        btn_gen_seed = QPushButton("⚡ Combinar c/ Minha Seed")
        btn_gen_seed.setObjectName("pillActionBtn")
        btn_gen_seed.clicked.connect(lambda: self._generate_new_example(use_current_seed=True))

        btn_apply_ex = QPushButton("↻ Aplicar no Studio")
        btn_apply_ex.setObjectName("pillActionBtn")
        btn_apply_ex.clicked.connect(self._apply_generated_example_to_studio)

        btn_copy_ex = QPushButton("📋 Copiar Exemplo")
        btn_copy_ex.setObjectName("pillActionBtn")
        btn_copy_ex.clicked.connect(self._copy_generated_example)

        for b in (btn_gen_rand, btn_gen_seed, btn_apply_ex, btn_copy_ex):
            btn_row.addWidget(b)
        f_vbox.addLayout(btn_row)
        vbox.addWidget(filt_card)

        self.gen_title_lbl = QLabel("Exemplo pronto")
        self.gen_title_lbl.setObjectName("accentTag")
        vbox.addWidget(self.gen_title_lbl)

        self.gen_preview = QTextEdit()
        self.gen_preview.setReadOnly(True)
        self.gen_preview.setFont(QFont("JetBrains Mono", 9))
        vbox.addWidget(self.gen_preview, 1)

        return page

    def _build_output_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("glassCard")
        out = QVBoxLayout(panel)
        out.setContentsMargins(12, 10, 12, 10)
        out.setSpacing(7)

        top = QHBoxLayout()
        title = QLabel("META-PROMPT COMPILADO (LIVE)")
        title.setObjectName("sectionTitle")
        self.stats_lbl = QLabel("0 palavras • ~0 tokens")
        self.stats_lbl.setObjectName("statsBadge")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.stats_lbl)
        out.addLayout(top)

        self.empty_seed_banner = QLabel(
            "⚠ MICRO-SEED vazia — preencha o objetivo acima ou carregue um exemplo antes de colar no LLM."
        )
        self.empty_seed_banner.setObjectName("warnBanner")
        self.empty_seed_banner.setWordWrap(True)
        out.addWidget(self.empty_seed_banner)

        self.output_edit = QTextEdit()
        self.output_edit.setObjectName("promptOutput")
        self.output_edit.setFont(QFont("JetBrains Mono", 9))
        out.addWidget(self.output_edit, 1)

        sync_row = QHBoxLayout()
        self.auto_copy_chk = QCheckBox("Auto-Sync XCLIP")
        self.auto_copy_chk.setToolTip(
            "Atualiza o clipboard automaticamente sempre que você altera knobs, atuação ou texto."
        )
        btn_save_out = QPushButton("💾 Salvar Preset")
        btn_save_out.setObjectName("secondaryBtn")
        btn_save_out.clicked.connect(self._save_current_preset)
        sync_row.addWidget(self.auto_copy_chk)
        sync_row.addStretch()
        sync_row.addWidget(btn_save_out)
        out.addLayout(sync_row)

        self.btn_copy = QPushButton(COPY_BTN_LABEL)
        self.btn_copy.setObjectName("primaryCopyBtn")
        self.btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy.setFixedHeight(44)
        self.btn_copy.clicked.connect(self.copy_prompt)
        out.addWidget(self.btn_copy)

        return panel

    # --------------------------------------------------------------------------
    # ARRASTAR JANELA FRAMELESS
    # --------------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 50:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
        event.accept()

    # --------------------------------------------------------------------------
    # ATUAÇÕES, EQUIPES & AUDITORIA
    # --------------------------------------------------------------------------

    def _apply_category_filter(self, cat_id: str) -> None:
        self._active_category_filter = cat_id
        for key, btn in self.category_buttons.items():
            btn.setChecked(key == cat_id)

        visible_btns: list[QPushButton] = []
        for btn in self.agent_buttons.values():
            show = cat_id == "all" or btn.property("category") == cat_id
            btn.setVisible(show)
            if show:
                visible_btns.append(btn)

        while self.roles_grid.count():
            self.roles_grid.takeAt(0)
        for idx, btn in enumerate(visible_btns):
            self.roles_grid.addWidget(btn, idx // 2, idx % 2)

    def _on_work_mode_changed(self) -> None:
        self._update_mode_badges()
        self._on_control_changed()

    def _sync_audit_from_quick_btn(self, checked: bool) -> None:
        if self.audit_master_chk.isChecked() != checked:
            self.audit_master_chk.setChecked(checked)

    def _on_audit_master_toggled(self, checked: bool) -> None:
        if self.btn_audit_quick.isChecked() != checked:
            self.btn_audit_quick.setChecked(checked)
        self.audit_hero_card.setObjectName("auditHeroCard" if checked else "auditHeroOff")
        self.audit_hero_card.style().unpolish(self.audit_hero_card)
        self.audit_hero_card.style().polish(self.audit_hero_card)
        self._update_mode_badges()
        self.update()
        self._on_control_changed()

    def _set_all_audit(self, state: bool) -> None:
        self._loading = True
        try:
            for chk in self.audit_phase_checks.values():
                chk.setChecked(state)
            for chk in self.audit_rule_checks.values():
                chk.setChecked(state)
            self.audit_master_chk.setChecked(state)
        finally:
            self._loading = False
        self._on_audit_master_toggled(state)

    def _update_mode_badges(self) -> None:
        is_team = self.btn_team.isChecked()
        total_active = len(self.agent_order) + len(self.custom_roles)
        self.active_roles_lbl.setText(f"{total_active} ativa(s)")

        if is_team:
            self.header_mode_badge.setText(f"EQUIPE ({total_active})")
            self.header_mode_badge.setObjectName("modePillTeam")
        else:
            self.header_mode_badge.setText("SOLO")
            self.header_mode_badge.setObjectName("modePill")
        self.header_mode_badge.style().unpolish(self.header_mode_badge)
        self.header_mode_badge.style().polish(self.header_mode_badge)

        if self.audit_master_chk.isChecked():
            self.header_audit_badge.setText("🛡️ AUDITORIA ON")
            self.header_audit_badge.setObjectName("auditBadgeOn")
        else:
            self.header_audit_badge.setText("AUDITORIA OFF")
            self.header_audit_badge.setObjectName("auditBadgeOff")
        self.header_audit_badge.style().unpolish(self.header_audit_badge)
        self.header_audit_badge.style().polish(self.header_audit_badge)

    def _refresh_team_pipeline_list(self) -> None:
        self.team_pipeline_list.clear()
        step = 1
        for aid in self.agent_order:
            meta = self._agent_meta_by_id.get(aid)
            if not meta:
                continue
            item = QListWidgetItem(f"{step}. {meta['name']}  [{meta['tag']}]")
            item.setData(Qt.ItemDataRole.UserRole, ("agent", aid))
            item.setToolTip(meta.get("mission", ""))
            self.team_pipeline_list.addItem(item)
            step += 1
        for idx, (cname, cmission) in enumerate(self.custom_roles):
            item = QListWidgetItem(f"{step}. {cname}  [CUSTOM]")
            item.setData(Qt.ItemDataRole.UserRole, ("custom", idx))
            item.setToolTip(cmission)
            self.team_pipeline_list.addItem(item)
            step += 1
        self._update_mode_badges()

    def _move_pipeline_item(self, delta: int) -> None:
        row = self.team_pipeline_list.currentRow()
        if row < 0:
            return
        item = self.team_pipeline_list.item(row)
        kind, payload = item.data(Qt.ItemDataRole.UserRole)
        if kind != "agent":
            return
        idx = self.agent_order.index(payload)
        new_idx = idx + delta
        if 0 <= new_idx < len(self.agent_order):
            self.agent_order[idx], self.agent_order[new_idx] = (
                self.agent_order[new_idx],
                self.agent_order[idx],
            )
            self._refresh_team_pipeline_list()
            self.team_pipeline_list.setCurrentRow(new_idx)
            self._on_control_changed()

    def _remove_pipeline_item(self) -> None:
        row = self.team_pipeline_list.currentRow()
        if row < 0:
            return
        kind, payload = self.team_pipeline_list.item(row).data(Qt.ItemDataRole.UserRole)
        if kind == "agent" and payload in self.agent_buttons:
            self.agent_buttons[payload].setChecked(False)
        elif kind == "custom" and 0 <= payload < len(self.custom_roles):
            self.custom_roles.pop(payload)
            self._refresh_team_pipeline_list()
            self._on_control_changed()

    def _clear_team(self) -> None:
        self._loading = True
        try:
            for btn in self.agent_buttons.values():
                btn.setChecked(False)
                self._sync_toggle_label(btn)
            self.agent_order.clear()
            self.custom_roles.clear()
        finally:
            self._loading = False
        self._refresh_team_pipeline_list()
        self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())

    def _add_custom_role(self) -> None:
        name = self.custom_role_name.text().strip()
        mission = self.custom_role_mission.text().strip()
        if not name or not mission:
            self.status_lbl.setText("Preencha Cargo e Missão para adicionar membro customizado.")
            return
        self.custom_roles.append((name, mission))
        self.custom_role_name.clear()
        self.custom_role_mission.clear()
        self.btn_team.setChecked(True)
        self._refresh_team_pipeline_list()
        self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())
        self.status_lbl.setText(f"Membro customizado '{name}' adicionado à equipe.")

    def _apply_team_template(self, team: dict[str, Any]) -> None:
        self._apply_preset_state(
            agents=team.get("agents", []),
            work_mode="team",
            team_mode=team.get("team_mode", "handoff"),
            implementation_type=team.get("implementation_type"),
            audit_enabled=bool(team.get("audit_enabled", False)),
        )
        self.status_lbl.setText(f"Equipe carregada: {team.get('name', '')}")

    # --------------------------------------------------------------------------
    # GERADOR DE EXEMPLOS
    # --------------------------------------------------------------------------

    def _refresh_sidebar_examples(self) -> None:
        query = self.sidebar_ex_search.text().strip().lower()
        self.sidebar_ex_list.clear()
        for idx, ex in enumerate(self.registry.get("example_prompts", [])):
            text_blob = f"{ex.get('title', '')} {ex.get('seed', '')}".lower()
            if not query or query in text_blob:
                li = QListWidgetItem(f"✦ {ex.get('title', 'Exemplo')}")
                li.setData(Qt.ItemDataRole.UserRole, idx)
                li.setToolTip(ex.get("seed", ""))
                self.sidebar_ex_list.addItem(li)

    def _load_sidebar_example(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        examples = self.registry.get("example_prompts", [])
        if not (0 <= idx < len(examples)):
            return
        ex = examples[idx]
        self._apply_example_dict(ex)
        self.status_lbl.setText(f"Exemplo aplicado: {ex.get('title', '')}")

    def _apply_example_dict(self, ex: dict[str, Any]) -> None:
        self._apply_preset_state(
            seed=ex.get("seed", ""),
            model=ex.get("model"),
            theme=ex.get("theme"),
            implementation_type=ex.get("implementation_type"),
            work_mode=ex.get("work_mode", "solo"),
            team_mode=ex.get("team_mode", "handoff"),
            audit_enabled=bool(ex.get("audit_enabled", False)),
            audit_depth=ex.get("audit_depth", "padrao"),
            knobs=ex.get("knobs"),
            agents=ex.get("agents"),
            phrases=ex.get("phrases"),
            extras=ex.get("extras", []),
        )

    def _generate_new_example(self, use_current_seed: bool = False) -> None:
        cat = self.gen_cat_combo.currentData() or None
        impl = self.gen_impl_combo.currentData() or None
        seed_ovr = self.seed_input.text().strip() if use_current_seed else ""
        force_audit = self.gen_force_audit_chk.isChecked()

        ex, cfg = generate_example_prompt(
            self.registry,
            category=cat,
            implementation_type=impl,
            seed_override=seed_ovr,
            force_audit=force_audit,
            rng=self._rng,
        )
        self._last_example_meta = ex
        cfg = replace_config(cfg, xclip_diagnostics=xclip_enabled())
        self._last_example_cfg = cfg
        compiled = compile_prompt(cfg, registry=self.registry)
        self.gen_title_lbl.setText(f"✦  {ex.get('title', 'Exemplo')}  [{cfg.work_mode.upper()}]")
        self.gen_preview.setPlainText(compiled)

    def _generate_and_apply_example(self, use_current_seed: bool = False) -> None:
        self._generate_new_example(use_current_seed=use_current_seed)
        self._apply_generated_example_to_studio()

    def _apply_generated_example_to_studio(self) -> None:
        if not self._last_example_cfg:
            return
        cfg = self._last_example_cfg
        self._apply_preset_state(
            seed=cfg.seed,
            model=cfg.model_name,
            theme=cfg.theme_name,
            implementation_type=cfg.implementation_type,
            work_mode=cfg.work_mode,
            team_mode=cfg.team_mode,
            audit_enabled=cfg.audit_enabled,
            audit_depth=cfg.audit_depth,
            knobs=[cfg.explore_exploit, cfg.brutalism, cfg.rigor, cfg.density],
            agents=list(cfg.agent_ids),
            phrases=list(cfg.phrase_ids),
            extras=list(cfg.extra_blocks),
        )
        title = (self._last_example_meta or {}).get("title", "Exemplo")
        self.status_lbl.setText(f"Exemplo aplicado ao Studio: {title}")

    def _copy_generated_example(self) -> None:
        text = self.gen_preview.toPlainText()
        if not text:
            return
        backend = copy_text(text, qt_fallback=self._set_qt_clipboard)
        self.status_lbl.setText(f"Exemplo copiado via {backend}. Cole com Ctrl+V.")

    # --------------------------------------------------------------------------
    # COMPILAÇÃO & ESTADO
    # --------------------------------------------------------------------------

    def _apply_preset_state(
        self,
        knobs: list[int] | None = None,
        agents: list[str] | None = None,
        phrases: list[str] | None = None,
        extras: list[str] | None = None,
        seed: str | None = None,
        model: str | None = None,
        theme: str | None = None,
        implementation_type: str | None = None,
        work_mode: str | None = None,
        team_mode: str | None = None,
        audit_enabled: bool | None = None,
        audit_depth: str | None = None,
        custom_roles: list[list[str]] | None = None,
    ) -> None:
        self._loading = True
        try:
            if seed is not None:
                self.seed_input.setText(seed)
            if model is not None:
                m_idx = self.model_combo.findText(model)
                if m_idx >= 0:
                    self.model_combo.setCurrentIndex(m_idx)
            if theme is not None:
                t_idx = self.theme_combo.findText(theme)
                if t_idx >= 0:
                    self.theme_combo.setCurrentIndex(t_idx)
            if implementation_type is not None:
                i_idx = self.impl_combo.findData(implementation_type)
                if i_idx >= 0:
                    self.impl_combo.setCurrentIndex(i_idx)
            if work_mode == "solo":
                self.btn_solo.setChecked(True)
            elif work_mode == "team":
                self.btn_team.setChecked(True)
            if team_mode is not None:
                tm_idx = self.team_mode_combo.findData(team_mode)
                if tm_idx >= 0:
                    self.team_mode_combo.setCurrentIndex(tm_idx)
            if audit_enabled is not None:
                self.audit_master_chk.setChecked(bool(audit_enabled))
                self.btn_audit_quick.setChecked(bool(audit_enabled))
            if audit_depth is not None:
                ad_idx = self.audit_depth_combo.findData(audit_depth)
                if ad_idx >= 0:
                    self.audit_depth_combo.setCurrentIndex(ad_idx)
            if knobs and len(knobs) == 4:
                self.knob_ee.setValue(knobs[0])
                self.knob_brutal.setValue(knobs[1])
                self.knob_rigor.setValue(knobs[2])
                self.knob_density.setValue(knobs[3])
            if agents is not None:
                ordered_valid = [aid for aid in agents if aid in self.agent_buttons]
                self.agent_order = list(ordered_valid)
                for aid, btn in self.agent_buttons.items():
                    btn.setChecked(aid in ordered_valid)
                    self._sync_toggle_label(btn)
            if custom_roles is not None:
                self.custom_roles = [
                    (str(r[0]), str(r[1]))
                    for r in custom_roles
                    if isinstance(r, (list, tuple)) and len(r) == 2
                ]
            if phrases is not None:
                for pid, btn in self.phrase_buttons.items():
                    btn.setChecked(pid in phrases)
                    self._sync_toggle_label(btn)
            if extras is not None:
                for eid, btn in self.extra_buttons.items():
                    btn.setChecked(eid in extras)
                    self._sync_toggle_label(btn)
        finally:
            self._loading = False

        self.audit_hero_card.setObjectName(
            "auditHeroCard" if self.audit_master_chk.isChecked() else "auditHeroOff"
        )
        self.audit_hero_card.style().unpolish(self.audit_hero_card)
        self.audit_hero_card.style().polish(self.audit_hero_card)
        self._refresh_team_pipeline_list()
        self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())

    def _apply_quick_preset(self, key: str) -> None:
        preset = self.registry.get("quick_presets", {}).get(key)
        if not preset:
            self.status_lbl.setText(f"Quick preset '{key}' ausente no registry.json.")
            return
        self._apply_preset_state(
            knobs=preset.get("knobs"),
            agents=preset.get("agents"),
            phrases=preset.get("phrases"),
            extras=preset.get("extras"),
            work_mode=preset.get("work_mode"),
            team_mode=preset.get("team_mode"),
            implementation_type=preset.get("implementation_type"),
            audit_enabled=preset.get("audit_enabled"),
            audit_depth=preset.get("audit_depth"),
        )
        self.status_lbl.setText(preset.get("status", f"Preset '{key}' aplicado."))

    def _build_current_config(self) -> PromptConfig:
        active_agents = tuple(aid for aid in self.agent_order if aid in self._agent_meta_by_id)
        active_phrases = tuple(pid for pid, btn in self.phrase_buttons.items() if btn.isChecked())
        active_extras = tuple(eid for eid, btn in self.extra_buttons.items() if btn.isChecked())
        active_phases = tuple(
            pid for pid, chk in self.audit_phase_checks.items() if chk.isChecked()
        )
        active_rules = tuple(
            rid for rid, chk in self.audit_rule_checks.items() if chk.isChecked()
        )
        return PromptConfig(
            seed=self.seed_input.text(),
            explore_exploit=self.knob_ee.value(),
            brutalism=self.knob_brutal.value(),
            rigor=self.knob_rigor.value(),
            density=self.knob_density.value(),
            agent_ids=active_agents,
            phrase_ids=active_phrases,
            model_name=self.model_combo.currentText() or None,
            theme_name=self.theme_combo.currentText() or None,
            implementation_type=self.impl_combo.currentData() or None,
            work_mode="solo" if self.btn_solo.isChecked() else "team",
            team_mode=self.team_mode_combo.currentData() or "handoff",
            custom_roles=tuple(self.custom_roles),
            audit_enabled=self.audit_master_chk.isChecked(),
            audit_phases=active_phases,
            audit_rules=active_rules,
            audit_depth=self.audit_depth_combo.currentData() or "padrao",
            extra_blocks=active_extras,
            persona_knobs=getattr(self, "_persona_knobs", ()),
            operator_intent=getattr(self, "_operator_intent", ""),
            xclip_diagnostics=xclip_enabled(),
        )

    def recompile_prompt(self, auto_copy: bool = False) -> None:
        seed_empty = not self.seed_input.text().strip()
        self.empty_seed_banner.setVisible(seed_empty)

        compiled = compile_prompt(self._build_current_config(), registry=self.registry)
        self.output_edit.setPlainText(compiled)
        words, tokens = estimate_stats(compiled)
        self.stats_lbl.setText(f"{words} palavras • ~{tokens} tokens")

        if auto_copy:
            backend = copy_text(compiled, qt_fallback=self._set_qt_clipboard)
            self.status_lbl.setText(f"Auto-Sync ativo: atualizado via {backend}.")

    def _reset_copy_btn(self) -> None:
        self.btn_copy.setText(COPY_BTN_LABEL)

    def copy_prompt(self) -> None:
        self.recompile_prompt(auto_copy=False)
        backend = copy_text(self.output_edit.toPlainText(), qt_fallback=self._set_qt_clipboard)
        if not self.seed_input.text().strip():
            self.btn_copy.setText(f"⚠ COPIADO (SEED VAZIA) VIA {backend}")
            self.status_lbl.setText(
                f"Aviso: prompt copiado via {backend} com MICRO-SEED vazia (usando placeholder)."
            )
        else:
            self.btn_copy.setText(f"✓ COPIADO VIA {backend}")
            self.status_lbl.setText(f"Meta-prompt enviado ao clipboard ({backend}). Cole com Ctrl+V.")
        QTimer.singleShot(1500, self._reset_copy_btn)

    # --------------------------------------------------------------------------
    # BIBLIOTECA DE PRESETS
    # --------------------------------------------------------------------------

    def _refresh_library_list(self) -> None:
        query = self.lib_search.text().strip().lower()
        self.lib_list.clear()
        for idx, item in enumerate(self.library):
            name = str(item.get("name", ""))
            seed = str(item.get("seed", ""))
            if not query or query in name.lower() or query in seed.lower():
                prefix = "🛡️ " if item.get("audit_enabled") else "◈ "
                li = QListWidgetItem(f"{prefix}{name}")
                li.setData(Qt.ItemDataRole.UserRole, idx)
                li.setToolTip(seed)
                self.lib_list.addItem(li)

    def _load_preset_from_item(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        if not (0 <= idx < len(self.library)):
            return
        preset = self.library[idx]
        self._apply_preset_state(
            knobs=preset.get("knobs"),
            agents=preset.get("agents"),
            phrases=preset.get("phrases"),
            extras=preset.get("extras", []),
            seed=preset.get("seed", ""),
            model=preset.get("model"),
            theme=preset.get("theme"),
            implementation_type=preset.get("implementation_type"),
            work_mode=preset.get("work_mode", "team"),
            team_mode=preset.get("team_mode", "handoff"),
            audit_enabled=bool(preset.get("audit_enabled", False)),
            audit_depth=preset.get("audit_depth", "padrao"),
            custom_roles=preset.get("custom_roles", []),
        )
        self.status_lbl.setText(f"Preset carregado: {preset.get('name', 'Sem nome')}")

    def _persist_or_warn(self, ok_msg: str) -> None:
        try:
            save_presets(self.library, LIBRARY_FILE)
        except OSError as exc:
            self.status_lbl.setText(f"Erro ao gravar biblioteca ({exc}).")
            return
        try:
            conn = open_db(self._audit_db_path)
            try:
                sync_library_snapshot(conn, self.library, source="library", actor="ui", reason=ok_msg)
            finally:
                conn.close()
            self.status_lbl.setText(ok_msg)
        except Exception as exc:
            self.status_lbl.setText(f"{ok_msg} (aviso audit_db: {exc})")

    def _save_current_preset(self) -> None:
        name, ok = QInputDialog.getText(self, "Salvar Preset", "Nome do preset na biblioteca:")
        if not ok or not name.strip():
            return
        entry = {
            "name": name.strip(),
            "seed": self.seed_input.text().strip(),
            "model": self.model_combo.currentText(),
            "theme": self.theme_combo.currentText(),
            "implementation_type": self.impl_combo.currentData(),
            "work_mode": "solo" if self.btn_solo.isChecked() else "team",
            "team_mode": self.team_mode_combo.currentData(),
            "audit_enabled": self.audit_master_chk.isChecked(),
            "audit_depth": self.audit_depth_combo.currentData(),
            "knobs": [
                self.knob_ee.value(),
                self.knob_brutal.value(),
                self.knob_rigor.value(),
                self.knob_density.value(),
            ],
            "agents": list(self.agent_order),
            "custom_roles": [[n, m] for n, m in self.custom_roles],
            "phrases": [pid for pid, b in self.phrase_buttons.items() if b.isChecked()],
            "extras": [eid for eid, b in self.extra_buttons.items() if b.isChecked()],
        }
        self.library.insert(0, entry)
        self._refresh_library_list()
        self._persist_or_warn(f"Preset '{entry['name']}' salvo em {LIBRARY_FILE}.")

    def _delete_selected_preset(self) -> None:
        current = self.lib_list.currentItem()
        if not current:
            return
        idx = current.data(Qt.ItemDataRole.UserRole)
        if not (0 <= idx < len(self.library)):
            return
        removed = self.library.pop(idx)
        self._refresh_library_list()
        self._persist_or_warn(f"Preset '{removed.get('name', 'Sem nome')}' removido.")


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    window = SynthPromptWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
