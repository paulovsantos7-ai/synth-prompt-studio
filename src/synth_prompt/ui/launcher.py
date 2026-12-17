"""Menu Inicial + Workspace Limpo em 6 Abas + Palco Visual p5.js (SYNTH-PROMPT v0.7.0)."""
from __future__ import annotations

import argparse
import os
import sys

from synth_prompt.core.profiles import (
    DEFAULT_APP_MODE,
    EXPERIMENTAL_RISK_PHRASE,
    EXPERIMENTAL_RISK_SHA256,
    MODE_SPECS,
    PERF_PROFILES,
    RuntimeSettings,
    get_mode_spec,
    get_perf_profile,
    load_runtime_settings,
    save_runtime_settings,
    verify_risk_ack,
)
from synth_prompt.system.clipboard import copy_text
from synth_prompt.system.dual_clipboard import (
    SLOTS_CACHE_FILE,
    DualClipboardRing,
    check_x11_secret_hint,
    paste_slot_x11,
)
from synth_prompt.ui.skin_manager import (
    list_skins,
    load_skin_qss,
    resolve_icons_dir,
)
from synth_prompt.ui.visibility_theme import build_visibility_qss

APP_VERSION = "0.8.0"


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="synth-prompt", description="SYNTH-PROMPT Studio v0.7")
    parser.add_argument("--version", action="store_true", help="Exibe a versão e encerra")
    parser.add_argument("--mode", choices=tuple(MODE_SPECS.keys()), default=None)
    parser.add_argument("--perf", choices=tuple(PERF_PROFILES.keys()), default=None)
    parser.add_argument("--skin", default=None)
    parser.add_argument("--no-launcher", action="store_true")
    parser.add_argument("--paste-slot", type=int, choices=(1, 2), default=None)
    parser.add_argument("--wipe-clip", action="store_true")
    return parser.parse_args(argv)


def _detect_clipboard_label() -> str:
    if os.environ.get("WAYLAND_DISPLAY"):
        return "⚡ COPIAR PARA CLIPBOARD / WAYLAND  (Ctrl+Enter)"
    if sys.platform == "darwin":
        return "⚡ COPIAR PARA PBCOPY  (Ctrl+Enter)"
    if sys.platform.startswith("win"):
        return "⚡ COPIAR PARA CLIPBOARD  (Ctrl+Enter)"
    return "⚡ COPIAR PARA CLIPBOARD / X11  (Ctrl+Enter)"


def _run_headless_cli(args: argparse.Namespace) -> int | None:
    if args.version:
        print(f"synth-prompt {APP_VERSION}")
        return 0
    if args.wipe_clip:
        DualClipboardRing(cache_file=SLOTS_CACHE_FILE).clear()
        print("[OK] Cache do Ultra Copy Cat zerado.")
        return 0
    if args.paste_slot is not None:
        settings = load_runtime_settings()
        if not settings.experimental.is_armed():
            print("Erro: Ultra Copy Cat desarmado em ~/.config/synth-prompt/runtime.json.", file=sys.stderr)
            return 2
        text = DualClipboardRing.load_cached_slot(args.paste_slot, SLOTS_CACHE_FILE)
        if not text:
            print(f"Slot v{args.paste_slot} vazio.", file=sys.stderr)
            return 1
        v1_restore = DualClipboardRing.load_cached_slot(1, SLOTS_CACHE_FILE) if args.paste_slot == 2 else None
        paste_slot_x11(text, v1_restore)
        return 0
    return None


