#!/usr/bin/env python3
"""
SYNTH-PROMPT // Meta-Prompt Engineering Studio
Camada de interface desacoplada consumindo core/engine, core/storage, system/clipboard e registry.json.
"""

import json
import math
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QPoint, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.config import DATA_DIR, LIBRARY_FILE, UI_DIR
from synth_prompt.core.engine import PromptConfig, compile_prompt, estimate_stats, load_registry
from synth_prompt.core.storage import load_presets, save_presets
from synth_prompt.system.clipboard import copy_text
from synth_prompt.ui.knob import RotaryKnob

LEGACY_LIBRARY_PATH = Path.home() / ".synth_prompt_library.json"
COPY_BTN_LABEL = "⚡ COPIAR PARA XCLIP (PRONTO PARA COLAR)"


class SynthPromptWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SYNTH-PROMPT // Meta-Prompt Studio")
        self.resize(1340, 840)
        self.setMinimumSize(1080, 700)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._drag_pos: QPoint | None = None
        self._anim_phase = 0.0
        self._loading = False
        self._startup_warning = ""

        self.registry = self._load_safe_registry()
        self.library: list[dict[str, Any]] = load_presets(
            path=LIBRARY_FILE,
            defaults=self.registry.get("default_presets", []),
            legacy_path=LEGACY_LIBRARY_PATH,
        )
        self.agent_buttons: dict[str, QPushButton] = {}
        self.phrase_buttons: dict[str, QPushButton] = {}

        self._build_ui()
        self._load_stylesheet()
        self._refresh_library_list()
        self.recompile_prompt(auto_copy=False)
        if self._startup_warning:
            self.status_lbl.setText(self._startup_warning)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_animation)
        self._timer.start(33)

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

    def _tick_animation(self) -> None:
        self._anim_phase = (self._anim_phase + 0.035) % (2 * math.pi)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)

        bg = QLinearGradient(0, 0, self.width(), self.height())
        bg.setColorAt(0.0, QColor(11, 16, 28, 232))
        bg.setColorAt(0.5, QColor(15, 22, 38, 224))
        bg.setColorAt(1.0, QColor(18, 14, 34, 232))
        p.fillPath(path, bg)

        shift = (math.sin(self._anim_phase) + 1.0) / 2.0
        border = QLinearGradient(
            rect.left() + rect.width() * shift * 0.4,
            rect.top(),
            rect.right() - rect.width() * (1 - shift) * 0.4,
            rect.bottom(),
        )
        border.setColorAt(0.0, QColor(56, 189, 248, 175))
        border.setColorAt(0.5, QColor(167, 139, 250, 150))
        border.setColorAt(1.0, QColor(45, 212, 191, 175))
        p.setPen(QPen(border, 1.8))
        p.drawPath(path)

    @staticmethod
    def _sync_toggle_label(btn: QPushButton) -> None:
        marker = "●" if btn.isChecked() else "○"
        btn.setText(f"{marker}  {btn.property('baseLabel')}")

    def _on_toggle_changed(self, btn: QPushButton) -> None:
        self._sync_toggle_label(btn)
        self._on_control_changed()

    def _on_control_changed(self, *_args) -> None:
        if not self._loading:
            self.recompile_prompt(auto_copy=self.auto_copy_chk.isChecked())

    @staticmethod
    def _set_qt_clipboard(text: str) -> None:
        qt_cb = QApplication.clipboard()
        if qt_cb is not None:
            qt_cb.setText(text)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        title_lbl = QLabel("◈ SYNTH-PROMPT")
        title_lbl.setObjectName("appTitle")
        subtitle_lbl = QLabel(
            "META-PROMPT SYNTHESIZER  •  EXPLORATION ⇄ EXPLOITATION  •  XCLIP READY"
        )
        subtitle_lbl.setObjectName("appSubtitle")

        self.auto_copy_chk = QCheckBox("Auto-Sync XCLIP")
        self.auto_copy_chk.setToolTip(
            "Atualiza o clipboard automaticamente sempre que você altera um knob ou texto."
        )

        btn_min = QPushButton("—")
        btn_min.setObjectName("winBtn")
        btn_min.setFixedSize(30, 26)
        btn_min.clicked.connect(self.showMinimized)

        btn_close = QPushButton("✕")
        btn_close.setObjectName("winCloseBtn")
        btn_close.setFixedSize(30, 26)
        btn_close.clicked.connect(self.close)

        header.addWidget(title_lbl)
        header.addWidget(subtitle_lbl)
        header.addStretch()
        header.addWidget(self.auto_copy_chk)
        header.addWidget(btn_min)
        header.addWidget(btn_close)
        root.addLayout(header)

        seed_frame = QFrame()
        seed_frame.setObjectName("glassCard")
        seed_layout = QHBoxLayout(seed_frame)
        seed_layout.setContentsMargins(14, 10, 14, 10)
        seed_layout.setSpacing(10)

        seed_tag = QLabel("MICRO-SEED ▸")
        seed_tag.setObjectName("accentTag")

        self.seed_input = QLineEdit()
        self.seed_input.setObjectName("seedInput")
        self.seed_input.setPlaceholderText(
            "Digite poucas palavras (ex: 'CLI em Rust para indexar PDFs com busca vetorial')..."
        )
        self.seed_input.textChanged.connect(self._on_control_changed)

        self.model_combo = QComboBox()
        self.model_combo.addItems(list(self.registry.get("models", {}).keys()))
        self.model_combo.setMinimumWidth(250)
        self.model_combo.currentIndexChanged.connect(self._on_control_changed)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(self.registry.get("themes", {}).keys()))
        self.theme_combo.setMinimumWidth(240)
        self.theme_combo.currentIndexChanged.connect(self._on_control_changed)

        seed_layout.addWidget(seed_tag)
        seed_layout.addWidget(self.seed_input, 2)
        seed_layout.addWidget(self.model_combo)
        seed_layout.addWidget(self.theme_combo)
        root.addWidget(seed_frame)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)

        lib_panel = QFrame()
        lib_panel.setObjectName("glassCard")
        lib_layout = QVBoxLayout(lib_panel)
        lib_layout.setContentsMargins(12, 12, 12, 12)
        lib_layout.setSpacing(8)

        lib_header = QLabel("BIBLIOTECA DE PROMPTS")
        lib_header.setObjectName("sectionTitle")
        lib_layout.addWidget(lib_header)

        self.lib_search = QLineEdit()
        self.lib_search.setPlaceholderText("Filtrar presets...")
        self.lib_search.textChanged.connect(self._refresh_library_list)
        lib_layout.addWidget(self.lib_search)

        self.lib_list = QListWidget()
        self.lib_list.itemClicked.connect(self._load_preset_from_item)
        lib_layout.addWidget(self.lib_list, 1)

        lib_btns = QHBoxLayout()
        btn_save = QPushButton("+ Salvar Preset")
        btn_save.setObjectName("secondaryBtn")
        btn_save.clicked.connect(self._save_current_preset)
        btn_del = QPushButton("Remover")
        btn_del.setObjectName("dangerBtn")
        btn_del.clicked.connect(self._delete_selected_preset)
        lib_btns.addWidget(btn_save)
        lib_btns.addWidget(btn_del)
        lib_layout.addLayout(lib_btns)

        center_scroll = QScrollArea()
        center_scroll.setWidgetResizable(True)
        center_scroll.setFrameShape(QFrame.Shape.NoFrame)
        center_scroll.setObjectName("transparentScroll")

        center_widget = QWidget()
        center_widget.setObjectName("transparentWidget")
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(4, 0, 4, 0)
        center_layout.setSpacing(10)

        knobs_card = QFrame()
        knobs_card.setObjectName("glassCard")
        knobs_vbox = QVBoxLayout(knobs_card)
        knobs_vbox.setContentsMargins(14, 10, 14, 10)

        knobs_top = QHBoxLayout()
        knobs_title = QLabel("MODULADORES CONTÍNUOS (ARRASTE OU SCROLL)")
        knobs_title.setObjectName("sectionTitle")
        btn_explore = QPushButton("✦ Preset Explorador")
        btn_explore.setObjectName("pillActionBtn")
        btn_explore.clicked.connect(lambda: self._apply_quick_preset("explorer"))
        btn_brutal = QPushButton("⚡ Preset Brutalista")
        btn_brutal.setObjectName("pillActionBtn")
        btn_brutal.clicked.connect(lambda: self._apply_quick_preset("brutalist"))
        knobs_top.addWidget(knobs_title)
        knobs_top.addStretch()
        knobs_top.addWidget(btn_explore)
        knobs_top.addWidget(btn_brutal)
        knobs_vbox.addLayout(knobs_top)

        knobs_row = QHBoxLayout()
        knobs_row.setSpacing(6)
        self.knob_ee = RotaryKnob("EXPLORE ⇄ EXPLOIT", "Explore", "Exploit", "#38bdf8", 65)
        self.knob_brutal = RotaryKnob("BRUTALISMO", "Suave", "Brutal", "#fb7185", 85)
        self.knob_rigor = RotaryKnob("RIGOR CRÍTICO", "Ágil", "Implacável", "#a78bfa", 75)
        self.knob_density = RotaryKnob("DENSIDADE", "Cirúrgico", "Total", "#34d399", 80)
        for knob in (self.knob_ee, self.knob_brutal, self.knob_rigor, self.knob_density):
            knob.valueChanged.connect(self._on_control_changed)
            knobs_row.addWidget(knob)
        knobs_vbox.addLayout(knobs_row)
        center_layout.addWidget(knobs_card)

        agents_card = QFrame()
        agents_card.setObjectName("glassCard")
        agents_vbox = QVBoxLayout(agents_card)
        agents_vbox.setContentsMargins(14, 12, 14, 12)
        agents_vbox.setSpacing(8)
        agents_title = QLabel("MATRIZ DE AGENTES EPISTEMOLÓGICOS (SELECIONE OS PAPÉIS)")
        agents_title.setObjectName("sectionTitle")
        agents_vbox.addWidget(agents_title)

        agents = self.registry.get("agents", [])
        for i in range(0, len(agents), 2):
            row = QHBoxLayout()
            row.setSpacing(8)
            for ag in agents[i : i + 2]:
                btn = QPushButton()
                btn.setCheckable(True)
                btn.setChecked(bool(ag.get("default", False)))
                btn.setProperty("baseLabel", f"{ag['name']}  [{ag['tag']}]")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setToolTip(ag.get("mission", ""))
                btn.setObjectName("agentBtn")
                self._sync_toggle_label(btn)
                btn.toggled.connect(lambda _checked, b=btn: self._on_toggle_changed(b))
                self.agent_buttons[ag["id"]] = btn
                row.addWidget(btn)
            agents_vbox.addLayout(row)

        judge_note = QLabel(
            "⚖ Papel Permanente: Você (Juiz Final — julgar utilidade, estética e valor prático)."
        )
        judge_note.setObjectName("mutedNote")
        agents_vbox.addWidget(judge_note)
        center_layout.addWidget(agents_card)

        phrases_card = QFrame()
        phrases_card.setObjectName("glassCard")
        phrases_vbox = QVBoxLayout(phrases_card)
        phrases_vbox.setContentsMargins(14, 12, 14, 12)
        phrases_vbox.setSpacing(6)
        phrases_title = QLabel("FRASES DE PODER (INJEÇÃO INSTANTÂNEA)")
        phrases_title.setObjectName("sectionTitle")
        phrases_vbox.addWidget(phrases_title)

        for ph in self.registry.get("power_phrases", []):
            pbtn = QPushButton()
            pbtn.setCheckable(True)
            pbtn.setChecked(bool(ph.get("default", False)))
            pbtn.setProperty("baseLabel", ph["label"])
            pbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            pbtn.setToolTip(ph.get("text", ""))
            pbtn.setObjectName("phraseBtn")
            self._sync_toggle_label(pbtn)
            pbtn.toggled.connect(lambda _checked, b=pbtn: self._on_toggle_changed(b))
            self.phrase_buttons[ph["id"]] = pbtn
            phrases_vbox.addWidget(pbtn)

        center_layout.addWidget(phrases_card)
        center_layout.addStretch()
        center_scroll.setWidget(center_widget)

        output_panel = QFrame()
        output_panel.setObjectName("glassCard")
        out_layout = QVBoxLayout(output_panel)
        out_layout.setContentsMargins(14, 12, 14, 12)
        out_layout.setSpacing(8)

        out_top = QHBoxLayout()
        out_title = QLabel("META-PROMPT COMPILADO (LIVE)")
        out_title.setObjectName("sectionTitle")
        self.stats_lbl = QLabel("0 palavras • ~0 tokens")
        self.stats_lbl.setObjectName("statsBadge")
        out_top.addWidget(out_title)
        out_top.addStretch()
        out_top.addWidget(self.stats_lbl)
        out_layout.addLayout(out_top)

        self.output_edit = QTextEdit()
        self.output_edit.setObjectName("promptOutput")
        self.output_edit.setFont(QFont("JetBrains Mono", 10))
        out_layout.addWidget(self.output_edit, 1)

        self.btn_copy = QPushButton(COPY_BTN_LABEL)
        self.btn_copy.setObjectName("primaryCopyBtn")
        self.btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy.setFixedHeight(44)
        self.btn_copy.clicked.connect(self.copy_prompt)
        out_layout.addWidget(self.btn_copy)

        splitter.addWidget(lib_panel)
        splitter.addWidget(center_scroll)
        splitter.addWidget(output_panel)
        splitter.setSizes([240, 560, 510])
        root.addWidget(splitter, 1)

        footer = QHBoxLayout()
        self.status_lbl = QLabel(
            f"Registry ativo: {DATA_DIR / 'registry.json'} • Biblioteca: {LIBRARY_FILE}"
        )
        self.status_lbl.setObjectName("mutedNote")
        grip = QSizeGrip(self)
        grip.setFixedSize(16, 16)
        footer.addWidget(self.status_lbl)
        footer.addStretch()
        footer.addWidget(grip)
        root.addLayout(footer)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 56:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
        event.accept()

    def _apply_preset_state(
        self,
        knobs: list[int] | None = None,
        agents: list[str] | None = None,
        phrases: list[str] | None = None,
        seed: str | None = None,
        model: str | None = None,
        theme: str | None = None,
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
            if knobs and len(knobs) == 4:
                self.knob_ee.setValue(knobs[0])
                self.knob_brutal.setValue(knobs[1])
                self.knob_rigor.setValue(knobs[2])
                self.knob_density.setValue(knobs[3])
            if agents is not None:
                for aid, btn in self.agent_buttons.items():
                    btn.setChecked(aid in agents)
            if phrases is not None:
                for pid, btn in self.phrase_buttons.items():
                    btn.setChecked(pid in phrases)
        finally:
            self._loading = False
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
        )
        self.status_lbl.setText(preset.get("status", f"Preset '{key}' aplicado."))

    def recompile_prompt(self, auto_copy: bool = False) -> None:
        cfg = PromptConfig(
            seed=self.seed_input.text(),
            explore_exploit=self.knob_ee.value(),
            brutalism=self.knob_brutal.value(),
            rigor=self.knob_rigor.value(),
            density=self.knob_density.value(),
            agent_ids=tuple(aid for aid, btn in self.agent_buttons.items() if btn.isChecked()),
            phrase_ids=tuple(pid for pid, btn in self.phrase_buttons.items() if btn.isChecked()),
            model_name=self.model_combo.currentText() or None,
            theme_name=self.theme_combo.currentText() or None,
        )
        compiled = compile_prompt(cfg, registry=self.registry)
        self.output_edit.setPlainText(compiled)
        words, tokens = estimate_stats(compiled)
        self.stats_lbl.setText(f"{words} palavras • ~{tokens} tokens")

        if auto_copy:
            backend = copy_text(compiled, qt_fallback=self._set_qt_clipboard)
            self.status_lbl.setText(f"Auto-Sync ativo: atualizado via {backend}.")

    def _reset_copy_btn(self) -> None:
        self.btn_copy.setText(COPY_BTN_LABEL)

    def copy_prompt(self) -> None:
        backend = copy_text(self.output_edit.toPlainText(), qt_fallback=self._set_qt_clipboard)
        self.btn_copy.setText(f"✓ COPIADO COM SUCESSO VIA {backend}")
        self.status_lbl.setText(f"Meta-prompt enviado ao clipboard ({backend}). Cole com Ctrl+V.")
        QTimer.singleShot(1400, self._reset_copy_btn)

    def _refresh_library_list(self) -> None:
        query = self.lib_search.text().strip().lower()
        self.lib_list.clear()
        for idx, item in enumerate(self.library):
            name = str(item.get("name", ""))
            seed = str(item.get("seed", ""))
            if not query or query in name.lower() or query in seed.lower():
                li = QListWidgetItem(f"◈ {name}")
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
            seed=preset.get("seed", ""),
            model=preset.get("model"),
            theme=preset.get("theme"),
        )
        self.status_lbl.setText(f"Preset carregado: {preset.get('name', 'Sem nome')}")

    def _persist_or_warn(self, ok_msg: str) -> None:
        try:
            save_presets(self.library, LIBRARY_FILE)
            self.status_lbl.setText(ok_msg)
        except OSError as exc:
            self.status_lbl.setText(f"Erro ao gravar biblioteca ({exc}).")

    def _save_current_preset(self) -> None:
        name, ok = QInputDialog.getText(self, "Salvar Preset", "Nome do preset na biblioteca:")
        if not ok or not name.strip():
            return
        entry = {
            "name": name.strip(),
            "seed": self.seed_input.text().strip(),
            "model": self.model_combo.currentText(),
            "theme": self.theme_combo.currentText(),
            "knobs": [
                self.knob_ee.value(),
                self.knob_brutal.value(),
                self.knob_rigor.value(),
                self.knob_density.value(),
            ],
            "agents": [aid for aid, b in self.agent_buttons.items() if b.isChecked()],
            "phrases": [pid for pid, b in self.phrase_buttons.items() if b.isChecked()],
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
