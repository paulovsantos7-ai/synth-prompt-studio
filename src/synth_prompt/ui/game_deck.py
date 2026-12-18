"""Game Navigation Deck v1.3.1: estações essenciais, chave liga-desliga de Conhecimento (abas em tela cheia), Command Palette (Ctrl+K) e escape '&&'."""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.ui.analog_controls import ToggleSwitch


def _esc_qt(text: str) -> str:
    """Evita que '&' vire mnemônico '_' em QPushButton."""
    return text.replace("&", "&&")


class GameCommandPalette(QDialog):
    """Paleta modal (Ctrl+K) para acionar módulos ocultos em nova aba de tela cheia."""

    def __init__(
        self,
        entries: list[tuple[str, str, Callable[[], None]]],
        tokens: dict[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._entries = entries
        self._filtered: list[tuple[str, str, Callable[[], None]]] = list(entries)

        self.setWindowTitle("Command Palette · MOTOR_HOME")
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.resize(540, 380)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        header = QLabel("⌘ ARSENAL & ÁREAS DO CONHECIMENTO (Enter abre em nova aba cheia · Esc fecha)")
        header.setObjectName("launcherAccent")
        root.addWidget(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar módulo ou comando (ex.: Stack, Imagem, Epistêmico, Knobs, Skin)...")
        self.search.textChanged.connect(self._apply_filter)
        self.search.returnPressed.connect(self._activate_current)
        root.addWidget(self.search)

        self.list_w = QListWidget()
        self.list_w.itemActivated.connect(lambda _it: self._activate_current())
        root.addWidget(self.list_w, 1)

        border = str(tokens.get("accent", "#38BDF8"))
        bg = str(tokens.get("surface", "#0E254C"))
        self.setStyleSheet(f"QDialog {{ background: {bg}; border: 2px solid {border}; border-radius: 10px; }}")
        self._apply_filter("")
        self.search.setFocus()

    def _apply_filter(self, text: str) -> None:
        q = text.strip().lower()
        self.list_w.clear()
        self._filtered = [e for e in self._entries if (not q or q in e[0].lower() or q in e[1].lower())]
        for title, category, _fn in self._filtered:
            self.list_w.addItem(QListWidgetItem(f"[{category}]  {title}"))
        if self.list_w.count() > 0:
            self.list_w.setCurrentRow(0)

    def _activate_current(self) -> None:
        row = self.list_w.currentRow()
        if 0 <= row < len(self._filtered):
            fn = self._filtered[row][2]
            self.accept()
            fn()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Down:
            self.list_w.setCurrentRow(min(self.list_w.count() - 1, self.list_w.currentRow() + 1))
            return
        if e.key() == Qt.Key.Key_Up:
            self.list_w.setCurrentRow(max(0, self.list_w.currentRow() - 1))
            return
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(e)


class GameNavDeck(QFrame):
    """Action Bar modular com chave liga-desliga para abrir recursos do conhecimento somente sob demanda, em nova aba."""

    def __init__(
        self,
        *,
        tabs: QTabWidget,
        on_cycle_skin: Callable[[int], None],
        on_toggle_focus: Callable[[], None],
        on_toggle_drawer: Callable[[str], None],
        on_toggle_knowledge: Callable[[bool], None] | None = None,
        on_open_module: Callable[[str, bool], None] | None = None,
        on_close_current_module: Callable[[], None] | None = None,
        get_knowledge_catalog: Callable[[], list[tuple[str, str, bool]]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("motorCard")
        self._tabs = tabs
        self._on_cycle_skin = on_cycle_skin
        self._on_toggle_focus = on_toggle_focus
        self._on_toggle_drawer = on_toggle_drawer
        self._on_toggle_knowledge = on_toggle_knowledge
        self._on_open_module = on_open_module
        self._on_close_current_module = on_close_current_module
        self._get_knowledge_catalog = get_knowledge_catalog

        self._tokens: dict[str, Any] = {}
        self._last_badge: dict[str, Any] = {"code": "VAZIO", "color_key": "muted", "detail": ""}
        self._native_tabs_visible = False
        self._station_btns: list[QPushButton] = []
        self._station_indices: list[int] = []
        self._optional_tab_labels: set[str] = set()
        self._attached = False
        self._syncing_switch = False

        hl = QHBoxLayout(self)
        hl.setContentsMargins(8, 4, 8, 4)
        hl.setSpacing(6)

        self._stations_box = QHBoxLayout()
        self._stations_box.setSpacing(5)
        hl.addLayout(self._stations_box)

        # Chave física liga-desliga + seletor de áreas do conhecimento
        self.sw_knowledge = ToggleSwitch("Conhecimento", False)
        self.sw_knowledge.setToolTip(
            "Liga/Desliga módulos extras da área do conhecimento (Stack, Imagem, Epistêmico, Knobs, Microseeds, Avançado) em abas de tela cheia."
        )
        self.sw_knowledge.toggled.connect(self._handle_knowledge_switch)
        hl.addWidget(self.sw_knowledge)

        self.btn_knowledge_menu = QPushButton("🧩 Áreas ▾")
        self.btn_knowledge_menu.setToolTip("Escolher qual recurso do conhecimento abrir em nova aba de tela cheia")
        self.btn_knowledge_menu.clicked.connect(self.open_knowledge_menu)
        hl.addWidget(self.btn_knowledge_menu)

        self.btn_close_module = QPushButton("✕ Fechar Aba")
        self.btn_close_module.setToolTip("Fechar a aba de conhecimento atual e voltar ao cockpit")
        self.btn_close_module.setVisible(False)
        self.btn_close_module.clicked.connect(
            lambda: self._on_close_current_module() if self._on_close_current_module else None
        )
        hl.addWidget(self.btn_close_module)

        self.btn_palette = QPushButton("⌘ Arsenal (Ctrl+K)")
        self.btn_palette.setToolTip("Buscar e abrir qualquer módulo ou comando (Ctrl+K)")
        self.btn_palette.clicked.connect(self.open_command_palette)
        hl.addWidget(self.btn_palette)

        hl.addStretch(1)

        self.state_led = QLabel("● VAZIO")
        self.state_led.setToolTip("Estado operacional atual do MOTOR_HOME")
        hl.addWidget(self.state_led)

        self.btn_focus = QPushButton("🎯 Foco")
        self.btn_focus.setToolTip("Alternar Modo Foco Limpo (Esc fecha drawers)")
        self.btn_focus.clicked.connect(self._on_toggle_focus)
        hl.addWidget(self.btn_focus)

        self.btn_native_tabs = QPushButton("▤ Abas")
        self.btn_native_tabs.setCheckable(True)
        self.btn_native_tabs.setChecked(False)
        self.btn_native_tabs.setToolTip("Exibir/ocultar abas nativas (Ctrl+Shift+T)")
        self.btn_native_tabs.toggled.connect(self.set_native_tabs_visible)
        hl.addWidget(self.btn_native_tabs)

        self._tabs.currentChanged.connect(lambda _i: self._highlight_active())
        self._bind_shortcuts()

    def _bind_shortcuts(self) -> None:
        host = self.parentWidget() or self
        sc_k = QShortcut(QKeySequence("Ctrl+K"), host)
        sc_k.activated.connect(self.open_command_palette)

        sc_t = QShortcut(QKeySequence("Ctrl+Shift+T"), host)
        sc_t.activated.connect(lambda: self.btn_native_tabs.setChecked(not self.btn_native_tabs.isChecked()))

        for slot in range(1, 7):
            sc = QShortcut(QKeySequence(f"Ctrl+{slot}"), host)
            sc.activated.connect(lambda s=slot - 1: self._activate_slot(s))

    def _handle_knowledge_switch(self, enabled: bool) -> None:
        if self._syncing_switch:
            return
        if self._on_toggle_knowledge:
            self._on_toggle_knowledge(bool(enabled))
        elif enabled:
            self.open_knowledge_menu()

    def set_knowledge_switch_state(self, enabled: bool, active_count: int = 0) -> None:
        self._syncing_switch = True
        try:
            self.sw_knowledge.setChecked(bool(enabled), emit_signal=False)
        finally:
            self._syncing_switch = False
        self.btn_knowledge_menu.setText(f"🧩 Áreas ({active_count}) ▾" if active_count > 0 else "🧩 Áreas ▾")

    def open_knowledge_menu(self) -> None:
        menu = QMenu(self)
        items = self._get_knowledge_catalog() if self._get_knowledge_catalog else []
        if not items:
            act_empty = QAction("Nenhum módulo extra registrado", menu)
            act_empty.setEnabled(False)
            menu.addAction(act_empty)
        else:
            for key, label, is_active in items:
                act = QAction(label, menu)
                act.setCheckable(True)
                act.setChecked(bool(is_active))
                act.triggered.connect(
                    lambda checked, k=key: self._on_open_module(k, bool(checked)) if self._on_open_module else None
                )
                menu.addAction(act)
            if any(a for _, _, a in items):
                menu.addSeparator()
                act_off = QAction("⏻ Fechar Todos os Módulos Extras", menu)
                act_off.triggered.connect(
                    lambda: self._on_toggle_knowledge(False) if self._on_toggle_knowledge else None
                )
                menu.addAction(act_off)

        pos = self.btn_knowledge_menu.mapToGlobal(QPoint(0, self.btn_knowledge_menu.height()))
        menu.exec(pos)

    def attach_above_tabs(self) -> None:
        if self._attached:
            return
        self._tabs.tabBar().hide()
        parent = self._tabs.parentWidget()
        layout = parent.layout() if parent is not None else None
        if layout is not None:
            idx = layout.indexOf(self._tabs)
            if idx >= 0 and hasattr(layout, "insertWidget"):
                layout.insertWidget(idx, self)
                self._attached = True
        self.sync_tabs()

    def set_native_tabs_visible(self, visible: bool) -> None:
        self._native_tabs_visible = bool(visible)
        self._tabs.tabBar().setVisible(self._native_tabs_visible)

    def _activate_slot(self, slot: int) -> None:
        if 0 <= slot < len(self._station_indices):
            self._tabs.setCurrentIndex(self._station_indices[slot])

    def sync_tabs(
        self,
        max_slots: int = 4,
        knowledge_enabled: bool = False,
        optional_labels: set[str] | None = None,
        active_optional_count: int = 0,
    ) -> None:
        if not self._native_tabs_visible:
            self._tabs.tabBar().hide()
        if optional_labels is not None:
            self._optional_tab_labels = set(optional_labels)
        self.set_knowledge_switch_state(knowledge_enabled, active_optional_count)

        while self._stations_box.count():
            item = self._stations_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._station_btns.clear()
        self._station_indices.clear()

        count = self._tabs.count()
        visible_slots = min(max(count, 1), max(max_slots, 3 + min(3, active_optional_count)))
        for idx in range(visible_slots):
            raw_title = (
                self._tabs.tabText(idx)
                .replace("MOTOR_HOME", "Cockpit")
                .replace("Palco & Copiar", "Palco")
            )
            short_title = raw_title if len(raw_title) <= 18 else (raw_title[:16] + "…")
            btn = QPushButton(_esc_qt(f"[{idx + 1}] {short_title}"))
            btn.setCheckable(True)
            btn.setToolTip(f"{self._tabs.tabText(idx)} (Atalho: Ctrl+{idx + 1})")
            btn.clicked.connect(lambda _ch=False, i=idx: self._tabs.setCurrentIndex(i))
            self._stations_box.addWidget(btn)
            self._station_btns.append(btn)
            self._station_indices.append(idx)

        hidden_extra = 0
        if self._get_knowledge_catalog:
            hidden_extra = sum(1 for _k, _l, act in self._get_knowledge_catalog() if not act)
        self.btn_palette.setText(
            f"⌘ +{hidden_extra} Sob Demanda (Ctrl+K)" if hidden_extra > 0 else "⌘ Comandos (Ctrl+K)"
        )
        self._highlight_active()

    def _highlight_active(self) -> None:
        cur = self._tabs.currentIndex()
        for btn, idx in zip(self._station_btns, self._station_indices):
            btn.blockSignals(True)
            btn.setChecked(idx == cur)
            btn.blockSignals(False)
        cur_txt = self._tabs.tabText(cur) if 0 <= cur < self._tabs.count() else ""
        self.btn_close_module.setVisible(cur_txt in self._optional_tab_labels)

    def update_state_badge(self, badge: dict[str, Any] | None) -> None:
        if badge is not None:
            self._last_badge = dict(badge)
        b = self._last_badge
        code = str(b.get("code", "VAZIO"))
        ck = str(b.get("color_key", "muted"))
        detail = str(b.get("detail", ""))
        col = str(self._tokens.get(ck, "#94A3B8"))
        bg = str(self._tokens.get("bg_deep", "#040B1A"))
        self.state_led.setText(f"● {code}")
        self.state_led.setToolTip(detail or code)
        self.state_led.setStyleSheet(
            f"color: {col}; background: {bg}; border: 1px solid {col}; "
            f"border-radius: 6px; padding: 2px 8px; font-weight: 900;"
        )

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens)
        self.sw_knowledge.apply_tokens(tokens)
        self.update_state_badge(None)

    def open_command_palette(self) -> None:
        entries: list[tuple[str, str, Callable[[], None]]] = []
        for idx in range(self._tabs.count()):
            title = self._tabs.tabText(idx)
            entries.append((title, "ABERTA", lambda i=idx: self._tabs.setCurrentIndex(i)))
        if self._get_knowledge_catalog and self._on_open_module:
            for key, label, is_active in self._get_knowledge_catalog():
                if not is_active:
                    entries.append((label, "ABRIR EM ABA", lambda k=key: self._on_open_module(k, True)))
                else:
                    entries.append((f"Fechar {label}", "FECHAR ABA", lambda k=key: self._on_open_module(k, False)))
        entries.extend([
            ("Alternar Rack Analógico (F1)", "COCKPIT", lambda: (self._tabs.setCurrentIndex(0), self._on_toggle_drawer("left"))),
            ("Alternar Lentes & Sistema (F2)", "COCKPIT", lambda: (self._tabs.setCurrentIndex(0), self._on_toggle_drawer("right"))),
            ("Alternar Câmera & Skin (F3)", "COCKPIT", lambda: (self._tabs.setCurrentIndex(0), self._on_toggle_drawer("top"))),
            ("Modo Foco Limpo (Esc)", "COCKPIT", self._on_toggle_focus),
            ("Próxima Skin", "VISUAL", lambda: self._on_cycle_skin(1)),
            ("Skin Anterior", "VISUAL", lambda: self._on_cycle_skin(-1)),
            ("Alternar Abas Nativas (Ctrl+Shift+T)", "SISTEMA", lambda: self.btn_native_tabs.setChecked(not self.btn_native_tabs.isChecked())),
        ])
        dlg = GameCommandPalette(entries, self._tokens, parent=self.window())
        dlg.exec()
