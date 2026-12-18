"""Menu Inicial Translúcido Azul + Taxonomia Biológica (13 Arquétipos) + Módulos .ZIP (SYNTH-PROMPT v1.0.0)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from synth_prompt.core.profiles import (
    PERF_PROFILES,
    MODE_SPECS,
    RuntimeSettings,
    get_perf_profile,
    load_runtime_settings,
    save_runtime_settings,
)
from synth_prompt.core.project_engine import (
    DEFAULT_PROJECTS_DIR,
    load_project_bundle,
    load_recent_projects,
    make_checkpoint,
    save_project_bundle,
)
from synth_prompt.core.taxonomy_engine import (
    StudioV1Prefs,
    TaxonRegistry,
    TaxonSpec,
    hud_scale_from_size,
    load_studio_v1_prefs,
    save_studio_v1_prefs,
)
from synth_prompt.system.clipboard import copy_text
from synth_prompt.system.dual_clipboard import (
    SLOTS_CACHE_FILE,
    DualClipboardRing,
    check_x11_secret_hint,
    paste_slot_x11,
)
from synth_prompt.core.lua_bridge import LuaMotorBridge
from synth_prompt.ui.skin_engine import build_skin_bundle
from synth_prompt.ui.aesthetica import (canonical_skin, studio_skins, polish_tokens, chrome_qss, build_studio_chrome)
from synth_prompt.ui.skin_manager import (
    list_skins,
    load_skin_qss,
    resolve_icons_dir,
)

APP_VERSION = "1.5.0"

BLUE_TRANSLUCENT_LAUNCHER_QSS = """
/* === PAINEL TRANSLÚCIDO AZUL — MENU TAXONÔMICO (v1.0.0) === */
QWidget#launcherPage {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #061329,
        stop:0.5 #0B2552,
        stop:1 #061530
    );
}

QFrame#blueGlassPanel {
    background-color: rgba(13, 39, 86, 195);
    border: 1.5px solid rgba(56, 189, 248, 175);
    border-radius: 12px;
}

QFrame#blueGlassCard {
    background-color: rgba(8, 25, 58, 215);
    border: 1.5px solid rgba(96, 165, 250, 155);
    border-radius: 10px;
}

QListWidget#taxList {
    background-color: rgba(6, 20, 46, 220);
    alternate-background-color: rgba(12, 34, 74, 215);
    color: #F0F9FF;
    border: 1px solid rgba(56, 189, 248, 130);
    border-radius: 8px;
}

QListWidget#taxList::item:selected {
    background-color: rgba(2, 132, 199, 235);
    color: #FFFFFF;
    border-left: 4px solid #7DD3FC;
    font-weight: 800;
}

QPushButton#articulateBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #0EA5E9);
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 900;
    border: 2px solid #7DD3FC;
    border-radius: 9px;
    padding: 10px 22px;
}