def launch_app(argv: list[str] | None = None) -> None:
    args = parse_cli_args(argv)
    early_rc = _run_headless_cli(args)
    if early_rc is not None:
        raise SystemExit(early_rc)

    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QImage, QKeySequence, QShortcut
    from PyQt6.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QFrame,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QStackedWidget,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )

    from synth_prompt.core.clipboard_image import ImageClipboardFilter
    from synth_prompt.ui.clean_stage import (
        CleanPromptStageTab,
        ImageStageTab,
        MicroseedsDesignTab,
    )
    from synth_prompt.ui.dev_stack_tab import DevStackCommandsTab
    from synth_prompt.ui.main_window import SynthPromptWindow
    from synth_prompt.ui.synth_deck import KnobsAndListsTab

    class SynthPromptShell(QWidget):
        def __init__(self, settings: RuntimeSettings, cli: argparse.Namespace) -> None:
            super().__init__()
            self.settings = settings
            self._selected_mode: str = cli.mode or settings.mode or DEFAULT_APP_MODE
            if self._selected_mode not in MODE_SPECS:
                self._selected_mode = DEFAULT_APP_MODE
            self._selected_perf: str = cli.perf or settings.perf_profile
            if self._selected_perf not in PERF_PROFILES:
                self._selected_perf = "ultra_leve"
            self._skins = list_skins()
            self._selected_skin: str = cli.skin or settings.skin
            if self._selected_skin not in self._skins and "cyber_glass" in self._skins:
                self._selected_skin = "cyber_glass"

            self.studio: SynthPromptWindow | None = None
            self.ring = DualClipboardRing(cache_file=SLOTS_CACHE_FILE)
            self._clip_connected = False
            self._idle_wipe_timer = QTimer(self)
            self._idle_wipe_timer.timeout.connect(self._panic_wipe)
            self._image_filter: ImageClipboardFilter | None = None
            self._prompt_cleared: bool = False
            self._active_stack_badge: str = ""
            self._font_scale_pct: int = 115
            self._high_contrast: bool = True

            self.setObjectName("launcherShell")
            self.setWindowTitle(f"SYNTH-PROMPT v{APP_VERSION} // Studio")
            self.resize(1460, 900)
            self.setMinimumSize(1020, 680)

            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            self.stack = QStackedWidget()
            root.addWidget(self.stack, 1)

            self._launcher_page = self._build_launcher_page()
            self._studio_host = QWidget()
            self._studio_layout = QVBoxLayout(self._studio_host)
            self._studio_layout.setContentsMargins(8, 6, 8, 6)
            self._studio_layout.setSpacing(6)

            # 1) Barra superior única e enxuta
            self._top_bar = self._build_studio_topbar()
            self._studio_layout.addWidget(self._top_bar)

            # 2) Fluxo principal dividido em 6 abas limpas e espaçosas
            self.workspace_tabs = QTabWidget()
            self.workspace_tabs.setDocumentMode(True)
            self._studio_layout.addWidget(self.workspace_tabs, 1)

            # 3) Dock inferior minimalista (Copiar / Limpar / Status sempre à mão)
            self._bottom_dock = self._build_bottom_dock()
            self._studio_layout.addWidget(self._bottom_dock)

            self.stack.addWidget(self._launcher_page)
            self.stack.addWidget(self._studio_host)

            # Atalho global Ctrl+Enter para copiar de qualquer aba
            sc_copy = QShortcut(QKeySequence("Ctrl+Return"), self)
            sc_copy.activated.connect(self._copy_final_prompt)
            sc_copy2 = QShortcut(QKeySequence("Ctrl+Enter"), self)
            sc_copy2.activated.connect(self._copy_final_prompt)

            self.apply_skin(self._selected_skin)
            self._sync_mode_cards()
            self._install_image_clipboard_filter()

            if cli.mode or cli.no_launcher or settings.skip_launcher:
                self._enter_studio()

        def _build_launcher_page(self) -> QWidget:
            page = QWidget()
            page.setObjectName("launcherPage")
            vbox = QVBoxLayout(page)
            vbox.setContentsMargins(36, 28, 36, 28)
            vbox.setSpacing(16)

            hdr = QLabel(f"◈ SYNTH-PROMPT v{APP_VERSION} — MENU INICIAL")
            hdr.setStyleSheet("font-size: 20px; font-weight: 800;")
            sub = QLabel(
                "Escolha o modo operacional (padrão: LAZY_BOY), skin estilo Winamp e perfil de sistema."
            )
            sub.setObjectName("launcherMuted")
            vbox.addWidget(hdr)
            vbox.addWidget(sub)

            cards_row = QHBoxLayout()
            cards_row.setSpacing(16)
            self._mode_cards: dict[str, QFrame] = {}
            for mode_id in ("lazy_boy", "ultra_paranoid"):
                spec = MODE_SPECS[mode_id]
                card = QFrame()
                card.setObjectName("modeCard")
                cv = QVBoxLayout(card)
                cv.setContentsMargins(18, 16, 18, 16)
                cv.setSpacing(8)
                badge = " [PADRÃO]" if mode_id == DEFAULT_APP_MODE else " [COMPLETO]"
                t = QLabel(f"{spec.title}{badge}")
                t.setStyleSheet("font-size: 16px; font-weight: 800;")
                d = QLabel(spec.tagline)
                d.setWordWrap(True)
                d.setObjectName("launcherMuted")
                meta = QLabel(
                    f"Auto-Copy: {'ON' if spec.auto_copy_default else 'OFF'} | "
                    f"SQLite: {spec.sqlite_sync} | "
                    f"Auditoria: {'FULL' if mode_id == 'ultra_paranoid' else 'OFF'}"
                )
                meta.setWordWrap(True)
                btn_pick = QPushButton(f"Selecionar {spec.title}")
                btn_pick.clicked.connect(lambda _=False, m=mode_id: self._pick_mode(m))
                cv.addWidget(t)
                cv.addWidget(d)
                cv.addWidget(meta)
                cv.addStretch()
                cv.addWidget(btn_pick)
                self._mode_cards[mode_id] = card
                cards_row.addWidget(card, 1)
            vbox.addLayout(cards_row)

            opts = QFrame()
            opts.setObjectName("skinBar")
            ov = QHBoxLayout(opts)
            ov.setContentsMargins(16, 12, 16, 12)
            ov.setSpacing(14)

            ov.addWidget(QLabel("🎨 Skin (Winamp):"))
            self.launcher_skin_combo = QComboBox()
            for sid, desc in self._skins.items():
                self.launcher_skin_combo.addItem(desc.name, sid)
            idx_s = self.launcher_skin_combo.findData(self._selected_skin)
            if idx_s >= 0:
                self.launcher_skin_combo.setCurrentIndex(idx_s)
            self.launcher_skin_combo.currentIndexChanged.connect(self._on_launcher_skin_changed)
            ov.addWidget(self.launcher_skin_combo, 1)

            ov.addWidget(QLabel("⚙ Sistema:"))
            self.launcher_perf_combo = QComboBox()
            for pid, pdata in PERF_PROFILES.items():
                self.launcher_perf_combo.addItem(str(pdata["label"]), pid)
            idx_p = self.launcher_perf_combo.findData(self._selected_perf)
            if idx_p >= 0:
                self.launcher_perf_combo.setCurrentIndex(idx_p)
            self.launcher_perf_combo.currentIndexChanged.connect(self._on_launcher_perf_changed)
            ov.addWidget(self.launcher_perf_combo, 1)
            vbox.addWidget(opts)

            exp_box = QFrame()
            exp_box.setObjectName("skinBar")
            exp_box.setStyleSheet("QFrame#skinBar { border: 2px solid #DC2626; }")
            ev = QVBoxLayout(exp_box)
            ev.setContentsMargins(16, 12, 16, 12)
            ev.setSpacing(8)
            warn = QLabel(
                "⚠ EXPERIMENTAL [ALTO RISCO] — Ultra Copy Cat (Dual-Slot v1/v2)\n"
                "Retém v1 (Ctrl+V) e v2 (Ctrl+Alt+V ou Ctrl+B). Fail-closed em MIME de senhas, cap 1 MiB/slot, auto-wipe 300s."
            )
            warn.setWordWrap(True)
            warn.setStyleSheet("color: #FCA5A5; font-weight: 700;")
            ev.addWidget(warn)

            exp_row = QHBoxLayout()
            self.exp_enable_chk = QCheckBox("Armar Ultra Copy Cat")
            self.exp_enable_chk.setChecked(self.settings.experimental.is_armed())
            self.exp_ack_input = QLineEdit()
            self.exp_ack_input.setPlaceholderText(f"Digite exatamente: {EXPERIMENTAL_RISK_PHRASE}")
            if self.settings.experimental.is_armed():
                self.exp_ack_input.setText(EXPERIMENTAL_RISK_PHRASE)
            self.exp_ctrl_b_chk = QCheckBox("Override Ctrl+B (conflita c/ tmux/VSCode)")
            self.exp_ctrl_b_chk.setChecked(self.settings.experimental.allow_ctrl_b_override)
            btn_arm = QPushButton("Aplicar Gate")
            btn_arm.clicked.connect(self._apply_experimental_gate)
            exp_row.addWidget(self.exp_enable_chk)
            exp_row.addWidget(self.exp_ack_input, 1)
            exp_row.addWidget(self.exp_ctrl_b_chk)
            exp_row.addWidget(btn_arm)
            ev.addLayout(exp_row)

            self.exp_status_lbl = QLabel(
                "Status: ARMADO" if self.settings.experimental.is_armed() else "Status: DESARMADO (seguro)"
            )
            self.exp_status_lbl.setObjectName("launcherMuted")
            ev.addWidget(self.exp_status_lbl)
            vbox.addWidget(exp_box)

            bot = QHBoxLayout()
            self.skip_launcher_chk = QCheckBox("Lembrar escolha e pular menu na próxima abertura")
            self.skip_launcher_chk.setChecked(self.settings.skip_launcher)
            btn_go = QPushButton("▶ INICIAR STUDIO")
            btn_go.setObjectName("launchPrimaryBtn")
            btn_go.setFixedHeight(44)
            btn_go.clicked.connect(self._enter_studio)
            bot.addWidget(self.skip_launcher_chk)
            bot.addStretch()
            bot.addWidget(btn_go)
            vbox.addStretch()
            vbox.addLayout(bot)
            return page

        def _build_studio_topbar(self) -> QFrame:
            bar = QFrame()
            bar.setObjectName("skinBar")
            hl = QHBoxLayout(bar)
            hl.setContentsMargins(10, 5, 10, 5)
            hl.setSpacing(8)

            btn_menu = QPushButton("⬅ Menu")
            btn_menu.clicked.connect(lambda: self.stack.setCurrentIndex(0))
            self.top_mode_lbl = QLabel("⚡ LAZY_BOY")
            self.top_mode_lbl.setStyleSheet("font-weight: 800;")

            self.top_skin_combo = QComboBox()
            for sid, desc in self._skins.items():
                self.top_skin_combo.addItem(desc.name, sid)
            self.top_skin_combo.currentIndexChanged.connect(self._on_top_skin_changed)

            self.top_perf_combo = QComboBox()
            for pid in PERF_PROFILES:
                self.top_perf_combo.addItem(pid.upper(), pid)
            self.top_perf_combo.currentIndexChanged.connect(self._on_top_perf_changed)

            self.top_zoom_combo = QComboBox()
            for pct, lbl in ((100, "🔍 100%"), (115, "🔍 115%"), (130, "🔍 130%")):
                self.top_zoom_combo.addItem(lbl, pct)
            self.top_zoom_combo.setCurrentIndex(1)
            self.top_zoom_combo.setToolTip("Escala global de fonte e botões")
            self.top_zoom_combo.currentIndexChanged.connect(self._on_zoom_changed)

            self.btn_high_contrast = QPushButton("👁️ Alto Contraste")
            self.btn_high_contrast.setCheckable(True)
            self.btn_high_contrast.setChecked(True)
            self.btn_high_contrast.toggled.connect(self._on_contrast_toggled)

            self.clip_badge = QLabel("CopyCat: OFF")
            self.clip_badge.setObjectName("launcherMuted")
            self.btn_swap_v2 = QPushButton("⇄ v1/v2")
            self.btn_swap_v2.clicked.connect(self._swap_slots)
            self.btn_paste_v2 = QPushButton("📋 v2")
            self.btn_paste_v2.clicked.connect(self._paste_v2_now)
            self.btn_wipe = QPushButton("🧹 Wipe")
            self.btn_wipe.clicked.connect(self._panic_wipe)

            hl.addWidget(btn_menu)
            hl.addWidget(self.top_mode_lbl)
            hl.addStretch()
            hl.addWidget(QLabel("Skin:"))
            hl.addWidget(self.top_skin_combo)
            hl.addWidget(QLabel("Perf:"))
            hl.addWidget(self.top_perf_combo)
            hl.addWidget(self.top_zoom_combo)
            hl.addWidget(self.btn_high_contrast)
            hl.addWidget(self.clip_badge)
            hl.addWidget(self.btn_swap_v2)
            hl.addWidget(self.btn_paste_v2)
            hl.addWidget(self.btn_wipe)
            return bar

        def _build_bottom_dock(self) -> QFrame:
            dock = QFrame()
            dock.setObjectName("skinBar")
            hl = QHBoxLayout(dock)
            hl.setContentsMargins(12, 5, 12, 5)
            hl.setSpacing(8)

            self.dock_status_lbl = QLabel("✨ Pronto — selecione nas abas e clique em Copiar.")
            self.dock_status_lbl.setStyleSheet("font-weight: 600;")

            btn_go_stage = QPushButton("✨ Palco Visual")
            btn_go_stage.clicked.connect(lambda: self.workspace_tabs.setCurrentIndex(0))

            btn_clear = QPushButton("🧹 Limpar")
            btn_clear.clicked.connect(self._clear_prompt_all)

            self.btn_dock_copy = QPushButton("⚡ COPIAR PROMPT (Ctrl+Enter)")
            self.btn_dock_copy.setStyleSheet(
                "QPushButton { font-weight: 800; padding: 5px 14px; "
                "background: #059669; color: #FFFFFF; border-radius: 6px; }"
                "QPushButton:hover { background: #10B981; }"
            )
            self.btn_dock_copy.clicked.connect(self._copy_final_prompt)

            hl.addWidget(self.dock_status_lbl, 1)
            hl.addWidget(btn_go_stage)
            hl.addWidget(btn_clear)
            hl.addWidget(self.btn_dock_copy)
            return dock

        def _build_workspace_tabs(self) -> None:
            if self.studio is None or self.workspace_tabs.count() > 0:
                return

            # Esconde o campo digitável 'Insira seu problema aqui' no studio avançado
            if hasattr(self.studio, "seed_input") and isinstance(self.studio.seed_input, QLineEdit):
                self.studio.seed_input.setPlaceholderText("")
                self.studio.seed_input.hide()
                for lbl in self.studio.findChildren(QLabel):
                    if "insira seu problema" in lbl.text().lower():
                        lbl.setText("🎛️ Eixo gerenciado nas abas Palco / Knobs & Listas")

            # Aba 1: Palco Visual Limpo (p5.js + Cartão HTML + Copiar & Limpar)
            self._stage_tab = CleanPromptStageTab(
                on_open_knobs=lambda: self.workspace_tabs.setCurrentIndex(1),
                on_pull_clipboard=self._pull_clipboard_to_knobs,
                on_copy_prompt=self._copy_final_prompt,
                on_clear_prompt=self._clear_prompt_all,
                parent=self.workspace_tabs,
            )

            # Aba 2: Rack de 8 Knobs + 4 Multi-Listas
            self._knobs_tab = KnobsAndListsTab(
                studio=self.studio,
                selector_bar=self._stage_tab.selector_bar,
                parent=self.workspace_tabs,
            )

            # Aba 3: 32 Microseeds + 22 Diretrizes de Design >lista<
            self._microseeds_tab = MicroseedsDesignTab(
                on_apply_text=self._apply_text_to_seed,
                parent=self.workspace_tabs,
            )

            # Aba 4: Ícones de Linguagem, Frameworks & Cola Comandos (Linux/Windows/macOS)
            self._dev_stack_tab = DevStackCommandsTab(
                on_inject_seed=self._apply_stack_or_cmd_to_seed,
                parent=self.workspace_tabs,
            )

            # Aba 5: Referência Visual (Ctrl+V / Ctrl+C)
            self._image_tab = ImageStageTab(
                on_paste_request=self._paste_image_now,
                on_copy_request=self._copy_image_now,
                on_attach_ref=lambda tag: self._apply_text_to_seed(tag, True),
                on_cleared=self._on_image_cleared,
                parent=self.workspace_tabs,
            )

            self.workspace_tabs.addTab(self._stage_tab, "✨ Palco & Copiar")
            self.workspace_tabs.addTab(self._knobs_tab, "🎛️ Knobs & Listas")
            self.workspace_tabs.addTab(self._microseeds_tab, "🌱 Microseeds & Design")
            self.workspace_tabs.addTab(self._dev_stack_tab, "💻 Stack & Comandos")
            self.workspace_tabs.addTab(self._image_tab, "🖼️ Imagem (Ctrl+V)")
            self.workspace_tabs.addTab(self.studio, "🎭 Avançado (Papéis & Auditoria)")

            if hasattr(self.studio, "output_edit"):
                self.studio.output_edit.textChanged.connect(self._on_studio_output_changed)

        def _on_studio_output_changed(self) -> None:
            if self.studio is None or not hasattr(self.studio, "output_edit"):
                return
            txt = self.studio.output_edit.toPlainText()
            if txt.strip():
                self._prompt_cleared = False
            self._sync_stage_from_studio()

        def _sync_stage_from_studio(self) -> None:
            if self.studio is None or not hasattr(self, "_stage_tab"):
                return
            raw_text = "" if self._prompt_cleared else (
                self.studio.output_edit.toPlainText() if hasattr(self.studio, "output_edit") else ""
            )
            knobs_vals = (
                {k: w.value() for k, w in self._knobs_tab.knobs.items()}
                if hasattr(self, "_knobs_tab")
                else {}
            )
            headline = self._stage_tab.selector_bar.problem_combo.currentText() or "Prompt Sintetizado"
            pills: list[str] = [
                self._stage_tab.selector_bar.cat_combo.currentText(),
                self._stage_tab.selector_bar.list_mode_combo.currentText(),
            ]
            if self._active_stack_badge:
                pills.append(self._active_stack_badge)
            if hasattr(self, "_image_tab") and self._image_tab.summary_badge():
                pills.append(self._image_tab.summary_badge())
            if self._selected_mode == "ultra_paranoid":
                pills.append("🛡️ Auditoria FULL")

            list_counts = (
                len(self._knobs_tab.list_domains.selectedItems()),
                len(self._knobs_tab.list_deliverables.selectedItems()),
                len(self._knobs_tab.list_constraints.selectedItems()),
            ) if hasattr(self, "_knobs_tab") else (0, 0, 0)

            self._stage_tab.set_prompt_state(
                prompt_text=raw_text,
                mode=self._selected_mode,
                cleared=self._prompt_cleared,
                headline=headline,
                pills=pills,
                knobs=knobs_vals,
                category=self._stage_tab.selector_bar.cat_combo.currentText(),
                list_mode=self._stage_tab.selector_bar.list_mode_combo.currentText(),
                stack_badge=self._active_stack_badge,
                has_image=bool(hasattr(self, "_image_tab") and self._image_tab.current_image() is not None),
                list_counts=list_counts,
            )

            words = len(raw_text.split()) if raw_text.strip() else 0
            tokens = int(words * 1.32)
            if self._prompt_cleared or not raw_text.strip():
                self.dock_status_lbl.setText("🧹 Palco limpo — selecione um eixo, knob ou microseed.")
                self.btn_dock_copy.setEnabled(False)
            else:
                self.dock_status_lbl.setText(
                    f"✨ Pronto p/ copiar · {words} palavras (~{tokens} tokens) · {headline[:60]}"
                )
                self.btn_dock_copy.setEnabled(True)

        def _apply_text_to_seed(self, text: str, append: bool = True) -> None:
            if self.studio is None or not hasattr(self.studio, "seed_input"):
                return
            self._prompt_cleared = False
            cur = self.studio.seed_input.text().strip()
            merged = f"{cur} | {text}" if (append and cur) else text
            self.studio.seed_input.setText(merged)
            if hasattr(self.studio, "recompile_prompt"):
                allow_auto = (
                    self._selected_mode == "lazy_boy"
                    and hasattr(self.studio, "auto_copy_chk")
                    and self.studio.auto_copy_chk.isChecked()
                )
                self.studio.recompile_prompt(auto_copy=allow_auto)
            self._sync_stage_from_studio()

        def _apply_stack_or_cmd_to_seed(self, text: str, append: bool = True) -> None:
            if text.startswith("[STACK:"):
                self._active_stack_badge = text
            self._apply_text_to_seed(text, append=append)

        def _pull_clipboard_to_knobs(self) -> None:
            if hasattr(self, "_knobs_tab"):
                self._prompt_cleared = False
                self._knobs_tab.pull_clipboard_context()
                self._sync_stage_from_studio()

        def _clear_prompt_all(self) -> None:
            self._prompt_cleared = True
            self._active_stack_badge = ""
            if hasattr(self, "_knobs_tab"):
                self._knobs_tab._clipboard_ctx = ""
            if self.studio is not None:
                if hasattr(self.studio, "seed_input"):
                    self.studio.seed_input.blockSignals(True)
                    self.studio.seed_input.clear()
                    self.studio.seed_input.blockSignals(False)
                if hasattr(self.studio, "output_edit"):
                    self.studio.output_edit.blockSignals(True)
                    self.studio.output_edit.clear()
                    self.studio.output_edit.blockSignals(False)
            self._sync_stage_from_studio()
            if hasattr(self, "_stage_tab"):
                self._stage_tab.stage_status_lbl.setText("🧹 Prompt limpo.")

        def _copy_final_prompt(self) -> None:
            if self.studio is None or self._prompt_cleared:
                return
            text = self.studio.output_edit.toPlainText() if hasattr(self.studio, "output_edit") else ""
            if not text.strip():
                return

            def _qt_fb(s: str) -> None:
                cb = QApplication.clipboard()
                if cb is not None:
                    cb.setText(s)

            backend = copy_text(text, qt_fallback=_qt_fb)
            msg = f"✓ Prompt copiado ({backend})! Cole com Ctrl+V."
            self.dock_status_lbl.setText(msg)
            if hasattr(self, "_stage_tab"):
                self._stage_tab.flash_copied(msg)

        # --- Imagem Clipboard (Ctrl+V / Ctrl+C em qualquer aba) ---
        def _install_image_clipboard_filter(self) -> None:
            app_inst = QApplication.instance()
            if app_inst is None or self._image_filter is not None:
                return
            self._image_filter = ImageClipboardFilter(
                owner=self,
                get_current_image=lambda: self._image_tab.current_image() if hasattr(self, "_image_tab") else None,
                parent=self,
            )
            self._image_filter.image_pasted.connect(self._on_image_pasted)
            self._image_filter.image_copied.connect(
                lambda dims: self.dock_status_lbl.setText(f"📋 Imagem copiada p/ clipboard ({dims}).")
            )
            app_inst.installEventFilter(self._image_filter)

        def _paste_image_now(self) -> None:
            if self._image_filter is None or not self._image_filter.try_paste_image():
                self.dock_status_lbl.setText("Nenhuma imagem encontrada no clipboard.")

        def _copy_image_now(self) -> None:
            if self._image_filter is not None:
                self._image_filter.try_copy_current_image()

        def _on_image_pasted(self, image: QImage, source: str) -> None:
            if not hasattr(self, "_image_tab"):
                return
            self._image_tab.set_image(image, source)
            idx = self.workspace_tabs.indexOf(self._image_tab)
            if idx >= 0:
                self.workspace_tabs.setTabText(idx, "🖼️ Imagem (1)")
            self.dock_status_lbl.setText(f"🖼️ Imagem carregada ({image.width()}x{image.height()} px) — aba Imagem.")
            self._sync_stage_from_studio()

        def _on_image_cleared(self) -> None:
            if hasattr(self, "_image_tab"):
                idx = self.workspace_tabs.indexOf(self._image_tab)
                if idx >= 0:
                    self.workspace_tabs.setTabText(idx, "🖼️ Imagem (Ctrl+V)")
            self._sync_stage_from_studio()

        # --- Menu / Skins / Perf / Modos ---
        def _pick_mode(self, mode_id: str) -> None:
            self._selected_mode = mode_id
            self._sync_mode_cards()

        def _sync_mode_cards(self) -> None:
            for mid, card in self._mode_cards.items():
                card.setProperty("selected", mid == self._selected_mode)
                card.style().unpolish(card)
                card.style().polish(card)

        def _on_launcher_skin_changed(self) -> None:
            sid = self.launcher_skin_combo.currentData()
            if sid:
                self._selected_skin = str(sid)
                self.apply_skin(self._selected_skin)

        def _on_launcher_perf_changed(self) -> None:
            pid = self.launcher_perf_combo.currentData()
            if pid:
                self._selected_perf = str(pid)

        def _on_top_skin_changed(self) -> None:
            sid = self.top_skin_combo.currentData()
            if sid and sid != self._selected_skin:
                self._selected_skin = str(sid)
                self.apply_skin(self._selected_skin)
                self._persist_settings()

        def _on_top_perf_changed(self) -> None:
            pid = self.top_perf_combo.currentData()
            if pid and pid != self._selected_perf:
                self._selected_perf = str(pid)
                self._apply_perf_to_studio()
                self._persist_settings()

        def _apply_experimental_gate(self) -> None:
            if not self.exp_enable_chk.isChecked():
                self.settings.experimental.ultra_copy_cat = False
                self.settings.experimental.risk_ack_sha256 = ""
                self.settings.experimental.allow_ctrl_b_override = False
                self._panic_wipe()
                self.exp_status_lbl.setText("Status: DESARMADO (seguro)")
                self._persist_settings()
                return
            if not verify_risk_ack(self.exp_ack_input.text()):
                self.exp_enable_chk.setChecked(False)
                self.exp_status_lbl.setText(f"Bloqueado: digite exatamente '{EXPERIMENTAL_RISK_PHRASE}'.")
                return
            self.settings.experimental.ultra_copy_cat = True
            self.settings.experimental.risk_ack_sha256 = EXPERIMENTAL_RISK_SHA256
            self.settings.experimental.allow_ctrl_b_override = self.exp_ctrl_b_chk.isChecked()
            self.settings.experimental.slot2_shortcut = (
                "Ctrl+B" if self.exp_ctrl_b_chk.isChecked() else "Ctrl+Alt+V"
            )
            self.exp_status_lbl.setText(
                f"Status: ARMADO (v1=Ctrl+V | v2={self.settings.experimental.slot2_shortcut})"
            )
            self._persist_settings()

        def _persist_settings(self) -> None:
            self.settings.mode = self._selected_mode  # type: ignore[assignment]
            self.settings.perf_profile = self._selected_perf  # type: ignore[assignment]
            self.settings.skin = self._selected_skin
            self.settings.skip_launcher = self.skip_launcher_chk.isChecked()
            try:
                save_runtime_settings(self.settings)
            except OSError:
                pass

        def _on_zoom_changed(self) -> None:
            pct = self.top_zoom_combo.currentData()
            if pct:
                self._font_scale_pct = int(pct)
                self.apply_skin(self._selected_skin)

        def _on_contrast_toggled(self, checked: bool) -> None:
            self._high_contrast = bool(checked)
            self.apply_skin(self._selected_skin)

        def apply_skin(self, skin_id: str) -> None:
            desc, base_qss = load_skin_qss(skin_id)
            overlay = build_visibility_qss(
                scale_pct=self._font_scale_pct,
                high_contrast=self._high_contrast,
            )
            full_qss = base_qss + "\n" + overlay
            self.setStyleSheet(full_qss)
            self.style().unpolish(self)
            self.style().polish(self)
            if self.studio is not None:
                self.studio.setStyleSheet(full_qss)
                self.studio.style().unpolish(self.studio)
                self.studio.style().polish(self.studio)
                if desc is not None and hasattr(self.studio, "_bg_alpha"):
                    perf = get_perf_profile(self._selected_perf)
                    self.studio._bg_alpha = 255 if not perf["translucent_bg"] else desc.bg_alpha_default
                    self.studio.update()

        def _apply_perf_to_studio(self) -> None:
            perf = get_perf_profile(self._selected_perf)
            ms = int(perf["timer_ms"])
            if hasattr(self, "_stage_tab"):
                # 30 FPS fluido no Ultra Leve (pausa em aba oculta) e 60 FPS no Alta Perf
                stage_ms = 16 if self._selected_perf == "alta_perf" else 33
                self._stage_tab.sync_fps_preset(stage_ms)
            if self.studio is None:
                return
            if hasattr(self.studio, "_timer"):
                if ms <= 0:
                    self.studio._timer.stop()
                else:
                    self.studio._timer.start(ms)
            if hasattr(self.studio, "_bg_alpha"):
                self.studio._bg_alpha = int(perf["bg_alpha"])
            self.studio.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground,
                bool(perf["translucent_bg"]),
            )
            self.studio.update()

        def _apply_mode_to_studio(self) -> None:
            if self.studio is None:
                return
            spec = get_mode_spec(self._selected_mode)
            is_lazy = spec.mode == "lazy_boy"
            is_paranoid = spec.mode == "ultra_paranoid"

            if is_paranoid:
                self.top_mode_lbl.setText("🛡️ ULTRA_PARANOID · Auditoria FULL · Auto-Copy OFF")
                self.top_mode_lbl.setStyleSheet(
                    "font-weight: 900; color: #FECACA; background: #7F1D1D; "
                    "border: 1px solid #EF4444; border-radius: 4px; padding: 3px 8px;"
                )
                self.setWindowTitle(f"SYNTH-PROMPT v{APP_VERSION} // 🛡️ ULTRA_PARANOID")
            else:
                self.top_mode_lbl.setText("⚡ LAZY_BOY · Zero-Digitação · Auto-Copy ON")
                self.top_mode_lbl.setStyleSheet(
                    "font-weight: 900; color: #A7F3D0; background: #064E3B; "
                    "border: 1px solid #10B981; border-radius: 4px; padding: 3px 8px;"
                )
                self.setWindowTitle(f"SYNTH-PROMPT v{APP_VERSION} // ⚡ LAZY_BOY")

            dyn_label = _detect_clipboard_label()
            if hasattr(self.studio, "btn_copy"):
                self.studio.btn_copy.setText(dyn_label)
            if hasattr(self.studio, "auto_copy_chk"):
                self.studio.auto_copy_chk.setChecked(spec.auto_copy_default)

            if hasattr(self.studio, "center_tabs"):
                tabs = self.studio.center_tabs
                for idx in range(1, tabs.count()):
                    tabs.setTabVisible(idx, not is_lazy)
                tabs.setCurrentIndex(0)

            if hasattr(self.studio, "_set_all_audit"):
                self.studio._set_all_audit(is_paranoid)
            elif hasattr(self.studio, "audit_master_chk"):
                self.studio.audit_master_chk.setChecked(is_paranoid)

            if hasattr(self.studio, "audit_depth_combo"):
                combo = self.studio.audit_depth_combo
                if is_paranoid and combo.count() > 0:
                    combo.setCurrentIndex(combo.count() - 1)
                else:
                    idx_pad = combo.findData("padrao")
                    if idx_pad >= 0:
                        combo.setCurrentIndex(idx_pad)

            self._prompt_cleared = False
            if hasattr(self, "_knobs_tab"):
                self._knobs_tab.apply_mode_patch(self._selected_mode)
            if hasattr(self.studio, "recompile_prompt"):
                self.studio.recompile_prompt(auto_copy=False)

            self.workspace_tabs.setCurrentIndex(0)
            self._sync_stage_from_studio()

        def _setup_dual_clipboard(self) -> None:
            armed = self.settings.experimental.is_armed()
            for w in (self.clip_badge, self.btn_swap_v2, self.btn_paste_v2, self.btn_wipe):
                w.setVisible(armed)
            if not armed:
                self._idle_wipe_timer.stop()
                return
            qt_cb = QApplication.clipboard()
            if qt_cb is not None and not self._clip_connected:
                qt_cb.dataChanged.connect(self._on_clipboard_changed)
                self._clip_connected = True
            sc = QShortcut(QKeySequence(self.settings.experimental.slot2_shortcut), self)
            sc.activated.connect(self._paste_v2_now)
            if self.settings.experimental.auto_wipe_idle_s > 0:
                self._idle_wipe_timer.start(self.settings.experimental.auto_wipe_idle_s * 1000)
            self._refresh_clip_badge()

        def _on_clipboard_changed(self) -> None:
            if not self.settings.experimental.is_armed() or check_x11_secret_hint():
                return
            qt_cb = QApplication.clipboard()
            if qt_cb is not None and self.ring.ingest(qt_cb.text()) is not None:
                self._refresh_clip_badge()

        def _refresh_clip_badge(self) -> None:
            v1, v2 = self.ring.snapshot()
            s1 = f"{v1.size_bytes}B" if v1 else "—"
            s2 = f"{v2.size_bytes}B" if v2 else "—"
            self.clip_badge.setText(f"CopyCat v1:{s1} | v2:{s2}")

        def _swap_slots(self) -> None:
            self.ring.swap()
            self._refresh_clip_badge()

        def _paste_v2_now(self) -> None:
            v2, v1 = self.ring.get(2), self.ring.get(1)
            if v2:
                try:
                    paste_slot_x11(v2, v1, self.ring)
                except Exception:
                    pass

        def _panic_wipe(self) -> None:
            self.ring.clear()
            self._refresh_clip_badge()

        def _enter_studio(self) -> None:
            self._persist_settings()
            if self.studio is None:
                self.studio = SynthPromptWindow()
                self.studio.setWindowFlags(Qt.WindowType.Widget)
                self._build_workspace_tabs()

            idx_s = self.top_skin_combo.findData(self._selected_skin)
            if idx_s >= 0:
                self.top_skin_combo.blockSignals(True)
                self.top_skin_combo.setCurrentIndex(idx_s)
                self.top_skin_combo.blockSignals(False)
            idx_p = self.top_perf_combo.findData(self._selected_perf)
            if idx_p >= 0:
                self.top_perf_combo.blockSignals(True)
                self.top_perf_combo.setCurrentIndex(idx_p)
                self.top_perf_combo.blockSignals(False)

            self._apply_mode_to_studio()
            self._apply_perf_to_studio()
            self.apply_skin(self._selected_skin)
            self._setup_dual_clipboard()
            self.stack.setCurrentIndex(1)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setDesktopFileName("synth-prompt")
    icon_path = resolve_icons_dir() / "synth_256.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    shell = SynthPromptShell(settings=load_runtime_settings(), cli=args)
    shell.show()
    sys.exit(app.exec())
