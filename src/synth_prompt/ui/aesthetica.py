"""Canonical desktop design system; independent of the semantic compiler."""
from synth_prompt.ui.skin_manager import list_skins

CANONICAL = ("natura", "poiesis", "noir")
LEGACY = {
    "cyber_glass": "natura", "sage_neuro": "natura", "nocturne_calm": "natura",
    "atelier_amber": "poiesis", "winamp_classic_98": "poiesis", "phosphor_crt": "poiesis",
    "paper_daylight": "noir", "brutalist_mono": "noir", "high_contrast_flat": "noir",
    "crimson_audit": "noir",
}


def canonical_skin(value):
    return value if value in CANONICAL else LEGACY.get(value, "natura")


def studio_skins():
    skins = list_skins()
    return {sid: skins[sid] for sid in CANONICAL}


def polish_tokens(t):
    """Neutral structural borders even when foreground high contrast is enabled."""
    t = dict(t)
    sid = t.get("id", t.get("skin_id"))
    borders = {"natura": "#536b66", "poiesis": "#52768b", "noir": "#827e76"}
    t["border"] = borders.get(sid, t["border"])
    t["border_w"] = 1
    t["radius_px"] = 2 if sid == "noir" else 5
    return t


def chrome_qss(t):
    bg, surface, alt = (t[k] for k in ("bg_deep", "surface", "surface_alt"))
    fg, muted, border, accent, on = (t[k] for k in ("text", "muted", "border", "accent", "accent_fg"))
    # Flat navigation; stronger contrast for focus and actionable state only.
    return f"""
QFrame#skinBar, QFrame#motorCard, QFrame#blueGlassPanel {{ background: {surface}; border: none; border-radius: 4px; }}
QFrame#blueGlassCard {{ background: {surface}; border: 1px solid {border}; border-radius: 5px; }}
QFrame#aestheticaChrome {{ background: {surface}; border: none; }}
QMenuBar {{ background: {surface}; color: {fg}; padding: 0px 4px; border: none; }}
QMenuBar::item {{ background: transparent; padding: 5px 11px; }}
QMenuBar::item:selected {{ background: {alt}; color: {fg}; }}
QMenu {{ background: {surface}; color: {fg}; border: 1px solid {border}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; }}
QMenu::item:selected {{ background: {accent}; color: {on}; }}
QToolBar#aestheticaTools {{ background: {surface}; border: none; spacing: 4px; padding: 2px; }}
QToolBar#aestheticaTools QToolButton {{ background: transparent; color: {fg}; border: 1px solid transparent; border-radius: 4px; padding: 5px 9px; }}
QToolBar#aestheticaTools QToolButton:hover {{ background: {alt}; }}
QToolBar#aestheticaTools QToolButton:focus {{ border: 1px solid {accent}; }}
QPushButton {{ border: 1px solid transparent; font-weight: 500; }}
QPushButton:hover {{ border: 1px solid {border}; }}
QPushButton:focus {{ border: 1px solid {accent}; }}
QPushButton:checked, QPushButton#articulateBtn {{ background: {accent}; color: {on}; border: 1px solid {accent}; font-weight: 700; }}
QPushButton#dockCopyBtn {{ background: #087e60; color: #ffffff; border: 1px solid #087e60; font-weight: 700; }}
QPushButton#dockCopyBtn:hover {{ background: #09694f; }}
QPushButton#dockCopyBtn:disabled {{ background: {surface}; color: {muted}; border: 1px solid {border}; }}
QPushButton#articulateBtn:disabled {{ background: {surface}; color: {muted}; border: 1px solid {border}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ border: none; background: {surface}; color: {muted}; padding: 6px 11px; }}
QTabBar::tab:selected {{ background: {bg}; color: {fg}; border-bottom: 2px solid {accent}; }}
QLineEdit, QComboBox, QSpinBox {{ border: 1px solid {border}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {accent}; }}
QPlainTextEdit {{ font-family: DejaVu Sans Mono, monospace; }}
"""