QPushButton#articulateBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0EA5E9, stop:1 #38BDF8);
}
"""


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="synth-prompt", description="SYNTH-PROMPT v1.0 — Articulador Taxonômico Modular")
    parser.add_argument("--mode", choices=tuple(MODE_SPECS), default=None,
                        help="Perfil operacional legado")
    parser.add_argument("--version", action="store_true", help="Exibe a versão e encerra")
    parser.add_argument("--taxon", default=None, help="ID do táxon inicial (ex.: destruidor_osint_pesada)")
    parser.add_argument("--project", default=None, help="Abre diretamente um projeto .synthproj ou .json")
    parser.add_argument("--ui-mode", choices=("visual", "discreto"), default=None)
    parser.add_argument("--hud", choices=("compacto", "padrao", "expandido"), default=None)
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
            print("Erro: Ultra Copy Cat desarmado.", file=sys.stderr)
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

    from synth_prompt.system.runtime_diagnostics import install_capture, install_qt_capture
    install_capture()
    install_qt_capture()
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QImage, QKeySequence, QShortcut
    from PyQt6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QComboBox,
        QFileDialog,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QInputDialog,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMessageBox,
        QPushButton,
        QSlider,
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
    from synth_prompt.ui.epistemic_tab import EpistemicAndAtlasTab
    from synth_prompt.ui.game_deck import GameNavDeck
    from synth_prompt.ui.motor_home_tab import MotorHomeTab
    from synth_prompt.ui.main_window import SynthPromptWindow
    from synth_prompt.ui.specialized_modules import (
        ArchetypeWorkbenchTab,
        DestruidorDeMundosTab,
    )
    from synth_prompt.ui.synth_deck import KnobsAndListsTab

    class SynthPromptShell(QWidget):
        def __init__(self, settings: RuntimeSettings, cli: argparse.Namespace) -> None:
            super().__init__()
            self.settings = settings
            self.v1_prefs: StudioV1Prefs = load_studio_v1_prefs()
            self.registry = TaxonRegistry(self.v1_prefs)

            self._ui_mode: str = cli.ui_mode or self.v1_prefs.ui_mode
            self._hud_size: str = cli.hud or self.v1_prefs.hud_size
            self._opacity_pct: int = self.v1_prefs.window_opacity
            self._font_scale_pct: int = hud_scale_from_size(self._hud_size)
            self._high_contrast: bool = True

            self._selected_perf: str = cli.perf or settings.perf_profile
            if self._selected_perf not in PERF_PROFILES:
                self._selected_perf = "ultra_leve"
            self._skins = studio_skins()
            self._selected_skin: str = canonical_skin(cli.skin or settings.skin)

            self._active_taxon: TaxonSpec = (
                self.registry.get(cli.taxon or self.v1_prefs.selected_taxon_id)
                or self.registry.all_taxa()[0]
            )
            self._preview_taxon: TaxonSpec = self._active_taxon
            self._selected_family_id: str = self._active_taxon.family_id

            self.studio: SynthPromptWindow | None = None
            self._specialized_tab: QWidget | None = None
            self._mounted_all_tabs: bool = False
            self.ring = DualClipboardRing(cache_file=SLOTS_CACHE_FILE)
            self._clip_connected = False
            self._image_filter: ImageClipboardFilter | None = None
            self._lua_bridge = LuaMotorBridge()
            self._skin_tokens: dict = {}
            self._syncing_motor_home: bool = False
            self._module_vault = QWidget(self)
            self._module_vault.setObjectName("moduleVault")
            self._module_vault.hide()
            self._core_module_keys: tuple[str, ...] = ("motor_home", "stage", "specialized")
            self._knowledge_mode_enabled: bool = False
            self._requested_knowledge_modules: set[str] = set()
            self._module_catalog_map: dict[str, tuple[QWidget, str]] = {}
            self._prompt_cleared: bool = False
            self._active_stack_badge: str = ""
            self._current_project_path: Path | None = None
            self._project_name: str = "Sem_Titulo"
            self._project_dirty: bool = False
            self._project_checkpoints: list[dict] = []

            self.setObjectName("launcherShell")
            self.setWindowTitle(f"SYNTH-PROMPT v{APP_VERSION} // Articulador Taxonômico")
            screen = QApplication.primaryScreen()
            if screen is not None:
                area = screen.availableGeometry()
                width, height = max(1, area.width()-32), max(1, area.height()-48)
                self.setMinimumSize(min(1040,width), min(700,height))
                self.resize(min(1480,width), min(920,height))
            else:
                self.resize(1480, 920)
                self.setMinimumSize(1040, 700)

            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            # GLOBAL_SHELL_V2: application chrome and diagnostics live outside page stack.
            from PyQt6.QtWidgets import QSplitter
            from synth_prompt.ui.runtime_console import RuntimeConsole
            self.stack = QStackedWidget()
            self._global_splitter = QSplitter(Qt.Orientation.Vertical, self)
            self._global_splitter.setChildrenCollapsible(False)
            self._global_splitter.setHandleWidth(5)
            self._global_splitter.addWidget(self.stack)
            self.runtime_console = RuntimeConsole(self._global_splitter)
            self._global_splitter.addWidget(self.runtime_console)
            self._global_splitter.setStretchFactor(0, 1)
            self._global_splitter.setStretchFactor(1, 0)
            root.addWidget(self._global_splitter, 1)
            self.runtime_console.hide()  # SYNTH_FINAL_CHROME_V1: opt-in viewer; journal remains active
            self._console_shortcut = QShortcut(QKeySequence("F12"), self)
            self._console_shortcut.activated.connect(self._toggle_runtime_console)

            self._launcher_page = self._build_blue_taxonomic_launcher()
            self._studio_host = QWidget()
            self._studio_layout = QVBoxLayout(self._studio_host)
            self._studio_layout.setContentsMargins(8, 6, 8, 6)
            self._studio_layout.setSpacing(6)

            self._top_bar = self._build_studio_topbar()
            root.insertWidget(0, self._top_bar)

            self.workspace_tabs = QTabWidget()
            self.workspace_tabs.setDocumentMode(True)
            self._studio_layout.addWidget(self.workspace_tabs, 1)

            self._bottom_dock = self._build_bottom_dock()
            self._studio_layout.addWidget(self._bottom_dock)

            self.stack.addWidget(self._launcher_page)
            self.stack.addWidget(self._studio_host)

            sc_copy = QShortcut(QKeySequence("Ctrl+Return"), self)
            sc_copy.activated.connect(self._copy_final_prompt)
            sc_copy2 = QShortcut(QKeySequence("Ctrl+Enter"), self)
            sc_copy2.activated.connect(self._copy_final_prompt)
            sc_save = QShortcut(QKeySequence("Ctrl+S"), self)
            sc_save.activated.connect(lambda: self._save_project_dialog(save_as=False))
            sc_open = QShortcut(QKeySequence("Ctrl+O"), self)
            sc_open.activated.connect(self._open_project_dialog)

            def sync_workspace_shortcuts(index):
                for shortcut in (sc_copy, sc_copy2, sc_save):
                    shortcut.setEnabled(index == 1)
            self.stack.currentChanged.connect(sync_workspace_shortcuts)
            sync_workspace_shortcuts(self.stack.currentIndex())
            self._global_splitter.setSizes([max(1, self.height() - 220), 155])

            self._populate_taxonomy_tree(select_taxon_id=self._active_taxon.id)
            self._refresh_recent_projects_ui()
            self._apply_window_opacity(self._opacity_pct)
            self.apply_skin(self._selected_skin)
            self._install_image_clipboard_filter()

            if cli.project:
                self._load_project_from_path(Path(cli.project))
            elif cli.taxon or cli.no_launcher:
                self._enter_studio_with_taxon(self._active_taxon)

        # ====================================================================
        # MENU INICIAL TRANSLÚCIDO AZUL — TAXONOMIA BIOLÓGICA + MÓDULOS .ZIP
        # ====================================================================
        def _build_blue_taxonomic_launcher(self) -> QWidget:
            page = QWidget()
            page.setObjectName("launcherPage")
            vbox = QVBoxLayout(page)
            vbox.setContentsMargins(20, 16, 20, 16)
            vbox.setSpacing(12)

            # --- Painel Superior Translúcido Azul: Identidade + Customização Modular ---
            top_glass = QFrame()
            top_glass.setObjectName("blueGlassPanel")
            tgv = QVBoxLayout(top_glass)
            tgv.setContentsMargins(16, 12, 16, 12)
            tgv.setSpacing(10)

            hdr_row = QHBoxLayout()
            title = QLabel(f"🧬 SYNTH-PROMPT v{APP_VERSION} — ARTICULADOR DE PROMPTS (TAXONOMIA MODULAR)")
            title.setObjectName("launcherTitle")
            sub = QLabel(
                "Expanda os ramos filogenéticos (Reino › Filo › Ordem › Família › Arquétipo › Espécie). "
                "Carregue somente os módulos necessários para sua tarefa."
            )
            sub.setObjectName("launcherMuted")
            h_col = QVBoxLayout()
            h_col.setSpacing(2)
            h_col.addWidget(title)
            h_col.addWidget(sub)
            hdr_row.addLayout(h_col, 1)

            # Busca rápida de táxon/arquétipo
            self.tax_search = QLineEdit()
            self.tax_search.setPlaceholderText("🔎 Buscar arquétipo ou espécie (ex.: Destruidor, OSINT, Arquiteto, Mentalist)...")
            self.tax_search.setMinimumWidth(340)
            self.tax_search.textChanged.connect(self._on_tax_search)
            hdr_row.addWidget(self.tax_search)
            tgv.addLayout(hdr_row)

            # Linha de customização: Modo Visual/Discreto + Tamanho HUDs + Translucidez + Skin
            ctrl_row = QHBoxLayout()
            ctrl_row.setSpacing(10)

            ctrl_row.addWidget(QLabel("Apresentação:"))
            self._ui_mode_group = QButtonGroup(self)
            self._ui_mode_group.setExclusive(True)
            self.btn_mode_visual = QPushButton("Visual")
            self.btn_mode_visual.setCheckable(True)
            self.btn_mode_visual.setChecked(self._ui_mode == "visual")
            self.btn_mode_visual.clicked.connect(lambda: self._set_ui_mode("visual"))
            self.btn_mode_discreto = QPushButton("Discreto")
            self.btn_mode_discreto.setCheckable(True)
            self.btn_mode_discreto.setChecked(self._ui_mode == "discreto")
            self.btn_mode_discreto.clicked.connect(lambda: self._set_ui_mode("discreto"))
            self._ui_mode_group.addButton(self.btn_mode_visual)
            self._ui_mode_group.addButton(self.btn_mode_discreto)
            ctrl_row.addWidget(self.btn_mode_visual)
            ctrl_row.addWidget(self.btn_mode_discreto)

            ctrl_row.addSpacing(8)
            ctrl_row.addWidget(QLabel("HUDs:"))
            self.launcher_hud_combo = QComboBox()
            for hid, hlbl in (("compacto", "🔹 Compacto"), ("padrao", "🔷 Padrão"), ("expandido", "💠 Expandido")):
                self.launcher_hud_combo.addItem(hlbl, hid)
            ih = self.launcher_hud_combo.findData(self._hud_size)
            if ih >= 0:
                self.launcher_hud_combo.setCurrentIndex(ih)
            self.launcher_hud_combo.currentIndexChanged.connect(self._on_launcher_hud_changed)
            ctrl_row.addWidget(self.launcher_hud_combo)

            ctrl_row.addSpacing(8)
            self.lbl_opacity = QLabel(f"Translucidez: {self._opacity_pct}%")
            ctrl_row.addWidget(self.lbl_opacity)
            self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
            self.opacity_slider.setRange(82, 100)
            self.opacity_slider.setValue(self._opacity_pct)
            self.opacity_slider.setMaximumWidth(115)
            self.opacity_slider.valueChanged.connect(self._apply_window_opacity)
            ctrl_row.addWidget(self.opacity_slider)

            ctrl_row.addStretch()
            ctrl_row.addWidget(QLabel("Aparência:"))
            self.launcher_skin_combo = QComboBox()
            for sid, desc in self._skins.items():
                self.launcher_skin_combo.addItem(desc.name, sid)
            idx_s = self.launcher_skin_combo.findData(self._selected_skin)
            if idx_s >= 0:
                self.launcher_skin_combo.setCurrentIndex(idx_s)
            self.launcher_skin_combo.currentIndexChanged.connect(self._on_launcher_skin_changed)
            ctrl_row.addWidget(self.launcher_skin_combo)

            tgv.addLayout(ctrl_row)
            vbox.addWidget(top_glass)

            # --- Barra Translúcida de Projetos (.synthproj) & Analogia do Motor ---
            proj_glass = QFrame()
            proj_glass.setObjectName("blueGlassPanel")
            ph = QHBoxLayout(proj_glass)
            ph.setContentsMargins(14, 7, 14, 7)
            ph.setSpacing(8)
            p_lbl = QLabel("🎮 MOTOR = Estúdio (Dono)  |  📚 Pacotes .ZIP = Bibliotecas  |  🎭 Táxons = Agentes  |  💾 Projetos:")
            p_lbl.setObjectName("launcherAccent")
            ph.addWidget(p_lbl)

            btn_proj_open = QPushButton("📂 Abrir .synthproj")
            btn_proj_open.clicked.connect(self._open_project_dialog)
            self.recent_proj_combo = QComboBox()
            self.recent_proj_combo.setMinimumWidth(230)
            btn_proj_recent = QPushButton("↻ Abrir Recente")
            btn_proj_recent.clicked.connect(self._open_selected_recent_project)

            ph.addStretch()
            ph.addWidget(btn_proj_open)
            ph.addWidget(self.recent_proj_combo)
            ph.addWidget(btn_proj_recent)
            vbox.addWidget(proj_glass)

            # --- Corpo Central Translúcido: Árvore Filogenética + Ficha em Altura Total ---
            from PyQt6.QtWidgets import QSplitter
            from synth_prompt.ui.phylogenetic_tree import PhylogeneticTreeWidget

            mid_glass = QFrame()
            mid_glass.setObjectName("blueGlassPanel")
            ml = QHBoxLayout(mid_glass)
            ml.setContentsMargins(12, 10, 12, 10)
            ml.setSpacing(10)

            tax_split = QSplitter(Qt.Orientation.Horizontal)
            tax_split.setChildrenCollapsible(False)

            from PyQt6.QtGui import QKeySequence, QShortcut
            from PyQt6.QtWidgets import QStackedWidget
            from synth_prompt.ui.archetype_inventory import ArchetypeInventoryWidget

            self._nav_container = QWidget()
            nav_lay = QVBoxLayout(self._nav_container)
            nav_lay.setContentsMargins(0, 0, 0, 0)
            nav_lay.setSpacing(6)

            nav_bar = QHBoxLayout()
            nav_bar.setSpacing(6)
            self.btn_mode_inventory = QPushButton("🎒 Inventário Rápido")
            self.btn_mode_inventory.setCheckable(True)
            self.btn_mode_inventory.setChecked(True)
            self.btn_mode_inventory.clicked.connect(lambda: self._set_nav_mode(0))

            self.btn_mode_tree = QPushButton("🌿 Árvore Filogenética")
            self.btn_mode_tree.setCheckable(True)
            self.btn_mode_tree.clicked.connect(lambda: self._set_nav_mode(1))

            self.btn_open_tutorial = QPushButton("⚡ Tutorial")
            self.btn_open_tutorial.clicked.connect(self._open_tutorial_popup)

            self.btn_open_manual = QPushButton("📖 Manual (F1)")
            self.btn_open_manual.clicked.connect(self._open_manual_dialog)

            nav_bar.addWidget(self.btn_mode_inventory)
            nav_bar.addWidget(self.btn_mode_tree)
            nav_bar.addStretch(1)
            self.btn_open_tutorial.hide()
            self.btn_open_manual.hide()
            nav_lay.addLayout(nav_bar)

            self.nav_stack = QStackedWidget()

            self.archetype_inventory = ArchetypeInventoryWidget(show_manual_btn=False)
            self.archetype_inventory.taxon_selected.connect(self._on_inventory_taxon_selected)
            self.archetype_inventory.taxon_activated.connect(self._on_inventory_taxon_activated)
            self.archetype_inventory.taxon_copy_requested.connect(self._copy_inventory_prompt)
            self.archetype_inventory.manual_requested.connect(self._open_manual_dialog)
            self.archetype_inventory.personas_changed.connect(self._on_personas_changed)
            self.nav_stack.addWidget(self.archetype_inventory)

            self.phylo_tree = PhylogeneticTreeWidget(show_search=False)
            self.phylo_tree.taxonSelected.connect(self._on_tree_taxon_selected)
            self.phylo_tree.branchSelected.connect(self._on_tree_branch_selected)
            self.phylo_tree.familySelected.connect(self._on_tree_family_selected)
            self.phylo_tree.taxonActivated.connect(lambda _spec: self._launch_selected_taxon())
            self.nav_stack.addWidget(self.phylo_tree)

            self.nav_stack.setCurrentIndex(0)
            nav_lay.addWidget(self.nav_stack, 1)
            tax_split.addWidget(self._nav_container)

            self._sc_manual = QShortcut(QKeySequence("F1"), self)
            self._sc_manual.activated.connect(self._open_manual_dialog)
            self._sc_search = QShortcut(QKeySequence("Ctrl+K"), self)
            self._sc_search.activated.connect(self._focus_inventory_search)

            self.taxon_card = QFrame()
            self.taxon_card.setObjectName("blueGlassCard")
            tcv = QVBoxLayout(self.taxon_card)
            tcv.setContentsMargins(14, 12, 14, 12)
            tcv.setSpacing(7)

            card_hdr = QLabel("🔬 FICHA TAXONÔMICA")
            card_hdr.setObjectName("launcherAccent")
            self.card_lineage = QLabel("")
            self.card_lineage.setObjectName("launcherMuted")
            self.card_lineage.setWordWrap(True)
            self.card_title = QLabel("")
            self.card_title.setStyleSheet("font-size: 16px; font-weight: 900;")
            self.card_title.setWordWrap(True)
            self.card_binomial = QLabel("")
            self.card_binomial.setObjectName("launcherAccent")
            self.card_binomial.setWordWrap(True)
            self.card_tagline = QLabel("")
            self.card_tagline.setWordWrap(True)
            self.card_modules = QLabel("")
            self.card_modules.setWordWrap(True)
            self.card_modules.setObjectName("launcherMuted")
            self.card_knobs = QLabel("")
            self.card_knobs.setWordWrap(True)
            self.card_knobs.setObjectName("launcherMuted")

            tcv.addWidget(card_hdr)
            tcv.addWidget(self.card_lineage)
            tcv.addWidget(self.card_title)
            tcv.addWidget(self.card_binomial)
            tcv.addWidget(self.card_tagline)
            tcv.addWidget(self.card_modules)
            tcv.addWidget(self.card_knobs)
            tcv.addStretch()
            self.btn_articulate = QPushButton("▶")
            self.btn_articulate.setObjectName("articulateBtn")
            self.btn_articulate.setFixedSize(72, 64)
            self.btn_articulate.setStyleSheet("font-size: 26px; padding: 0px;")
            self.btn_articulate.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_articulate.setAccessibleName("Abrir persona no Estúdio")
            self.btn_articulate.setToolTip("Abrir persona no Estúdio")
            self.btn_articulate.setEnabled(False)
            self.btn_articulate.clicked.connect(self._launch_selected_taxon)
            tcv.addWidget(self.btn_articulate, 0, Qt.AlignmentFlag.AlignHCenter)
            tax_split.addWidget(self.taxon_card)
            tax_split.setStretchFactor(0, 6)
            tax_split.setStretchFactor(1, 4)
            tax_split.setSizes([620, 420])

            ml.addWidget(tax_split, 1)
            vbox.addWidget(mid_glass, 1)

            # --- Barra Inferior: Gerenciador .ZIP (Carregar/Descarregar/Importar/Exportar) + Iniciar ---
            bot_glass = QFrame()
            bot_glass.setObjectName("blueGlassPanel")
            bh = QHBoxLayout(bot_glass)
            bh.setContentsMargins(14, 10, 14, 10)
            bh.setSpacing(8)

            self.btn_toggle_family = QPushButton("🔌 Descarregar Família")
            self.btn_toggle_family.clicked.connect(self._toggle_selected_family_loaded)

            btn_import_zip = QPushButton("📦 Importar Módulo (.zip)")
            btn_import_zip.clicked.connect(self._import_zip_dialog)

            btn_export_zip = QPushButton("💾 Exportar Família (.zip)")
            btn_export_zip.clicked.connect(self._export_zip_dialog)

            self.zip_status_lbl = QLabel("Módulos carregados sob demanda.")
            self.zip_status_lbl.setObjectName("launcherMuted")



            btn_inquisitor = QPushButton("⚖️ Inquisidor")
            btn_inquisitor.setToolTip("Abrir O Grande Inquisidor (Auditoria Zero-Trust) diretamente")
            btn_inquisitor.clicked.connect(self._open_inquisitor_direct)

            bh.addWidget(self.btn_toggle_family)
            bh.addWidget(btn_import_zip)
            bh.addWidget(btn_export_zip)
            bh.addWidget(btn_inquisitor)
            bh.addWidget(self.zip_status_lbl, 1)
            vbox.addWidget(bot_glass)

            from synth_prompt.ui import holy_grail_taxonomy as hg  # SYNTH_HOLY_GRAIL_V1
            if hg.enabled():
                hg.mount(self,page,vbox,top_glass,hdr_row,title,sub,proj_glass,mid_glass,nav_lay,nav_bar,tax_split,tcv,bot_glass,bh,btn_import_zip,btn_export_zip,btn_inquisitor,btn_proj_recent)
            return page

        def _make_tax_col(self, grid: QGridLayout, col: int, title: str) -> QListWidget:
            box = QWidget()
            vl = QVBoxLayout(box)
            vl.setContentsMargins(0, 0, 0, 0)
            vl.setSpacing(6)
            lbl = QLabel(title)
            lbl.setObjectName("launcherAccent")
            lw = QListWidget()
            lw.setObjectName("taxList")
            lw.setAlternatingRowColors(True)
            vl.addWidget(lbl)
            vl.addWidget(lw, 1)
            grid.addWidget(box, 0, col)
            return lw

        # --- Navegação da Árvore Taxonômica ---
        def _populate_taxonomy_tree(
            self,
            select_taxon_id: str | None = None,
            *,
            preserve_expanded: bool = False,
        ) -> None:
            # SYNTH_PERSONA_PLUGINS_V1
            from synth_prompt.core.persona_plugins import visible
            taxa = visible(self.registry.all_taxa())
            self.phylo_tree.populate_records(
                taxa,
                is_family_loaded=self.registry.is_family_loaded,
                expand_depth=-1,
                preserve_expanded=preserve_expanded,
            )
            if hasattr(self, "archetype_inventory"):
                self.archetype_inventory.populate_records(taxa)
            if getattr(self, "_skin_tokens", None):
                self.phylo_tree.apply_skin_tokens(self._skin_tokens)
                if hasattr(self, "archetype_inventory"):
                    self.archetype_inventory.apply_skin_tokens(self._skin_tokens)
            if select_taxon_id and self.phylo_tree.select_taxon_by_id(
                select_taxon_id,
                expand_ancestors=not preserve_expanded,
            ):
                if hasattr(self, "archetype_inventory"):
                    self.archetype_inventory.select_taxon_by_id(select_taxon_id, emit_signal=False)
                return
            if taxa:
                if hasattr(self, "archetype_inventory"):
                    self.archetype_inventory.select_taxon_by_id(taxa[0].id, emit_signal=False)
                self._on_tree_taxon_selected(taxa[0])

        def _on_personas_changed(self, _records: list) -> None:
            self.registry.reload_all()
            tid = getattr(self._preview_taxon, "id", None)
            self._populate_taxonomy_tree(select_taxon_id=tid, preserve_expanded=True)

        def _set_nav_mode(self, idx: int) -> None:
            if not hasattr(self, "nav_stack"):
                return
            self.nav_stack.setCurrentIndex(idx)
            self.btn_mode_inventory.setChecked(idx == 0)
            self.btn_mode_tree.setChecked(idx == 1)

        def _focus_inventory_search(self) -> None:
            self._set_nav_mode(0)
            if hasattr(self, "archetype_inventory"):
                self.archetype_inventory.focus_search()

        def _on_inventory_taxon_selected(self, spec) -> None:
            if hasattr(self, "phylo_tree"):
                self.phylo_tree.blockSignals(True)
                self.phylo_tree.select_taxon_by_id(spec.id, expand_ancestors=False)
                self.phylo_tree.blockSignals(False)
            self._on_tree_taxon_selected(spec)

        # SYNTH_PERSONA_CARD_V2: compile in place; never activate or mount another persona.
        def _copy_inventory_prompt(self, spec) -> None:
            from synth_prompt.core.persona_quick_copy import compile_card_prompt
            from synth_prompt.ui.output_preferences import xclip_enabled
            from PyQt6 import sip
            card = self.archetype_inventory._cards.get(spec.id)
            if card is None or sip.isdeleted(card):
                return
            try:
                cfg = None
                studio = getattr(self, "studio", None)
                if studio is not None and getattr(self, "_composed_taxon_id", None) == spec.id:
                    if not self._prompt_cleared:
                        cfg = studio._build_current_config()
                else:
                    saved = getattr(self, "_persona_session_states", {}).get(spec.id)
                    if saved is not None:
                        cfg = saved[2]
                model = studio.model_combo.currentText() if studio is not None else None
                registry = studio.registry if studio is not None else None
                text, origin = compile_card_prompt(spec, session=cfg, model_name=model,
                    xclip=xclip_enabled(), registry=registry)
                cb = QApplication.clipboard()
                backend = copy_text(text, qt_fallback=cb.setText if cb is not None else None)
                msg = f"{spec.archetype}: prompt copiado ({origin}, {backend})."
                card.set_copy_feedback(True, msg)
                print(f"[PERSONA_COPY] id={spec.id} source={origin} backend={backend}")
            except Exception as exc:
                card.set_copy_feedback(False, "Falha ao copiar; consulte o console.")
                print(f"[PERSONA_COPY] ERROR id={spec.id}: {type(exc).__name__}")

        def _on_inventory_taxon_activated(self, spec) -> None:
            self._on_inventory_taxon_selected(spec)
            self._launch_selected_taxon()

        def _ux_prefs_path(self) -> Path:
            return Path.home() / ".config" / "synth-prompt" / "deve_ux.json"

        def _load_ux_prefs(self) -> dict:
            p = self._ux_prefs_path()
            if p.exists():
                try:
                    return json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    return {}
            return {}

        def _save_ux_prefs(self, data: dict) -> None:
            p = self._ux_prefs_path()
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            except Exception:
                pass

        def _open_manual_dialog(self) -> None:
            from synth_prompt.ui.tutorial_manual_dialog import SystemManualDialog

            dlg = SystemManualDialog(tokens=getattr(self, "_skin_tokens", {}), parent=self)
            dlg.exec()

        def _open_tutorial_popup(self) -> None:
            from synth_prompt.ui.tutorial_manual_dialog import TutorialWelcomePopup

            prefs = self._load_ux_prefs()
            dlg = TutorialWelcomePopup(
                tokens=getattr(self, "_skin_tokens", {}),
                hide_checked=bool(prefs.get("hide_welcome_tutorial", False)),
                parent=self,
            )
            dlg.exec()
            prefs["hide_welcome_tutorial"] = dlg.dont_show_again()
            self._save_ux_prefs(prefs)

        def _maybe_show_welcome_tutorial(self) -> None:
            prefs = self._load_ux_prefs()
            if not prefs.get("hide_welcome_tutorial", False):
                self._open_tutorial_popup()

        def _on_tree_family_selected(self, fid: str) -> None:
            if not fid:
                return
            self._selected_family_id = fid
            loaded = self.registry.is_family_loaded(fid)
            self.btn_toggle_family.setText("🔌 Descarregar Família" if loaded else "⚡ Carregar Família")

        def _on_tree_branch_selected(self, info: dict) -> None:
            rank = str(info.get("rank") or "CLADO")
            full_name = str(info.get("full_name") or "")
            hint = str(info.get("hint") or "")
            lineage = str(info.get("lineage") or "")
            count = int(info.get("leaf_count") or 0)
            src_zip = str(info.get("src_zip") or "")
            rep = info.get("first_taxon")
            self._preview_taxon = rep
            self.btn_articulate.setEnabled(False)
            loaded = bool(info.get("loaded", True))

            self.card_lineage.setText(lineage)
            self.card_title.setText(f"🌿 {rank}: {full_name}")
            c_col = str(self._skin_tokens.get("accent", "#38BDF8"))
            self.card_title.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {c_col};")
            self.card_binomial.setText(hint or f"{count} táxon(s) neste ramo")
            if rank == "FAMÍLIA":
                state_txt = "● CARREGADA" if loaded else "○ DESCARREGADA"
                self.card_tagline.setText(f"Status do módulo: {state_txt}  |  Origem: {src_zip or 'builtin'}  |  Táxons: {count}")
            else:
                self.card_tagline.setText(
                    f"Contém {count} táxon(s). Clique novamente para abrir ou recolher os ramos."
                )
            if rep is not None:
                self.card_modules.setText(f"Táxon de referência: {rep.icon} {rep.archetype} — {rep.species_name}")
                self.card_knobs.setText(f"Dica: dê duplo clique em uma espécie para iniciar direto.")
                rep_loaded = self.registry.is_family_loaded(rep.family_id)
                self.btn_articulate.setEnabled(rep_loaded)
                self.btn_articulate.setToolTip(
                    f"Abrir no Estúdio: {rep.archetype}" if rep_loaded
                    else "Carregue a família para abrir a persona"
                )

            from synth_prompt.ui.holy_grail_taxonomy import update_detail
            update_detail(self)

        def _on_tree_taxon_selected(self, spec: TaxonSpec) -> None:
            if spec is None:
                return
            self._preview_taxon = spec
            self._selected_family_id = spec.family_id
            loaded = self.registry.is_family_loaded(spec.family_id)
            self.btn_toggle_family.setText("🔌 Descarregar Família" if loaded else "⚡ Carregar Família")

            self.card_lineage.setText(spec.taxonomy_path())
            self.card_title.setText(f"{spec.icon} {spec.archetype} — {spec.species_name}")
            c_col = self._skin_tokens.get("accent", spec.accent_color) if self._skin_tokens.get("is_light") else spec.accent_color
            self.card_title.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {c_col};")
            self.card_binomial.setText(f"{spec.binomial}  ·  {spec.order}")
            self.card_tagline.setText(spec.tagline)
            self.card_modules.setText(
                f"Módulos montados sob demanda: {', '.join(spec.default_tabs)}  |  Origem: {spec.source_zip}"
            )
            knobs_txt = " · ".join(f"{k.upper()} {v}%" for k, v in spec.knobs.items())
            self.card_knobs.setText(f"Assinatura de Knobs: {knobs_txt}")

            self.btn_articulate.setEnabled(loaded)
            self.btn_articulate.setToolTip(
                f"Abrir no Estúdio: {spec.archetype}" if loaded
                else "Carregue a família para abrir a persona"
            )

            from synth_prompt.ui.holy_grail_taxonomy import update_detail
            update_detail(self,spec)

        def _open_inquisitor_direct(self) -> None:
            from PyQt6.QtWidgets import QDialog, QVBoxLayout
            if getattr(self, "_standalone_inquisitor_dlg", None) is None:
                from synth_prompt.ui.inquisitor_tab import InquisitorTab
                dlg = QDialog(self)
                dlg.setWindowTitle(f"⚖️ O Grande Inquisidor — SYNTH-PROMPT v{APP_VERSION}")
                dlg.resize(1120, 740)
                lay = QVBoxLayout(dlg)
                lay.setContentsMargins(6, 6, 6, 6)
                tab = InquisitorTab(
                    lua_bridge=getattr(self, "_lua_bridge", None),
                    on_inject_prompt=self._inject_inquisitor_report,
                    get_stage_prompt=self._get_stage_prompt_text,
                    parent=dlg,
                )
                lay.addWidget(tab)
                self._standalone_inquisitor_dlg = dlg
                self._standalone_inquisitor_tab = tab
            if getattr(self, "_skin_tokens", None) and getattr(self, "_standalone_inquisitor_tab", None) is not None:
                self._standalone_inquisitor_tab.apply_skin_tokens(self._skin_tokens)
            dlg = self._standalone_inquisitor_dlg
            dlg.show()
            dlg.raise_()
            dlg.activateWindow()

        def _on_tax_search(self, text: str) -> None:
            if hasattr(self, "phylo_tree"):
                self.phylo_tree.set_filter(text, auto_select_first=bool(text.strip()))
            if hasattr(self, "archetype_inventory"):
                self.archetype_inventory.set_filter(text, auto_select_first=bool(text.strip()))

        # --- Módulos .ZIP (Carregar / Descarregar / Importar / Exportar) ---
        def _toggle_selected_family_loaded(self) -> None:
            fid = self._selected_family_id
            if not fid:
                return
            new_state = not self.registry.is_family_loaded(fid)
            self.registry.set_family_loaded(fid, new_state)
            self.zip_status_lbl.setText(
                f"✓ Família '{fid}' {'CARREGADA' if new_state else 'DESCARREGADA'}."
            )
            tid = self._preview_taxon.id if getattr(self, "_preview_taxon", None) is not None else None
            self._populate_taxonomy_tree(select_taxon_id=tid, preserve_expanded=True)

        def _export_zip_dialog(self) -> None:
            fid = self._selected_family_id
            default_name = f"{fid}.zip"
            path, _ = QFileDialog.getSaveFileName(self, "Exportar Família Modular (.zip)", default_name, "ZIP (*.zip)")
            if not path:
                return
            try:
                count = self.registry.export_family_zip(fid, Path(path))
                self.zip_status_lbl.setText(f"💾 Pacote exportado: {Path(path).name} ({count} táxons).")
            except Exception as exc:
                QMessageBox.warning(self, "Erro ao exportar .zip", str(exc))

        def _import_zip_dialog(self) -> None:
            path, _ = QFileDialog.getOpenFileName(self, "Importar Pacote Taxonômico (.zip)", "", "ZIP (*.zip)")
            if not path:
                return
            try:
                specs = self.registry.import_module_zip(Path(path))
                self.zip_status_lbl.setText(f"📦 Módulo carregado: {Path(path).name} (+{len(specs)} táxons).")
                self._populate_taxonomy_tree(select_taxon_id=specs[0].id)
            except Exception as exc:
                QMessageBox.warning(self, "Erro ao importar .zip", str(exc))

        def _launch_selected_taxon(self) -> None:
            spec = getattr(self, "_preview_taxon", None)
            if spec is None:
                return
            if not self.registry.is_family_loaded(spec.family_id):
                self.registry.set_family_loaded(spec.family_id, True)
            self._enter_studio_with_taxon(spec)

        # ====================================================================
        # BARRA SUPERIOR & DOCK INFERIOR DO STUDIO MODULAR
        # ====================================================================
        def _toggle_runtime_console(self) -> None:
            opening = self.runtime_console.isHidden()
            self.runtime_console.setVisible(opening)
            if opening and self._global_splitter.sizes()[1] < 110:
                self._global_splitter.setSizes([max(1, self._global_splitter.height() - 155), 155])

        def _show_cockpit(self) -> None:
            # Resume an existing workspace without reinitializing the persona.
            if self.studio is None or not hasattr(self, "_motor_home_tab") or self.workspace_tabs.count() == 0:
                self._launch_selected_taxon()
            if self.workspace_tabs.count() and hasattr(self, "_motor_home_tab"):
                self.stack.setCurrentIndex(1)
                self.workspace_tabs.setCurrentWidget(self._motor_home_tab)

        def _build_studio_topbar(self) -> QFrame:
            return build_studio_chrome(self)

        def _build_bottom_dock(self) -> QFrame:
            dock = QFrame()
            dock.setObjectName("skinBar")
            hl = QHBoxLayout(dock)
            hl.setContentsMargins(12, 5, 12, 5)
            hl.setSpacing(8)

            self.dock_status_lbl = QLabel("🧬 Articulador pronto.")
            self.dock_status_lbl.setStyleSheet("font-weight: 600;")

            btn_go_motor = QPushButton("🛰️ MOTOR_HOME")
            btn_go_motor.clicked.connect(lambda: self.workspace_tabs.setCurrentIndex(0))

            btn_go_stage = QPushButton("📄 Saída")
            btn_go_stage.clicked.connect(lambda: self.workspace_tabs.setCurrentIndex(1) if self.workspace_tabs.count() > 1 else None)

            btn_clear = QPushButton("🧹 Limpar")
            btn_clear.clicked.connect(self._clear_prompt_all)

            self.btn_dock_copy = QPushButton("⚡ COPIAR PROMPT (Ctrl+Enter)")
            self.btn_dock_copy.setObjectName("dockCopyBtn")
            self.btn_dock_copy.clicked.connect(self._copy_final_prompt)

            hl.addWidget(self.dock_status_lbl, 1)
            hl.addWidget(btn_go_motor)
            hl.addWidget(btn_go_stage)
            hl.addWidget(btn_clear)
            hl.addWidget(self.btn_dock_copy)
            return dock

        # ====================================================================
        # MONTAGEM MODULAR SOB DEMANDA DAS ABAS DO TÁXON
        # ====================================================================
        def _ensure_core_widgets(self) -> None:
            if self.studio is not None:
                return
            # Mantém SynthPromptWindow oculto até ser montado na aba Avançado
            self.studio = SynthPromptWindow()
            self.studio.setParent(self._studio_host)
            self.studio.setWindowFlags(Qt.WindowType.Widget)
            self.studio.hide()

            if hasattr(self.studio, "seed_input") and isinstance(self.studio.seed_input, QLineEdit):
                self.studio.seed_input.setPlaceholderText("")
                self.studio.seed_input.hide()
                for lbl in self.studio.findChildren(QLabel):
                    if "insira seu problema" in lbl.text().lower():
                        lbl.setText("🧬 Eixo controlado pelo Articulador Taxonômico")

            self._stage_tab = CleanPromptStageTab(
                on_open_knobs=self._focus_knobs_tab,
                on_pull_clipboard=self._pull_clipboard_to_knobs,
                on_copy_prompt=self._copy_final_prompt,
                on_clear_prompt=self._clear_prompt_all,
                parent=self.workspace_tabs,
            )
            self._knobs_tab = KnobsAndListsTab(
                studio=self.studio,
                selector_bar=self._stage_tab.selector_bar,
                parent=self.workspace_tabs,
            )
            self._knobs_tab.intentChanged.connect(self._mark_project_dirty)
            self._microseeds_tab = MicroseedsDesignTab(
                on_apply_text=self._apply_text_to_seed,
                parent=self.workspace_tabs,
            )
            self._dev_stack_tab = DevStackCommandsTab(
                on_inject_seed=self._apply_stack_or_cmd_to_seed,
                parent=self.workspace_tabs,
            )
            self._image_tab = ImageStageTab(
                on_paste_request=self._paste_image_now,
                on_copy_request=self._copy_image_now,
                on_attach_ref=lambda tag: self._apply_text_to_seed(tag, True),
                on_cleared=self._on_image_cleared,
                parent=self.workspace_tabs,
            )
            self._epistemic_tab = EpistemicAndAtlasTab(
                on_inject_directive=self._inject_epistemic_directive,
                on_restore_checkpoint=self._restore_checkpoint_dialog,
                parent=self.workspace_tabs,
            )
            self._epistemic_tab.directiveChanged.connect(self._on_epistemic_directive_changed)
            self._epistemic_tab.projectNotesChanged.connect(lambda _t: self._mark_project_dirty())
            self._motor_home_tab = MotorHomeTab(
                lua_bridge=self._lua_bridge,
                skins_map=self._skins,
                on_knob_changed=self._on_motor_home_knob_changed,
                on_epistemic_changed=self._on_motor_home_epistemic_changed,
                on_reset_baseline=self._reset_knobs_to_taxon_baseline,
                on_ui_mode_changed=self._set_ui_mode,
                on_hud_changed=self._set_hud_size,
                on_contrast_changed=self._set_high_contrast,
                on_all_modules_changed=self._on_toggle_all_modules_from_switch,
                on_skin_selected=self._select_skin_global,
                on_skin_cycle=self._cycle_skin,
                parent=self.workspace_tabs,
            )
            for _kw in getattr(self._knobs_tab, "knobs", {}).values():
                if hasattr(_kw, "valueChanged"):
                    _kw.valueChanged.connect(lambda *_a: self._refresh_motor_home())
            self._game_deck = GameNavDeck(
                tabs=self.workspace_tabs,
                on_cycle_skin=self._cycle_skin,
                on_toggle_focus=self._motor_home_tab.toggle_focus_mode,
                on_toggle_drawer=self._motor_home_tab.toggle_drawer,
                on_toggle_knowledge=self._on_toggle_knowledge_switch,
                on_open_module=self._open_module_fullscreen,
                on_close_current_module=self._close_current_knowledge_module,
                get_knowledge_catalog=self._knowledge_menu_state,
                parent=self,
            )
            self._game_deck.attach_above_tabs()
            from PyQt6.QtCore import QTimer as _QTimer
            _QTimer.singleShot(0, self._quarantine_orphan_modules)
            if hasattr(self.studio, "output_edit"):
                self.studio.output_edit.textChanged.connect(self._on_studio_output_changed)

        def _mount_tabs_for_taxon(self, taxon: TaxonSpec, show_all: bool = False) -> None:
            self._ensure_core_widgets()
            # Limpa abas sem destruir os widgets reutilizáveis
            while self.workspace_tabs.count() > 0:
                w = self.workspace_tabs.widget(0)
                self.workspace_tabs.removeTab(0)
                if w is not None and w is self._specialized_tab:
                    w.deleteLater()
                    self._specialized_tab = None
                elif w is not None:
                    w.hide()

            # Constrói o módulo especializado específico do táxon
            if taxon.specialized_tool == "osint_destroyer":
                self._specialized_tab = DestruidorDeMundosTab(
                    taxon=taxon,
                    on_inject_prompt=self._apply_text_to_seed,
                    parent=self.workspace_tabs,
                )
                spec_label = f"{taxon.icon} Lab OSINT & Extração"
            else:
                self._specialized_tab = ArchetypeWorkbenchTab(
                    taxon=taxon,
                    on_inject_prompt=self._apply_text_to_seed,
                    parent=self.workspace_tabs,
                )
                spec_label = f"{taxon.icon} {taxon.archetype}"

            catalog = [
                ("motor_home", self._motor_home_tab, "🛰️ MOTOR_HOME"),
                ("stage", self._stage_tab, "📄 Saída"),
                ("specialized", self._specialized_tab, spec_label),
                ("knobs", self._knobs_tab, "🎛️ Knobs & Listas"),
                ("epistemic", self._epistemic_tab, "🧪 Motor Epistêmico & Atlas"),
                ("microseeds", self._microseeds_tab, "🌱 Microseeds & Design"),
                ("stack", self._dev_stack_tab, "💻 Stack & Comandos"),
                ("image", self._image_tab, "🖼️ Imagem (Ctrl+V)"),
                ("avancado", self.studio, "🎭 Avançado"),
            ]

            if not hasattr(self, "_inquisitor_tab"):
                from synth_prompt.ui.inquisitor_tab import InquisitorTab
                self._inquisitor_tab = InquisitorTab(
                    lua_bridge=getattr(self, "_lua_bridge", None),
                    on_inject_prompt=self._inject_inquisitor_report,
                    get_stage_prompt=self._get_stage_prompt_text,
                    parent=self._module_vault,
                )
                if getattr(self, "_skin_tokens", None):
                    self._inquisitor_tab.apply_skin_tokens(self._skin_tokens)
            catalog = list(catalog)
            if all(k != "inquisitor" for k, _w, _lbl in catalog):
                catalog.append(("inquisitor", self._inquisitor_tab, "⚖️ O Grande Inquisidor"))
            self._module_catalog_map = {k: (w, lbl) for k, w, lbl in catalog}
            allowed = set(self._core_module_keys)
            if self._knowledge_mode_enabled:
                allowed |= set(self._requested_knowledge_modules)
            if self._mounted_all_tabs:
                allowed = set(self._module_catalog_map.keys())
            for _mk, _mw, _mlbl in catalog:
                if _mw is not None and _mk not in allowed:
                    _mw.hide()
                    if _mw.parentWidget() is not self._module_vault:
                        _mw.setParent(self._module_vault)
                    _mw.hide()
            for key, widget, label in catalog:
                if widget is None:
                    continue
                if show_all or key in allowed:
                    widget.show()
                    self.workspace_tabs.addTab(widget, label)

            self.workspace_tabs.setCurrentIndex(0)

        def _enter_studio_with_taxon(self, taxon: TaxonSpec) -> None:
            states = getattr(self, "_persona_session_states", {})
            self._persona_session_states = states
            previous = getattr(self, "_composed_taxon_id", None)
            if previous is not None and hasattr(self, "_knobs_tab"):
                states[previous] = (self._knobs_tab.export_state(), self._epistemic_tab.export_state(), self.studio._build_current_config())
            self._active_taxon = taxon
            self.v1_prefs.selected_taxon_id = taxon.id
            self._persist_all_prefs()

            self._mount_tabs_for_taxon(taxon, show_all=self._mounted_all_tabs)

            # Atualiza badge de táxon no topo
            self.top_taxon_lbl.setText(f"{taxon.icon} {taxon.archetype} · {taxon.species_name}")
            self._style_top_taxon_badge()
            self.setWindowTitle(f"SYNTH-PROMPT v{APP_VERSION} // {taxon.archetype} ({taxon.binomial})")

            # Sincroniza combos do topo
            for combo, val in ((self.top_skin_combo, self._selected_skin), (self.top_hud_combo, self._hud_size)):
                idx = combo.findData(val)
                if idx >= 0:
                    combo.blockSignals(True)
                    combo.setCurrentIndex(idx)
                    combo.blockSignals(False)

            # Aplica assinatura de Knobs + Diretiva do Táxon
            self._prompt_cleared = False
            deck = self._knobs_tab
            studio = self.studio
            saved = states.get(taxon.id)
            if saved is None:
                state = {"knobs": {k: w.spec.default for k, w in deck.knobs.items()} | taxon.knobs,
                         "problem_row": -1, "domains": [], "deliverables": [], "constraints": [],
                         "clipboard_ctx": "", "epistemic_directive": "", "taxon_directive": taxon.system_directive,
                         "selector": {"cat_idx": deck.selector_bar.cat_combo.count()-1,
                                      "problem_idx": -1, "list_mode_idx": deck.selector_bar.list_mode_combo.count()-1}}
                epi = {"axes": {k: {"enabled": False} for k in self._epistemic_tab.export_state()["axes"]}, "notes": ""}
                studio._apply_preset_state(agents=[], phrases=[], extras=[], custom_roles=[],
                    theme="Automático (persona)", implementation_type="__persona__", work_mode="solo", audit_enabled=False)
                phases, rules = (), ()
            else:
                state, epi, cfg = saved
                state = dict(state, taxon_directive=taxon.system_directive)
                studio._apply_preset_state(knobs=[cfg.explore_exploit, cfg.brutalism, cfg.rigor, cfg.density],
                    agents=list(cfg.agent_ids), phrases=list(cfg.phrase_ids), extras=list(cfg.extra_blocks),
                    custom_roles=list(cfg.custom_roles), model=cfg.model_name, theme=cfg.theme_name,
                    implementation_type=cfg.implementation_type, work_mode=cfg.work_mode,
                    team_mode=cfg.team_mode, audit_enabled=cfg.audit_enabled, audit_depth=cfg.audit_depth)
                phases, rules = cfg.audit_phases, cfg.audit_rules
            for checks, selected in ((studio.audit_phase_checks, phases), (studio.audit_rule_checks, rules)):
                for key, check in checks.items():
                    check.setChecked(key in selected)
            self._epistemic_tab.import_state(epi)
            deck.import_state(state)
            self._composed_taxon_id = taxon.id

            if self.studio is not None and hasattr(self.studio, "btn_copy"):
                self.studio.btn_copy.setText(_detect_clipboard_label())

            if hasattr(self, "_epistemic_tab") and hasattr(self, "_knobs_tab"):
                self._knobs_tab.set_epistemic_context(self._epistemic_tab.compile_current_directive())

            self._apply_ui_mode_to_stage()
            self.apply_skin(self._selected_skin)
            self._refresh_atlas_view()
            self._update_window_title()
            self._sync_stage_from_studio()
            self.stack.setCurrentIndex(1)
            self.workspace_tabs.setCurrentWidget(self._motor_home_tab)
            self._motor_home_tab.toggle_drawer("left", True)
            self._motor_home_tab.toggle_drawer("right", True)

        # --- Modo Visual vs. Discreto & Tamanho dos HUDs ---
        def _set_ui_mode(self, mode: str) -> None:
            self._ui_mode = mode
            self.btn_mode_visual.setChecked(mode == "visual")
            self.btn_mode_discreto.setChecked(mode == "discreto")
            self.btn_studio_ui_mode.setChecked(mode == "visual")
            self.btn_studio_ui_mode.setText("Modo visual")
            self._persist_all_prefs()
            self._apply_ui_mode_to_stage()
            self._refresh_motor_home()

        def _toggle_studio_ui_mode(self) -> None:
            self._set_ui_mode("visual" if self.btn_studio_ui_mode.isChecked() else "discreto")

        def _apply_ui_mode_to_stage(self) -> None:
            # Output is static in both UI modes; preserve selected output view.
            pass

        def _on_launcher_hud_changed(self) -> None:
            hid = str(self.launcher_hud_combo.currentData() or "padrao")
            self._set_hud_size(hid)

        def _on_top_hud_changed(self) -> None:
            hid = str(self.top_hud_combo.currentData() or "padrao")
            self._set_hud_size(hid)

        def _set_hud_size(self, hid: str) -> None:
            self._hud_size = hid
            self._font_scale_pct = hud_scale_from_size(hid)
            self._persist_all_prefs()
            self.apply_skin(self._selected_skin)

        def _apply_window_opacity(self, pct: int) -> None:
            self._opacity_pct = max(82, min(100, int(pct)))
            self.lbl_opacity.setText(f"Translucidez: {self._opacity_pct}%")
            self.setWindowOpacity(self._opacity_pct / 100.0)
            self._persist_all_prefs()

        def _on_toggle_all_modules(self, checked: bool) -> None:
            self._mounted_all_tabs = bool(checked)
            self._mount_tabs_for_taxon(self._active_taxon, show_all=self._mounted_all_tabs)
            self._sync_stage_from_studio()

        def _focus_intent_editor(self) -> None:
            self._focus_knobs_tab()
            if hasattr(self, "_knobs_tab"):
                self._knobs_tab.intent_edit.setFocus()

        def _focus_knobs_tab(self) -> None:
            if not hasattr(self, "_knobs_tab"):
                return
            idx = self.workspace_tabs.indexOf(self._knobs_tab)
            if idx < 0:
                self._knobs_tab.show()
                idx = self.workspace_tabs.addTab(self._knobs_tab, "🎛️ Knobs & Listas")
            self.workspace_tabs.setCurrentIndex(idx)

        # --- Sincronia do Palco & Síntese ---
        def _on_studio_output_changed(self) -> None:
            if self.studio is None or not hasattr(self.studio, "output_edit"):
                return
            if self.studio.output_edit.toPlainText().strip():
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
                else self._active_taxon.knobs
            )
            headline = f"{self._active_taxon.icon} {self._active_taxon.archetype} — {self._active_taxon.species_name}"
            pills: list[str] = [
                self._active_taxon.binomial,
                self._stage_tab.selector_bar.list_mode_combo.currentText(),
            ]
            if self._active_stack_badge:
                pills.append(self._active_stack_badge)
            if hasattr(self, "_image_tab") and self._image_tab.summary_badge():
                pills.append(self._image_tab.summary_badge())
            if hasattr(self, "_epistemic_tab") and self._epistemic_tab.summary_badge():
                pills.append(self._epistemic_tab.summary_badge())

            list_counts = (
                len(self._knobs_tab.list_domains.selectedItems()),
                len(self._knobs_tab.list_deliverables.selectedItems()),
                len(self._knobs_tab.list_constraints.selectedItems()),
            ) if hasattr(self, "_knobs_tab") else (0, 0, 0)

            genome_mode = (
                "ultra_paranoid"
                if self._active_taxon.archetype in ("Destruidor de Mundos", "Cético Extremista", "Prompt Destroyer")
                else "lazy_boy"
            )
            if hasattr(self, "_motor_home_tab"):
                self._motor_home_tab.set_prompt_preview(raw_text)
            self._stage_tab.set_prompt_state(
                prompt_text=raw_text,
                mode=genome_mode,
                cleared=self._prompt_cleared,
                headline=headline,
                pills=pills,
                knobs=knobs_vals,
                category=self._active_taxon.kingdom,
                list_mode=self._stage_tab.selector_bar.list_mode_combo.currentText(),
                stack_badge=self._active_stack_badge,
                has_image=bool(hasattr(self, "_image_tab") and self._image_tab.current_image() is not None),
                list_counts=list_counts,
            )

            words = len(raw_text.split()) if raw_text.strip() else 0
            tokens = int(words * 1.32)
            if self._prompt_cleared or not raw_text.strip():
                self.dock_status_lbl.setText("🧹 Prompt limpo — selecione no módulo do táxon ou nos knobs.")
                self.btn_dock_copy.setEnabled(False)
            else:
                self.dock_status_lbl.setText(
                    f"{self._active_taxon.icon} {self._active_taxon.archetype} · {words} palavras (~{tokens} tokens)"
                )
                self.btn_dock_copy.setEnabled(True)
            self._refresh_motor_home()

        def _apply_text_to_seed(self, text: str, append: bool = True) -> None:
            if self.studio is None or not hasattr(self.studio, "seed_input"):
                return
            self._prompt_cleared = False
            cur = self.studio.seed_input.text().strip()
            merged = f"{cur} | {text}" if (append and cur) else text
            self.studio.seed_input.setText(merged)
            if hasattr(self.studio, "recompile_prompt"):
                self.studio.recompile_prompt(auto_copy=False)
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
                self._knobs_tab.clear_intent_silently()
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

        def _export_synth_job(self, execute: bool = False, portable: bool = False) -> None:
            from synth_prompt.core.synth_job import export_job, export_text_job
            from datetime import datetime
            if self.studio is None or self._prompt_cleared:
                QMessageBox.information(self, "SYNTH JOB", "Selecione uma persona e compile um prompt primeiro.")
                return
            if execute:
                task = getattr(self.studio, "_operator_intent", "")
                if not task.strip():
                    QMessageBox.information(self, "SYNTH JOB", "Digite uma tarefa explícita antes de exportar um JOB de execução.")
                    self._focus_intent_editor()
                    return
                self.studio.recompile_prompt(auto_copy=False)
            # Audit export preserves the displayed snapshot; execution recompiles the current task.
            text = self._get_stage_prompt_text()
            if not text.strip():
                QMessageBox.information(self, "SYNTH JOB", "O prompt está vazio.")
                return
            suffix = ".txt" if portable else ".zip"
            name = "SYNTH_JOB_" + datetime.now().strftime("%Y%m%d_%H%M%S") + suffix
            path, _ = QFileDialog.getSaveFileName(self, "Exportar JOB — inclui o texto integral do prompt", str(Path.home() / "Downloads" / name), f"SYNTH JOB (*{suffix})")
            if not path:
                return
            if not path.lower().endswith(suffix):
                path += suffix
                if Path(path).exists():
                    if QMessageBox.question(self, "Substituir arquivo?", path) != QMessageBox.StandardButton.Yes:
                        return
            try:
                exporter = export_text_job if portable else export_job
                manifest = exporter(path, text, persona_id=self._active_taxon.id, target="llm_execute" if execute else "llm_audit")
            except Exception as exc:
                QMessageBox.critical(self, "Falha na exportação", str(exc))
                return
            msg = f"JOB exportado: {manifest['instruction_count']} instruções · {manifest['format']}"
            self.dock_status_lbl.setText(msg)
            print(f"[SYNTH_JOB] {msg}; id={manifest['job_id'][:12]}", flush=True)
            QMessageBox.information(self, "SYNTH JOB", f"{msg}\n\n{path}\n\nO JOB inclui o prompt integral. Revise dados sensíveis antes de enviá-lo à IA.")

        def _copy_final_prompt(self) -> None:
            if self.studio is None or self._prompt_cleared:
                return
            directive = self._active_taxon.system_directive.strip()
            seed = self.studio.seed_input.text()
            if directive and directive not in seed:
                self.dock_status_lbl.setText("⚠ Persona e seed divergentes. Rearticule a persona antes de copiar.")
                if hasattr(self, "_stage_tab"):
                    self._stage_tab.stage_status_lbl.setText("⚠ Persona e seed divergentes. Rearticule a persona.")
                return
            self.studio.recompile_prompt(auto_copy=False)
            text = self.studio.output_edit.toPlainText()
            if not text.strip():
                return
            cb = QApplication.clipboard()
            try:
                backend = copy_text(text, qt_fallback=cb.setText if cb is not None else None)
            except RuntimeError as exc:
                self.dock_status_lbl.setText(str(exc))
                return
            msg = f"✓ Prompt de {self._active_taxon.archetype} copiado ({backend})! Cole com Ctrl+V."
            self.dock_status_lbl.setText(msg)
            if hasattr(self, "_stage_tab"):
                self._stage_tab.flash_copied(msg)

        # --- Imagem Clipboard (Ctrl+V / Ctrl+C) ---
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
                lambda dims: self.dock_status_lbl.setText(f"📋 Imagem copiada ({dims}).")
            )
            app_inst.installEventFilter(self._image_filter)

        def _paste_image_now(self) -> None:
            if self._image_filter is None or not self._image_filter.try_paste_image():
                self.dock_status_lbl.setText("Nenhuma imagem no clipboard.")

        def _copy_image_now(self) -> None:
            if self._image_filter is not None:
                self._image_filter.try_copy_current_image()

        def _on_image_pasted(self, image: QImage, source: str) -> None:
            if not hasattr(self, "_image_tab"):
                return
            self._image_tab.set_image(image, source)
            idx = self.workspace_tabs.indexOf(self._image_tab)
            if idx < 0:
                self._image_tab.show()
                idx = self.workspace_tabs.addTab(self._image_tab, "🖼️ Imagem (1)")
            else:
                self.workspace_tabs.setTabText(idx, "🖼️ Imagem (1)")
            self.dock_status_lbl.setText(f"🖼️ Imagem carregada ({image.width()}x{image.height()} px).")
            self._sync_stage_from_studio()

        def _on_image_cleared(self) -> None:
            if hasattr(self, "_image_tab"):
                idx = self.workspace_tabs.indexOf(self._image_tab)
                if idx >= 0:
                    self.workspace_tabs.setTabText(idx, "🖼️ Imagem (Ctrl+V)")
            self._sync_stage_from_studio()

        # --- Skins & Persistência ---
        def _select_skin_global(self, sid: str) -> None:
            if not sid or sid not in self._skins:
                return
            self._selected_skin = str(sid)
            self.apply_skin(self._selected_skin)
            self._persist_all_prefs()

        def _cycle_skin(self, delta: int) -> None:
            ids = list(self._skins.keys())
            if not ids:
                return
            cur = ids.index(self._selected_skin) if self._selected_skin in ids else 0
            self._select_skin_global(ids[(cur + delta) % len(ids)])

        def _on_launcher_skin_changed(self) -> None:
            sid = self.launcher_skin_combo.currentData()
            if sid:
                self._select_skin_global(str(sid))

        def _on_top_skin_changed(self) -> None:
            sid = self.top_skin_combo.currentData()
            if sid and sid != self._selected_skin:
                self._select_skin_global(str(sid))

        def _persist_all_prefs(self) -> None:
            self.v1_prefs.selected_taxon_id = self._active_taxon.id
            self.v1_prefs.ui_mode = self._ui_mode
            self.v1_prefs.hud_size = self._hud_size
            self.v1_prefs.window_opacity = self._opacity_pct
            save_studio_v1_prefs(self.v1_prefs)
            self.settings.skin = self._selected_skin
            self.settings.perf_profile = self._selected_perf  # type: ignore[assignment]
            try:
                save_runtime_settings(self.settings)
            except OSError:
                pass

        # ====================================================================
        # PROJETOS (.synthproj), SAVEPOINTS, EPISTÊMICO & ATLAS
        # ====================================================================
        def _update_window_title(self) -> None:
            dirty_mark = "*" if self._project_dirty else ""
            self.setWindowTitle(
                f"SYNTH-PROMPT v{APP_VERSION} // Projeto: {self._project_name}{dirty_mark} // {self._active_taxon.archetype}"
            )

        def _mark_project_dirty(self) -> None:
            if not self._project_dirty:
                self._project_dirty = True
                self._update_window_title()

        def _focus_atlas_tab(self) -> None:
            if not hasattr(self, "_epistemic_tab"):
                return
            self._refresh_atlas_view()
            idx = self.workspace_tabs.indexOf(self._epistemic_tab)
            if idx < 0:
                self._epistemic_tab.show()
                idx = self.workspace_tabs.addTab(self._epistemic_tab, "🧪 Motor Epistêmico & Atlas")
            self.workspace_tabs.setCurrentIndex(idx)
            self._epistemic_tab.show_atlas_subtab()

        def _refresh_atlas_view(self) -> None:
            if hasattr(self, "_epistemic_tab"):
                self._epistemic_tab.refresh_atlas(
                    self.registry,
                    self._active_taxon,
                    self._project_name,
                    self._current_project_path,
                    len(self._project_checkpoints),
                )

        def _on_epistemic_directive_changed(self, directive: str) -> None:
            if hasattr(self, "_knobs_tab"):
                self._prompt_cleared = False
                self._knobs_tab.set_epistemic_context(directive)
            self._mark_project_dirty()
            self._refresh_atlas_view()
            self._sync_stage_from_studio()

        def _inject_epistemic_directive(self, directive: str, merge: bool) -> None:
            if not directive.strip():
                self.dock_status_lbl.setText("Ative ao menos 1 lente epistêmica antes de injetar.")
                return
            if merge and hasattr(self, "_knobs_tab"):
                self._prompt_cleared = False
                self._knobs_tab.set_epistemic_context(directive)
                self.dock_status_lbl.setText("🧪 Lentes epistêmicas acopladas ao Articulador!")
            else:
                self._apply_text_to_seed(directive, append=False)
                self.dock_status_lbl.setText("🎯 Diretiva epistêmica isolada aplicada no prompt!")
            self._mark_project_dirty()
            self._sync_stage_from_studio()

        def _capture_specialized_state(self) -> dict:
            spec_w = self._specialized_tab
            if spec_w is None:
                return {}
            if hasattr(spec_w, "target_input") and hasattr(spec_w, "list_engines"):
                return {
                    "kind": "osint_destroyer",
                    "target": spec_w.target_input.text(),
                    "engines": [it.text() for it in spec_w.list_engines.selectedItems()],
                    "dorks": [it.text() for it in spec_w.list_dorks.selectedItems()],
                    "scraping": [it.text() for it in spec_w.list_scraping.selectedItems()],
                    "academic": [it.text() for it in spec_w.list_academic.selectedItems()],
                    "forensics": [it.text() for it in spec_w.list_img_forensics.selectedItems()],
                }
            if hasattr(spec_w, "checklist"):
                return {
                    "kind": "archetype",
                    "checklist": [it.text() for it in spec_w.checklist.selectedItems()],
                }
            return {}

        def _restore_specialized_state(self, state: dict) -> None:
            spec_w = self._specialized_tab
            if not state or spec_w is None:
                return
            kind = state.get("kind")
            if kind == "osint_destroyer" and hasattr(spec_w, "target_input"):
                spec_w.target_input.setText(str(state.get("target", "")))
                for lw, key in (
                    (spec_w.list_engines, "engines"),
                    (spec_w.list_dorks, "dorks"),
                    (spec_w.list_scraping, "scraping"),
                    (spec_w.list_academic, "academic"),
                    (spec_w.list_img_forensics, "forensics"),
                ):
                    if key in state:
                        wanted = {str(x) for x in state.get(key, [])}
                        lw.clearSelection()
                        for i in range(lw.count()):
                            if lw.item(i).text() in wanted:
                                lw.item(i).setSelected(True)
                if hasattr(spec_w, "_compile_dorks"):
                    spec_w._compile_dorks()
            elif kind == "archetype" and hasattr(spec_w, "checklist"):
                wanted = {str(x) for x in state.get("checklist", [])}
                spec_w.checklist.clearSelection()
                for i in range(spec_w.checklist.count()):
                    if spec_w.checklist.item(i).text() in wanted:
                        spec_w.checklist.item(i).setSelected(True)

        def _capture_project_snapshot(self) -> dict:
            return {
                "active_taxon_id": self._active_taxon.id,
                "active_family_id": self._active_taxon.family_id,
                "ui_mode": self._ui_mode,
                "hud_size": self._hud_size,
                "window_opacity": self._opacity_pct,
                "skin": self._selected_skin,
                "perf_profile": self._selected_perf,
                "unloaded_families": list(self.v1_prefs.unloaded_families),
                "mounted_all_tabs": self._mounted_all_tabs,
                "active_stack_badge": self._active_stack_badge,
                "prompt_cleared": self._prompt_cleared,
                "knobs_state": self._knobs_tab.export_state() if hasattr(self, "_knobs_tab") else {},
                "epistemic_state": self._epistemic_tab.export_state() if hasattr(self, "_epistemic_tab") else {},
                "specialized_state": self._capture_specialized_state(),
            }

        def _apply_project_snapshot(self, snap: dict) -> list[str]:
            warnings: list[str] = []
            # Restaura bibliotecas descarregadas
            saved_unloaded = [str(x) for x in snap.get("unloaded_families", [])]
            self.v1_prefs.unloaded_families = saved_unloaded
            self.registry._unloaded = set(saved_unloaded)

            # Localiza táxon (se biblioteca externa .zip não estiver instalada, faz fallback seguro)
            tid = str(snap.get("active_taxon_id", self._active_taxon.id))
            taxon = self.registry.get(tid)
            if taxon is None:
                warnings.append(
                    f"Táxon '{tid}' não encontrado (verifique se o pacote .zip correspondente foi importado)."
                )
                taxon = self.registry.all_taxa()[0]
            elif not self.registry.is_family_loaded(taxon.family_id):
                self.registry.set_family_loaded(taxon.family_id, True)
                warnings.append(f"Biblioteca '{taxon.family_name}' foi remontada automaticamente.")

            # Restaura configurações de UI/HUD/Skin
            self._ui_mode = str(snap.get("ui_mode", self._ui_mode))
            if self._ui_mode not in ("visual", "discreto"):
                self._ui_mode = "visual"
            self._hud_size = str(snap.get("hud_size", self._hud_size))
            self._font_scale_pct = hud_scale_from_size(self._hud_size)
            self._opacity_pct = max(82, min(100, int(snap.get("window_opacity", self._opacity_pct))))
            self._selected_skin = canonical_skin(str(snap.get("skin", self._selected_skin)))
            self._selected_perf = str(snap.get("perf_profile", self._selected_perf))
            self._mounted_all_tabs = bool(snap.get("mounted_all_tabs", False))
            self.btn_all_modules.blockSignals(True)
            self.btn_all_modules.setChecked(self._mounted_all_tabs)
            self.btn_all_modules.blockSignals(False)
            self._active_stack_badge = str(snap.get("active_stack_badge", ""))

            self.opacity_slider.blockSignals(True)
            self.opacity_slider.setValue(self._opacity_pct)
            self.opacity_slider.blockSignals(False)
            self.lbl_opacity.setText(f"Translucidez: {self._opacity_pct}%")
            self.setWindowOpacity(self._opacity_pct / 100.0)

            self._enter_studio_with_taxon(taxon)

            if hasattr(self, "_epistemic_tab") and isinstance(snap.get("epistemic_state"), dict):
                self._epistemic_tab.import_state(snap["epistemic_state"])
            if hasattr(self, "_knobs_tab") and isinstance(snap.get("knobs_state"), dict):
                self._knobs_tab.import_state(snap["knobs_state"])
            if isinstance(snap.get("specialized_state"), dict):
                self._restore_specialized_state(snap["specialized_state"])

            self._prompt_cleared = bool(snap.get("prompt_cleared", False))
            if self._prompt_cleared:
                self._clear_prompt_all()
            else:
                self._sync_stage_from_studio()

            self._set_ui_mode(self._ui_mode)
            self._populate_taxonomy_tree(select_taxon_id=taxon.id)
            return warnings

        def _refresh_recent_projects_ui(self) -> None:
            if not hasattr(self, "recent_proj_combo"):
                return
            self.recent_proj_combo.clear()
            recents = load_recent_projects()
            if not recents:
                self.recent_proj_combo.addItem("(nenhum projeto recente)", "")
                return
            for item in recents:
                self.recent_proj_combo.addItem(f"{item['name']} · {item['opened_at']}", item["path"])

        def _open_selected_recent_project(self) -> None:
            p = str(self.recent_proj_combo.currentData() or "")
            if p:
                self._load_project_from_path(Path(p))

        def _save_project_dialog(self, save_as: bool = False) -> None:
            self._ensure_core_widgets()
            target = self._current_project_path
            if save_as or target is None:
                DEFAULT_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
                suggested = DEFAULT_PROJECTS_DIR / f"{self._project_name}.synthproj"
                chosen, _ = QFileDialog.getSaveFileName(
                    self,
                    "Salvar Projeto SYNTH-PROMPT (.synthproj)",
                    str(suggested),
                    "Projeto Synth-Prompt (*.synthproj);;JSON (*.json)",
                )
                if not chosen:
                    return
                target = Path(chosen)
                self._project_name = target.stem

            prompt_txt = (
                self.studio.output_edit.toPlainText()
                if (self.studio is not None and hasattr(self.studio, "output_edit") and not self._prompt_cleared)
                else ""
            )
            payload = self._capture_project_snapshot()
            payload["meta"] = {"project_name": self._project_name}
            payload["project_notes"] = (
                self._epistemic_tab.notes_edit.toPlainText() if hasattr(self, "_epistemic_tab") else ""
            )
            payload["checkpoints"] = list(self._project_checkpoints)
            try:
                saved = save_project_bundle(target, payload, prompt_text=prompt_txt)
                self._current_project_path = saved
                self._project_name = saved.stem
                self._project_dirty = False
                self._update_window_title()
                self._refresh_recent_projects_ui()
                self._refresh_atlas_view()
                self.dock_status_lbl.setText(f"💾 Projeto salvo: {saved.name}")
            except Exception as exc:
                QMessageBox.warning(self, "Erro ao salvar projeto", str(exc))

        def _open_project_dialog(self) -> None:
            start_dir = str(DEFAULT_PROJECTS_DIR) if DEFAULT_PROJECTS_DIR.exists() else str(Path.home())
            chosen, _ = QFileDialog.getOpenFileName(
                self,
                "Abrir Projeto SYNTH-PROMPT (.synthproj / .json)",
                start_dir,
                "Projetos Synth-Prompt (*.synthproj *.json)",
            )
            if chosen:
                self._load_project_from_path(Path(chosen))

        def _load_project_from_path(self, path: Path) -> None:
            try:
                raw = load_project_bundle(path)
            except Exception as exc:
                QMessageBox.warning(self, "Erro ao abrir projeto", str(exc))
                return

            self._current_project_path = path.resolve()
            self._project_name = str(raw.get("meta", {}).get("project_name", path.stem))
            self._project_checkpoints = [cp for cp in raw.get("checkpoints", []) if isinstance(cp, dict)]
            warnings = self._apply_project_snapshot(raw)
            self._project_dirty = False
            self._update_window_title()
            self._refresh_recent_projects_ui()
            self._refresh_atlas_view()

            if warnings:
                QMessageBox.information(self, "Projeto carregado com avisos", "\n".join(warnings))
            self.dock_status_lbl.setText(f"📂 Projeto carregado: {self._project_name} ({len(self._project_checkpoints)} SavePoints)")

        def _create_checkpoint_dialog(self) -> None:
            self._ensure_core_widgets()
            default_lbl = f"SavePoint_{len(self._project_checkpoints) + 1}_{self._active_taxon.archetype.replace(' ', '_')}"
            label, ok = QInputDialog.getText(
                self,
                "Criar Checkpoint (SavePoint)",
                "Nome do ponto de restauração dentro do projeto:",
                text=default_lbl,
            )
            if not ok:
                return
            prompt_txt = (
                self.studio.output_edit.toPlainText()
                if (self.studio is not None and hasattr(self.studio, "output_edit") and not self._prompt_cleared)
                else ""
            )
            cp = make_checkpoint(label, self._capture_project_snapshot(), prompt_txt)
            self._project_checkpoints.append(cp)
            self._mark_project_dirty()
            self._refresh_atlas_view()
            self.dock_status_lbl.setText(f"🔖 Checkpoint criado: {cp['label']} (total: {len(self._project_checkpoints)})")

        def _restore_checkpoint_dialog(self) -> None:
            if not self._project_checkpoints:
                QMessageBox.information(self, "Checkpoints", "Nenhum SavePoint criado ainda neste projeto.")
                return
            options = [
                f"{idx + 1}. {cp.get('label', 'SavePoint')} — {cp.get('timestamp', '')} ({cp.get('prompt_words', 0)} pal.)"
                for idx, cp in enumerate(self._project_checkpoints)
            ]
            choice, ok = QInputDialog.getItem(
                self,
                "Restaurar Checkpoint (SavePoint)",
                "Escolha o ponto para restaurar:",
                options,
                len(options) - 1,
                False,
            )
            if not ok or not choice:
                return
            idx = options.index(choice)
            snap = self._project_checkpoints[idx].get("snapshot")
            if isinstance(snap, dict):
                self._apply_project_snapshot(snap)
                self._mark_project_dirty()
                self._refresh_atlas_view()
                self.dock_status_lbl.setText(f"⏪ Restaurado: {self._project_checkpoints[idx].get('label', '')}")

        # ====================================================================
        # MOTOR_HOME: SINCRONIA COM KNOBS, EPISTÊMICO, LUA 3D & SKINS
        # ====================================================================
        def _quarantine_orphan_modules(self) -> None:
            from PyQt6.QtCore import Qt
            from PyQt6.QtWidgets import QAbstractButton, QStackedWidget, QTabBar, QWidget

            if not hasattr(self, "workspace_tabs") or not hasattr(self, "_module_vault"):
                return
            mounted = {
                self.workspace_tabs.widget(i)
                for i in range(self.workspace_tabs.count())
                if self.workspace_tabs.widget(i) is not None
            }
            for _k, (_w, _lbl) in self._module_catalog_map.items():
                if _w is not None and _w not in mounted:
                    _w.hide()
                    if _w.parentWidget() is not self._module_vault:
                        _w.setParent(self._module_vault)
                    _w.hide()
            stack_w = self.workspace_tabs.findChild(QStackedWidget, "qt_tabwidget_stackedwidget")
            containers = [self.workspace_tabs] + ([stack_w] if stack_w is not None else [])
            corners = {
                self.workspace_tabs.cornerWidget(Qt.Corner.TopLeftCorner),
                self.workspace_tabs.cornerWidget(Qt.Corner.TopRightCorner),
            }
            for box in containers:
                for ch in list(box.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)):
                    if ch in mounted or ch in corners:
                        continue
                    if isinstance(ch, (QTabBar, QStackedWidget, QAbstractButton)):
                        continue
                    ch.hide()
                    ch.setParent(self._module_vault)
                    ch.hide()

        def _knowledge_menu_state(self) -> list[tuple[str, str, bool]]:
            items: list[tuple[str, str, bool]] = []
            for k, (w, lbl) in self._module_catalog_map.items():
                if k in self._core_module_keys:
                    continue
                items.append((k, lbl, self.workspace_tabs.indexOf(w) >= 0))
            return items

        def _sync_knowledge_tabs(self, focus_key: str | None = None) -> None:
            if not self._module_catalog_map:
                return
            allowed = set(self._core_module_keys)
            if self._knowledge_mode_enabled:
                allowed |= set(self._requested_knowledge_modules)
            if self._mounted_all_tabs:
                allowed = set(self._module_catalog_map.keys())

            for k, (w, lbl) in self._module_catalog_map.items():
                if w is None:
                    continue
                idx = self.workspace_tabs.indexOf(w)
                if k in allowed:
                    if idx < 0:
                        self.workspace_tabs.addTab(w, lbl)
                else:
                    if idx >= 0:
                        self.workspace_tabs.removeTab(idx)
                    w.hide()
                    if w.parentWidget() is not self._module_vault:
                        w.setParent(self._module_vault)
                    w.hide()

            self._quarantine_orphan_modules()

            if focus_key and focus_key in self._module_catalog_map:
                tw = self._module_catalog_map[focus_key][0]
                if tw is not None and self.workspace_tabs.indexOf(tw) >= 0:
                    self.workspace_tabs.setCurrentWidget(tw)
            elif self.workspace_tabs.count() > 0:
                self.workspace_tabs.setCurrentIndex(0)

            self._refresh_motor_home()

        def _on_toggle_knowledge_switch(self, enabled: bool) -> None:
            if enabled:
                self._knowledge_mode_enabled = True
                if not self._requested_knowledge_modules and hasattr(self, "_game_deck"):
                    # Não despeja módulos aleatórios: deixa o usuário escolher qual área abrir em aba cheia
                    self._game_deck.open_knowledge_menu()
                    if not self._requested_knowledge_modules and not self._mounted_all_tabs:
                        self._knowledge_mode_enabled = False
                        self._game_deck.set_knowledge_switch_state(False, 0)
                    return
                self._sync_knowledge_tabs()
            else:
                self._knowledge_mode_enabled = False
                self._requested_knowledge_modules.clear()
                if self._mounted_all_tabs:
                    self._mounted_all_tabs = False
                    if hasattr(self, "btn_all_modules"):
                        self.btn_all_modules.blockSignals(True)
                        self.btn_all_modules.setChecked(False)
                        self.btn_all_modules.blockSignals(False)
                self._sync_knowledge_tabs(focus_key="motor_home")

        def _open_module_fullscreen(self, key: str, enabled: bool = True) -> None:
            if key not in self._module_catalog_map:
                return
            if enabled:
                self._knowledge_mode_enabled = True
                self._requested_knowledge_modules.add(key)
                self._sync_knowledge_tabs(focus_key=key)
            else:
                self._requested_knowledge_modules.discard(key)
                if not self._requested_knowledge_modules and not self._mounted_all_tabs:
                    self._knowledge_mode_enabled = False
                self._sync_knowledge_tabs(focus_key="motor_home")

        def _close_current_knowledge_module(self) -> None:
            cur_w = self.workspace_tabs.currentWidget()
            for k, (w, _lbl) in self._module_catalog_map.items():
                if w is cur_w and k not in self._core_module_keys:
                    self._open_module_fullscreen(k, False)
                    return

        def _get_stage_prompt_text(self) -> str:
            if hasattr(self, "studio") and hasattr(self.studio, "output_edit"):
                return str(self.studio.output_edit.toPlainText() or "")
            return ""

        def _inject_inquisitor_report(self, report_text: str) -> None:
            from PyQt6.QtWidgets import QApplication
            if not report_text.strip():
                return
            if hasattr(self, "studio") and hasattr(self.studio, "output_edit"):
                cur = self.studio.output_edit.toPlainText().rstrip()
                sep = "\n\n---\n\n" if cur else ""
                self.studio.output_edit.setPlainText(f"{cur}{sep}{report_text.strip()}")
                if hasattr(self, "_module_catalog_map") and "stage" in self._module_catalog_map:
                    sw = self._module_catalog_map["stage"][0]
                    if sw is not None and self.workspace_tabs.indexOf(sw) >= 0:
                        self.workspace_tabs.setCurrentWidget(sw)
            else:
                cb = QApplication.clipboard()
                if cb is not None:
                    cb.setText(report_text.strip())

        def _style_top_taxon_badge(self) -> None:
            # SYNTH_HG_POLISH_V3
            self.top_taxon_lbl.setText("Ativa: " + self._active_taxon.archetype)
            self.top_taxon_lbl.setToolTip(f"{self._active_taxon.archetype} — {self._active_taxon.species_name}")
            self.top_taxon_lbl.setStyleSheet("font-weight: 600; padding: 2px 8px; border: none; background: transparent;")

        def _set_high_contrast(self, enabled: bool) -> None:
            self._high_contrast = bool(enabled)
            self.apply_skin(self._selected_skin)

        def _on_toggle_all_modules_from_switch(self, checked: bool) -> None:
            self.btn_all_modules.blockSignals(True)
            self.btn_all_modules.setChecked(bool(checked))
            self.btn_all_modules.blockSignals(False)
            self._on_toggle_all_modules(bool(checked))

        def _on_motor_home_knob_changed(self, key: str, val: int) -> None:
            if self._syncing_motor_home:
                return
            self._syncing_motor_home = True
            try:
                if hasattr(self, "_knobs_tab"):
                    if key in getattr(self._knobs_tab, "knobs", {}):
                        self._knobs_tab.knobs[key].setValue(int(val))
                    elif hasattr(self._knobs_tab, "apply_knob_values"):
                        self._knobs_tab.apply_knob_values({key: int(val)})
                    if hasattr(self._knobs_tab, "synthesize_to_seed"):
                        self._knobs_tab.synthesize_to_seed(auto_copy=False)
            finally:
                self._syncing_motor_home = False
            self._mark_project_dirty()
            self._refresh_motor_home()

        def _on_motor_home_epistemic_changed(self, axis_id: str, enabled: bool, intensity: int) -> None:
            if self._syncing_motor_home or not hasattr(self, "_epistemic_tab"):
                return
            self._syncing_motor_home = True
            try:
                state = self._epistemic_tab.export_state()
                axes = dict(state.get("axes", {}))
                cur = dict(axes.get(axis_id, {}))
                cur["enabled"] = bool(enabled) and int(intensity) > 0
                cur["intensity"] = max(0, min(100, int(intensity)))
                if cur["enabled"] and not cur.get("concepts"):
                    from synth_prompt.core.epistemic_engine import EPISTEMIC_BY_ID
                    ax = EPISTEMIC_BY_ID.get(axis_id)
                    if ax is not None:
                        cur["concepts"] = list(ax.concepts[:2])
                axes[axis_id] = cur
                state["axes"] = axes
                self._epistemic_tab.import_state(state)
            finally:
                self._syncing_motor_home = False
            self._refresh_motor_home()

        def _reset_knobs_to_taxon_baseline(self) -> None:
            if hasattr(self, "_knobs_tab"):
                self._knobs_tab.apply_knob_values(self._active_taxon.knobs)
                if hasattr(self._knobs_tab, "synthesize_to_seed"):
                    self._knobs_tab.synthesize_to_seed(auto_copy=False)
            self._refresh_motor_home()

        def _refresh_motor_home(self) -> None:
            if self._syncing_motor_home or not hasattr(self, "_motor_home_tab"):
                return
            knobs = (
                {k: w.value() for k, w in self._knobs_tab.knobs.items()}
                if hasattr(self, "_knobs_tab") else dict(self._active_taxon.knobs)
            )
            ep_state = self._epistemic_tab.export_state() if hasattr(self, "_epistemic_tab") else {"axes": {}}
            ep_axes = dict(ep_state.get("axes", {}))
            ep_int = {aid: int(v.get("intensity", 0)) for aid, v in ep_axes.items() if isinstance(v, dict)}
            ep_on = {aid: bool(v.get("enabled", False)) for aid, v in ep_axes.items() if isinstance(v, dict)}

            libs_total = 0
            libs_loaded = 0
            for kdom in self.registry.kingdoms():
                for _fid, _fname, loaded, _cnt, _src in self.registry.families_in_kingdom(kdom):
                    libs_total += 1
                    if loaded:
                        libs_loaded += 1

            raw_text = (
                self.studio.output_edit.toPlainText()
                if (self.studio is not None and hasattr(self.studio, "output_edit") and not self._prompt_cleared)
                else ""
            )
            self._motor_home_tab.sync_system_controls(
                ui_mode=self._ui_mode,
                hud_size=self._hud_size,
                high_contrast=self._high_contrast,
                all_modules=self._mounted_all_tabs,
            )
            layout_state = self._motor_home_tab.update_state(
                knobs=knobs,
                baseline=self._active_taxon.knobs,
                epistemic_intensities=ep_int,
                epistemic_enabled=ep_on,
                meta={
                    "libs_loaded": libs_loaded,
                    "libs_total": max(1, libs_total),
                    "checkpoints": len(self._project_checkpoints),
                    "prompt_words": len(raw_text.split()) if raw_text.strip() else 0,
                    "has_image": bool(hasattr(self, "_image_tab") and self._image_tab.current_image() is not None),
                    "has_stack": bool(self._active_stack_badge),
                    "dirty": bool(getattr(self, "_project_dirty", False)),
                },
            )
            if hasattr(self, "_game_deck"):
                opt_labels = {
                    lbl for k, (_w, lbl) in self._module_catalog_map.items()
                    if k not in self._core_module_keys
                }
                opt_active = sum(
                    1 for k, (w, _lbl) in self._module_catalog_map.items()
                    if k not in self._core_module_keys and self.workspace_tabs.indexOf(w) >= 0
                )
                self._game_deck.sync_tabs(
                    max_slots=int(layout_state.get("station_slots", 4)),
                    knowledge_enabled=bool(self._knowledge_mode_enabled or opt_active > 0),
                    optional_labels=opt_labels,
                    active_optional_count=opt_active,
                )
                self._game_deck.update_state_badge(layout_state.get("state_badge"))

        def apply_skin(self, skin_id: str) -> None:
            if skin_id not in self._skins and self._skins:
                skin_id = next(iter(self._skins))
            self._selected_skin = skin_id
            tokens, full_qss = build_skin_bundle(
                skin_id=skin_id,
                scale_pct=self._font_scale_pct,
                high_contrast=self._high_contrast,
                opacity_pct=self._opacity_pct,
                lua_bridge=self._lua_bridge,
                load_skin_qss_fn=load_skin_qss,
                skins_map=self._skins,
            )
            tokens = polish_tokens(tokens)
            from synth_prompt.ui.control_surface import control_qss
            full_qss += "\n" + chrome_qss(tokens) + "\n" + control_qss(tokens)
            self._skin_tokens = tokens

            from synth_prompt.ui.oklch_skin_engine import build_qpalette, repolish_tree

            app_inst = QApplication.instance()
            if app_inst is not None:
                if app_inst.style() is None or app_inst.style().objectName().lower() != "fusion":
                    app_inst.setStyle("Fusion")
                app_inst.setPalette(build_qpalette(tokens))
                app_inst.setStyleSheet(full_qss)
            if self.styleSheet():
                self.setStyleSheet("")
            if self.studio is not None and self.studio.styleSheet():
                self.studio.setStyleSheet("")
            repolish_tree(self, clear_inline=False)

            # Sincroniza todos os seletores de skin sem loops
            for combo in (self.launcher_skin_combo, self.top_skin_combo):
                idx = combo.findData(skin_id)
                if idx >= 0:
                    combo.blockSignals(True)
                    combo.setCurrentIndex(idx)
                    combo.blockSignals(False)

            if hasattr(self, "card_title") and getattr(self, "_preview_taxon", None) is not None:
                spec = self._preview_taxon
                c_col = tokens.get("accent", spec.accent_color) if tokens.get("is_light") else spec.accent_color
                self.card_title.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {c_col};")
            from synth_prompt.ui.holy_grail_taxonomy import apply_theme
            apply_theme(self,tokens)
            if hasattr(self, "top_taxon_lbl"):
                self._style_top_taxon_badge()
            if hasattr(self, "_game_deck"):
                self._game_deck.apply_skin_tokens(tokens)
            if hasattr(self, "_inquisitor_tab"):
                self._inquisitor_tab.apply_skin_tokens(tokens)
            if hasattr(self, "phylo_tree"):
                self.phylo_tree.apply_skin_tokens(tokens)
            if hasattr(self, "archetype_inventory"):
                self.archetype_inventory.apply_skin_tokens(tokens)
            if hasattr(self, "_standalone_inquisitor_tab") and self._standalone_inquisitor_tab is not None:
                self._standalone_inquisitor_tab.apply_skin_tokens(tokens)
            if hasattr(self, "_knobs_tab"):
                self._knobs_tab.apply_skin_tokens(tokens)
            if hasattr(self, "_motor_home_tab"):
                self._motor_home_tab.apply_skin_tokens(tokens, skin_id)
                self._refresh_motor_home()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setDesktopFileName("synth-prompt")
    icon_path = resolve_icons_dir() / "synth_256.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    from PyQt6.QtCore import QTimer
    settings = load_runtime_settings()
    if args.mode is not None:
        settings.mode = args.mode
    shell = SynthPromptShell(settings=settings, cli=args)
    shell.showFullScreen()  # SYNTH_STARTUP_V1
    shell.raise_()
    shell.activateWindow()
    sys.exit(app.exec())