def build_studio_chrome(shell):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QAction, QActionGroup
    from PyQt6.QtWidgets import (QFrame, QVBoxLayout, QMenuBar, QToolBar, QLabel,
                                 QComboBox, QSizePolicy, QWidget, QStyle, QHBoxLayout)
    bar = QFrame()
    bar.setObjectName("aestheticaChrome")
    layout = QVBoxLayout(bar)
    layout.setContentsMargins(4, 0, 4, 0)
    layout.setSpacing(0)
    menubar = QMenuBar(bar)
    menubar.setNativeMenuBar(False)
    layout.addWidget(menubar)
    toolbar = QToolBar(bar)
    toolbar.setObjectName("aestheticaTools")
    toolbar.setMovable(False)
    toolbar.setFloatable(False)
    toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    # Separate the persona label from QToolBar's fixed-size widget actions.
    toolrow = QHBoxLayout()
    toolrow.setContentsMargins(0, 0, 0, 0)
    toolrow.setSpacing(4)
    toolbar.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
    toolrow.addWidget(toolbar)
    layout.addLayout(toolrow)
    workspace_actions = []

    def action(menu, text, callback, icon=None, hint="", workspace=False):
        a = QAction(text, bar)
        if icon is not None:
            a.setIcon(bar.style().standardIcon(icon))
        if hint:
            a.setToolTip(hint)
        a.triggered.connect(lambda _checked=False: callback())
        menu.addAction(a)
        if workspace:
            workspace_actions.append(a)
        return a

    file = menubar.addMenu("&Arquivo")
    open_a = action(file, "Abrir…", shell._open_project_dialog, QStyle.StandardPixmap.SP_DialogOpenButton, "Ctrl+O")
    save_a = action(file, "Salvar", lambda: shell._save_project_dialog(save_as=False), QStyle.StandardPixmap.SP_DialogSaveButton, "Ctrl+S", workspace=True)
    action(file, "Salvar como…", lambda: shell._save_project_dialog(save_as=True), workspace=True)
    file.addSeparator()
    action(file, "Criar SavePoint…", shell._create_checkpoint_dialog, workspace=True)
    action(file, "Restaurar SavePoint…", shell._restore_checkpoint_dialog, workspace=True)
    file.addSeparator()
    action(file, "Importar família…", shell._import_zip_dialog)
    action(file, "Exportar família…", shell._export_zip_dialog)
    action(file, "Exportar JOB de auditoria (.zip)…", shell._export_synth_job, workspace=True)
    action(file, "Exportar JOB de execução (.zip)…", lambda: shell._export_synth_job(execute=True), workspace=True)
    action(file, "Exportar JOB de execução (.txt)…", lambda: shell._export_synth_job(execute=True, portable=True), workspace=True)
    action(file, "Exportar JOB de auditoria (.txt)…", lambda: shell._export_synth_job(portable=True), workspace=True)

    # SYNTH_SHELL_QA_V1: native close path, available on all pages.
    file.addSeparator()
    quit_a = action(file, "Sair", shell.close)
    quit_a.setShortcut("Ctrl+Q")
    quit_a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)

    edit = menubar.addMenu("&Editar")
    action(edit, "Editar tarefa / Intent", shell._focus_intent_editor, workspace=True)
    action(edit, "Copiar prompt", shell._copy_final_prompt, hint="Ctrl+Enter", workspace=True)
    action(edit, "Colar contexto", shell._pull_clipboard_to_knobs, workspace=True)
    action(edit, "Limpar prompt", shell._clear_prompt_all, workspace=True)
    action(edit, "Restaurar baseline", shell._reset_knobs_to_taxon_baseline, workspace=True)

    # Independent of persona: accessible even on the taxonomy page.
    from synth_prompt.ui.output_preferences import xclip_enabled, set_xclip_enabled
    edit.addSeparator()
    xclip_a = QAction("Incluir captura de logs via xclip", bar)
    xclip_a.setCheckable(True)
    xclip_a.setChecked(xclip_enabled())
    xclip_a.setToolTip("Incluir instrução condicional de captura de diagnósticos Linux/X11 nos prompts e JOBs.")
    def update_xclip(checked):
        from PyQt6.QtWidgets import QMessageBox
        try:
            set_xclip_enabled(checked)
        except OSError as exc:
            xclip_a.blockSignals(True)
            xclip_a.setChecked(xclip_enabled())
            xclip_a.blockSignals(False)
            QMessageBox.warning(shell, "Preferência xclip", str(exc))
            return
        studio = getattr(shell, "studio", None)
        if studio is not None and not getattr(shell, "_prompt_cleared", False):
            studio.recompile_prompt(auto_copy=False)
        print(f"[SYNTH] xclip output policy: {'on' if checked else 'off'}", flush=True)
    xclip_a.toggled.connect(update_xclip)
    edit.addAction(xclip_a)

    view = menubar.addMenu("E&xibir")
    console_a = action(view, "Console e Logs (F12)", shell._toggle_runtime_console)
    console_a.setCheckable(True)
    console_a.setChecked(not shell.runtime_console.isHidden())
    shell.runtime_console.visibility_changed.connect(console_a.setChecked)
    view.addSeparator()
    appearance = view.addMenu("Aparência")
    group = QActionGroup(bar)
    group.setExclusive(True)
    skin_actions = {}
    for sid, desc in shell._skins.items():
        a = action(appearance, desc.name, lambda s=sid: shell._select_skin_global(s))
        a.setCheckable(True)
        group.addAction(a)
        skin_actions[sid] = a
    appearance.aboutToShow.connect(lambda: skin_actions[shell._selected_skin].setChecked(True))
    hud = view.addMenu("Escala HUD")
    hud_group = QActionGroup(bar)
    hud_actions = {}
    for sid, label in (("compacto", "Compacta"), ("padrao", "Padrão"), ("expandido", "Expandida")):
        a = action(hud, label, lambda s=sid: shell._set_hud_size(s))
        a.setCheckable(True)
        hud_group.addAction(a)
        hud_actions[sid] = a
    hud.aboutToShow.connect(lambda: hud_actions.get(shell._hud_size, hud_actions["padrao"]).setChecked(True))
    # Retain established attribute protocol: QAction supports checked/text/blockSignals.
    shell.btn_studio_ui_mode = QAction("Modo visual", bar)
    shell.btn_studio_ui_mode.setCheckable(True)
    shell.btn_studio_ui_mode.setChecked(shell._ui_mode == "visual")
    shell.btn_studio_ui_mode.triggered.connect(lambda _checked: shell._toggle_studio_ui_mode())
    view.addAction(shell.btn_studio_ui_mode)
    contrast = QAction("Alto contraste", bar)
    contrast.setCheckable(True)
    contrast.triggered.connect(shell._set_high_contrast)
    view.aboutToShow.connect(lambda: contrast.setChecked(shell._high_contrast))
    view.addAction(contrast)

    persona = menubar.addMenu("&Persona")
    # SYNTH_PERSONA_PLUGINS_V1
    from synth_prompt.ui.persona_plugin_manager import open_manager
    action(persona, "Gerenciar plugins…", lambda: open_manager(shell))
    tax_a = action(persona, "Taxonomia", lambda: shell.stack.setCurrentIndex(0))
    tools = menubar.addMenu("&Ferramentas")
    action(tools, "Atlas", shell._focus_atlas_tab, workspace=True)
    action(tools, "Inquisidor", shell._open_inquisitor_direct)
    action(tools, "Knobs e listas", shell._focus_knobs_tab, workspace=True)
    for key, label in (("microseeds", "Microseeds e design"), ("stack", "Stack e comandos"), ("image", "Imagem")):
        action(tools, label, lambda k=key: shell._open_module_fullscreen(k), workspace=True)
    action(tools, "Arsenal de comandos", lambda: shell._game_deck.open_command_palette(), hint="Ctrl+K", workspace=True)

    window = menubar.addMenu("&Janela")
    cockpit_a = action(window, "Cockpit", shell._show_cockpit)
    action(window, "Saída", lambda: shell.workspace_tabs.setCurrentWidget(shell._stage_tab), workspace=True)
    action(window, "Rack analógico", lambda: shell._motor_home_tab.toggle_drawer("left"), hint="F1", workspace=True)
    action(window, "Lentes epistêmicas", lambda: shell._motor_home_tab.toggle_drawer("right"), hint="F2", workspace=True)
    action(window, "Câmera e aparência", lambda: shell._motor_home_tab.toggle_drawer("top"), hint="F3", workspace=True)
    action(window, "Modo foco", lambda: shell._motor_home_tab.toggle_focus_mode(), workspace=True)
    shell.btn_all_modules = QAction("Todos os módulos", bar)
    shell.btn_all_modules.setCheckable(True)
    shell.btn_all_modules.toggled.connect(shell._on_toggle_all_modules)
    window.addAction(shell.btn_all_modules)
    workspace_actions.append(shell.btn_all_modules)
    # SYNTH_PERSONA_SURFACE_V1: real windowed mode, retaining fullscreen startup.
    def restore_window():
        shell.showNormal()

    def toggle_fullscreen():
        if shell.isFullScreen():
            restore_window()
        else:
            shell.showFullScreen()

    action(window, "Restaurar janela", restore_window)
    action(window, "Maximizar janela", shell.showMaximized)

    fullscreen = action(window, "Alternar tela cheia (F11)", toggle_fullscreen)
    fullscreen.setShortcut("F11")
    fullscreen.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    help_menu = menubar.addMenu("A&juda")
    action(help_menu, "Manual", shell._open_manual_dialog)
    action(help_menu, "Tutorial", shell._open_tutorial_popup)

    toolbar.addAction(tax_a)
    toolbar.addAction(cockpit_a)
    toolbar.addSeparator()
    toolbar.addAction(open_a)
    toolbar.addAction(save_a)
    toolbar.addSeparator()
    class PersonaLabel(QLabel):
        # Responsive elision, with full name always available via tooltip.
        def setText(self, text):
            self._full_text = str(text)
            self._fit()
        def _fit(self):
            text = getattr(self, "_full_text", "")
            width = max(0, self.contentsRect().width() - 20)
            super().setText(self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width))
        def resizeEvent(self, event):
            super().resizeEvent(event)
            self._fit()

    shell.top_taxon_lbl = PersonaLabel(bar)
    shell.top_taxon_lbl.setObjectName("topTaxonBadge")
    shell.top_taxon_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    shell.top_taxon_lbl.setMinimumWidth(0)
    shell.top_taxon_lbl.setText("Persona")
    toolrow.addWidget(shell.top_taxon_lbl, 1)
    # SYNTH_STARTUP_V1: persistent, unobtrusive help on every page.
    from PyQt6.QtWidgets import QToolButton
    help_btn = QToolButton(bar)
    help_btn.setText("?")
    help_btn.setAccessibleName("Abrir tutorial")
    help_btn.setToolTip("Abrir tutorial do SYNTH")
    help_btn.setAutoRaise(True)
    help_btn.setFixedSize(28, 28)
    help_btn.clicked.connect(shell._open_tutorial_popup)
    toolrow.addWidget(help_btn)
    # SYNTH_FINAL_CHROME_V1: familiar, icon-only window controls.
    from PyQt6.QtCore import QObject, QEvent, QSize
    def window_control(name, tip, callback):
        button = QToolButton(bar)
        button.setObjectName(name)
        button.setAccessibleName(tip)
        button.setToolTip(tip)
        button.setAutoRaise(True)
        button.setFixedSize(32, 30)
        button.setIconSize(QSize(16, 16))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.clicked.connect(callback)
        toolrow.addWidget(button)
        return button

    minimize_btn = window_control("globalMinimizeButton", "Minimizar janela", shell.showMinimized)
    minimize_btn.setIcon(bar.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarMinButton))
    shell._global_minimize_button = minimize_btn
    def maximize_or_restore():
        if shell.isFullScreen() or shell.isMaximized():
            restore_window()
        else:
            shell.showMaximized()
    window_btn = window_control("globalWindowButton", "Maximizar / restaurar janela", maximize_or_restore)
    shell._global_window_button = window_btn
    def sync_window_icon():
        expanded = shell.isFullScreen() or shell.isMaximized()
        icon = QStyle.StandardPixmap.SP_TitleBarNormalButton if expanded else QStyle.StandardPixmap.SP_TitleBarMaxButton
        tip = "Restaurar janela redimensionável" if expanded else "Maximizar janela"
        window_btn.setIcon(bar.style().standardIcon(icon))
        window_btn.setToolTip(tip)
        window_btn.setAccessibleName(tip)
    class WindowStateObserver(QObject):
        def eventFilter(self, obj, event):
            from PyQt6 import sip
            if event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.StyleChange) and not any(sip.isdeleted(w) for w in (shell, bar, window_btn)):
                sync_window_icon()
            return False
    shell._window_state_observer = WindowStateObserver(bar)
    shell.installEventFilter(shell._window_state_observer)
    sync_window_icon()
    close_btn = QToolButton(bar)
    close_btn.setObjectName("globalCloseButton")
    # SYNTH_HG_POLISH_V3
    close_btn.setText("")
    close_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
    close_btn.setIcon(bar.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton))
    close_btn.setIconSize(QSize(16, 16))
    close_btn.setAccessibleName("Fechar SYNTH Studio")
    close_btn.setToolTip("Fechar SYNTH Studio (Ctrl+Q)")
    close_btn.setFixedSize(32, 30)
    close_btn.setStyleSheet("QToolButton { background: transparent; border: 1px solid transparent; font-size: 13px; padding: 0; } QToolButton:hover { background: #a62d3b; color: white; border-radius: 4px; } QToolButton:pressed { background: #78232e; color: white; } QToolButton:focus { border: 1px solid #a62d3b; }")
    close_btn.clicked.connect(shell.close)
    toolrow.addWidget(close_btn)
    shell._global_close_button = close_btn
    def sync_workspace_actions(index):
        for a in workspace_actions:
            a.setEnabled(index == 1)
    shell.stack.currentChanged.connect(sync_workspace_actions)
    sync_workspace_actions(shell.stack.currentIndex())
    # Keep legacy synchronizers intact; the menus are the only visible selectors here.
    shell.top_hud_combo = QComboBox(bar)
    for sid, label in (("compacto", "P"), ("padrao", "M"), ("expandido", "G")):
        shell.top_hud_combo.addItem(label, sid)
    shell.top_hud_combo.currentIndexChanged.connect(shell._on_top_hud_changed)
    shell.top_hud_combo.hide()
    shell.top_skin_combo = QComboBox(bar)
    for sid, desc in shell._skins.items():
        shell.top_skin_combo.addItem(desc.name, sid)
    shell.top_skin_combo.currentIndexChanged.connect(shell._on_top_skin_changed)
    shell.top_skin_combo.hide()
    return bar
