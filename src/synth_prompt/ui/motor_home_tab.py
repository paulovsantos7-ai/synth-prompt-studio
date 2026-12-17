"""Aba Principal MOTOR_HOME v1.3.0: Game Cockpit Modular (Drawers Colapsáveis via Lua, F1/F2/F3/Esc, Rótulos Íntegros)."""
from __future__ import annotations

import random
from typing import Any, Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.epistemic_engine import EPISTEMIC_AXES
from synth_prompt.core.lua_bridge import LuaMotorBridge
from synth_prompt.ui.analog_controls import (
    RotaryAnalogKnob,
    SegmentedSelectorSwitch,
    SkinSwatchBar,
    ToggleSwitch,
)
from synth_prompt.ui.attr_map_3d import AttrMap3DWidget

KNOB_ORDER: tuple[str, ...] = (
    "rigor", "listas", "densidade", "critica",
    "pragmatismo", "criatividade", "seguranca", "profundidade",
)

FALLBACK_KNOB_LABELS: dict[str, tuple[str, str]] = {
    "rigor": ("Rigor", "Exigência formal e verificação."),
    "listas": ("Listas", "Estruturação em tópicos objetivos."),
    "densidade": ("Densidade", "Volume de detalhes técnicos."),
    "critica": ("Crítica", "Ceticismo e detecção de falhas."),
    "pragmatismo": ("Pragmatismo", "Foco em artefato executável."),
    "criatividade": ("Criatividade", "Amplitude exploratória."),
    "seguranca": ("Segurança", "Hardening e validação."),
    "profundidade": ("Profundidade", "Cobertura de casos de borda."),
}


class MotorHomeTab(QWidget):
    """Cockpit estilo Game: abre limpo no 3D e revela racks sob demanda (F1/F2/F3) geridos por ui_state.lua."""

    def __init__(
        self,
        *,
        lua_bridge: LuaMotorBridge,
        skins_map: dict[str, Any],
        on_knob_changed: Callable[[str, int], None],
        on_epistemic_changed: Callable[[str, bool, int], None],
        on_reset_baseline: Callable[[], None],
        on_ui_mode_changed: Callable[[str], None],
        on_hud_changed: Callable[[str], None],
        on_contrast_changed: Callable[[bool], None],
        on_all_modules_changed: Callable[[bool], None],
        on_skin_selected: Callable[[str], None],
        on_skin_cycle: Callable[[int], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.lua = lua_bridge
        self._skins_map = skins_map
        self._on_knob_changed = on_knob_changed
        self._on_epistemic_changed = on_epistemic_changed
        self._on_reset_baseline = on_reset_baseline
        self._syncing = False
        self._rng = random.Random()

        # Estado de Progressive Disclosure (inicia LIMPO no boot!)
        self._left_open = False
        self._right_open = False
        self._top_tools_open = False
        self._focus_mode = False
        self._last_toggled = "none"
        self._last_layout_state: dict[str, Any] = {}
        self._last_meta: dict[str, Any] = {}
        self._last_has_crit = False
        self._last_ep_active = 0

        self.knobs: dict[str, RotaryAnalogKnob] = {}
        self.ep_switches: dict[str, ToggleSwitch] = {}
        self.ep_dials: dict[str, RotaryAnalogKnob] = {}
        self.layer_bars: dict[str, QProgressBar] = {}

        catalog = self.lua.call("ui_state", "label_catalog", {}) or {}
        knob_cat = catalog.get("knobs") if isinstance(catalog, dict) else {}
        ep_cat = catalog.get("epistemic") if isinstance(catalog, dict) else {}

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 6)
        root.setSpacing(6)

        # --- Strip Compacto do Cockpit (sempre <= 6 controles primários) ---
        strip = QFrame()
        strip.setObjectName("motorCard")
        sh = QHBoxLayout(strip)
        sh.setContentsMargins(8, 4, 8, 4)
        sh.setSpacing(8)

        self.btn_left_drawer = QPushButton("🎛️ Analógico [8] (F1)")
        self.btn_left_drawer.setCheckable(True)
        self.btn_left_drawer.setToolTip("Abrir/fechar Rack de 8 Knobs Analógicos (F1)")
        self.btn_left_drawer.clicked.connect(lambda ch: self.toggle_drawer("left", ch))
        sh.addWidget(self.btn_left_drawer)

        self.mode_switch = SegmentedSelectorSwitch(
            [("cristal", "💎 Cristal"), ("torre", "🏛️ Torre"), ("radar", "📡 Radar")],
            "cristal",
        )
        self.mode_switch.currentChanged.connect(lambda mid: self.viewport_3d.set_mode(mid))
        sh.addWidget(self.mode_switch)

        self.btn_top_tools = QPushButton("🎨 Câmera & Skin (F3)")
        self.btn_top_tools.setCheckable(True)
        self.btn_top_tools.setToolTip("Abrir/fechar controles de órbita 3D e seletor de skins (F3)")
        self.btn_top_tools.clicked.connect(lambda ch: self.toggle_drawer("top", ch))
        sh.addWidget(self.btn_top_tools)

        sh.addStretch(1)

        self.budget_lbl = QLabel("HUD: 6 controles")
        self.budget_lbl.setObjectName("launcherMuted")
        sh.addWidget(self.budget_lbl)

        self.btn_right_drawer = QPushButton("🎚️ Lentes [0/6] (F2)")
        self.btn_right_drawer.setCheckable(True)
        self.btn_right_drawer.setToolTip("Abrir/fechar Chaves Epistêmicas e Arquitetura Vertical (F2)")
        self.btn_right_drawer.clicked.connect(lambda ch: self.toggle_drawer("right", ch))
        sh.addWidget(self.btn_right_drawer)
        root.addWidget(strip)

        # --- Gaveta Superior Colapsável (Câmera 3D + Skins) ---
        self.top_tools_bar = QFrame()
        self.top_tools_bar.setObjectName("motorCard")
        th = QHBoxLayout(self.top_tools_bar)
        th.setContentsMargins(10, 5, 10, 5)
        th.setSpacing(10)

        self.sw_orbit = ToggleSwitch("Órbita 3D", True)
        self.sw_orbit.toggled.connect(lambda v: self.viewport_3d.set_options(auto_orbit=v))
        self.sw_labels = ToggleSwitch("Rótulos 3D", True)
        self.sw_labels.toggled.connect(lambda v: self.viewport_3d.set_options(show_labels=v))
        self.sw_ghost = ToggleSwitch("Baseline Táxon", True)
        self.sw_ghost.toggled.connect(lambda v: self.viewport_3d.set_options(show_ghost=v))
        self.sw_particles = ToggleSwitch("Pulso Fluxo", True)
        self.sw_particles.toggled.connect(lambda v: self.viewport_3d.set_options(show_particles=v))
        th.addWidget(self.sw_orbit)
        th.addWidget(self.sw_labels)
        th.addWidget(self.sw_ghost)
        th.addWidget(self.sw_particles)
        th.addStretch(1)

        btn_prev_skin = QPushButton("◀")
        btn_prev_skin.setFixedWidth(28)
        btn_prev_skin.clicked.connect(lambda: on_skin_cycle(-1))
        self.skin_combo = QComboBox()
        self.skin_combo.setMinimumWidth(148)
        for sid, desc in skins_map.items():
            self.skin_combo.addItem(desc.name, sid)
        self.skin_combo.currentIndexChanged.connect(
            lambda _i: on_skin_selected(str(self.skin_combo.currentData() or ""))
            if (not self._syncing and self.skin_combo.currentData()) else None
        )
        btn_next_skin = QPushButton("▶")
        btn_next_skin.setFixedWidth(28)
        btn_next_skin.clicked.connect(lambda: on_skin_cycle(1))
        self.swatch_bar = SkinSwatchBar()
        th.addWidget(QLabel("Skin:"))
        th.addWidget(btn_prev_skin)
        th.addWidget(self.skin_combo)
        th.addWidget(btn_next_skin)
        th.addWidget(self.swatch_bar)
        self.top_tools_bar.setVisible(False)
        root.addWidget(self.top_tools_bar)

        # --- Corpo Principal: Drawer Esquerdo | Viewport 3D Hero | Drawer Direito ---
        body = QHBoxLayout()
        body.setSpacing(8)

        # Drawer Esquerdo (8 Knobs Analógicos)
        left_card = QFrame()
        left_card.setObjectName("motorCard")
        lv = QVBoxLayout(left_card)
        lv.setContentsMargins(8, 8, 8, 8)
        lv.setSpacing(6)
        lt = QLabel("🎛️ RACK ANALÓGICO (8 KNOBS)")
        lt.setObjectName("launcherAccent")
        lv.addWidget(lt)

        grid = QGridLayout()
        grid.setSpacing(4)
        for idx, kid in enumerate(KNOB_ORDER):
            meta_k = knob_cat.get(kid) if isinstance(knob_cat, dict) else None
            klbl = str(meta_k.get("label")) if isinstance(meta_k, dict) and meta_k.get("label") else FALLBACK_KNOB_LABELS[kid][0]
            ktip = str(meta_k.get("tip")) if isinstance(meta_k, dict) and meta_k.get("tip") else FALLBACK_KNOB_LABELS[kid][1]
            dial = RotaryAnalogKnob(klbl, 50)
            dial.setToolTip(f"{klbl}: {ktip} (Arraste/Scroll; duplo-clique reseta ao Baseline)")
            dial.valueChanged.connect(lambda val, k=kid: self._emit_knob(k, val))
            self.knobs[kid] = dial
            grid.addWidget(dial, idx // 2, idx % 2, Qt.AlignmentFlag.AlignCenter)
        lv.addLayout(grid)

        prow = QHBoxLayout()
        btn_reset = QPushButton("↺ Baseline")
        btn_reset.setToolTip("Restaurar os 8 knobs ao Baseline original do Táxon")
        btn_reset.clicked.connect(on_reset_baseline)
        btn_focus = QPushButton("⚡ Rigor+")
        btn_focus.setToolTip("Preset cirúrgico: Rigor/Listas/Pragmatismo altos, Densidade baixa")
        btn_focus.clicked.connect(lambda: self._apply_quick_knobs({"rigor": 95, "listas": 95, "critica": 90, "seguranca": 85, "densidade": 35, "pragmatismo": 95}))
        btn_mut = QPushButton("🎲 Mutar")
        btn_mut.setToolTip("Exploração controlada dos 8 knobs")
        btn_mut.clicked.connect(self._randomize_knobs)
        prow.addWidget(btn_reset)
        prow.addWidget(btn_focus)
        prow.addWidget(btn_mut)
        lv.addLayout(prow)
        lv.addStretch(1)

        self.left_drawer = QScrollArea()
        self.left_drawer.setWidgetResizable(True)
        self.left_drawer.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.left_drawer.setMinimumWidth(240)
        self.left_drawer.setMaximumWidth(274)
        self.left_drawer.setWidget(left_card)
        self.left_drawer.setVisible(False)
        body.addWidget(self.left_drawer)

        # Centro Hero: Viewport 3D Gamificado
        self.viewport_3d = AttrMap3DWidget(lua_bridge)
        self.viewport_3d.nodeActivated.connect(self._on_3d_node_clicked)
        body.addWidget(self.viewport_3d, 1)

        # Drawer Direito: Chaves Epistêmicas + Sistema + Camadas
        right_card = QFrame()
        right_card.setObjectName("motorCard")
        rv = QVBoxLayout(right_card)
        rv.setContentsMargins(8, 8, 8, 8)
        rv.setSpacing(6)

        rt = QLabel("🎚️ LENTES EPISTÊMICAS (6 EIXOS)")
        rt.setObjectName("launcherAccent")
        rv.addWidget(rt)

        for axis in EPISTEMIC_AXES:
            meta_e = ep_cat.get(axis.id) if isinstance(ep_cat, dict) else None
            elbl = str(meta_e.get("label")) if isinstance(meta_e, dict) and meta_e.get("label") else axis.title
            etip = str(meta_e.get("tip")) if isinstance(meta_e, dict) and meta_e.get("tip") else axis.title
            row = QHBoxLayout()
            row.setSpacing(4)
            sw = ToggleSwitch(f"{axis.icon} {elbl}", False)
            sw.setToolTip(f"{elbl}: {etip}")
            sw.toggled.connect(lambda ch, aid=axis.id: self._emit_ep(aid, ch, self.ep_dials[aid].value()))
            mdial = RotaryAnalogKnob(elbl, axis.default_intensity, compact=True)
            mdial.setToolTip(f"Intensidade de {elbl} (0–100)")
            mdial.valueChanged.connect(lambda val, aid=axis.id: self._emit_ep(aid, val > 0, val))
            self.ep_switches[axis.id] = sw
            self.ep_dials[axis.id] = mdial
            row.addWidget(sw, 1)
            row.addWidget(mdial)
            rv.addLayout(row)

        sep = QLabel("⚙️ SISTEMA DO COCKPIT")
        sep.setObjectName("launcherAccent")
        rv.addWidget(sep)

        self.ui_mode_switch = SegmentedSelectorSwitch([("visual", "✨ Visual"), ("discreto", "🕶️ Discreto")], "visual")
        self.ui_mode_switch.currentChanged.connect(lambda v: None if self._syncing else on_ui_mode_changed(v))
        rv.addWidget(self.ui_mode_switch)

        self.hud_switch = SegmentedSelectorSwitch([("compacto", "Escala P"), ("padrao", "Escala M"), ("expandido", "Escala G")], "padrao")
        self.hud_switch.currentChanged.connect(lambda v: None if self._syncing else on_hud_changed(v))
        rv.addWidget(self.hud_switch)

        self.sw_contrast = ToggleSwitch("Alto Contraste (Skin)", True)
        self.sw_contrast.toggled.connect(lambda v: None if self._syncing else on_contrast_changed(v))
        rv.addWidget(self.sw_contrast)

        self.sw_all_mods = ToggleSwitch("Carregar Todos Módulos", False)
        self.sw_all_mods.toggled.connect(lambda v: None if self._syncing else on_all_modules_changed(v))
        rv.addWidget(self.sw_all_mods)

        lt_lbl = QLabel("🏛️ ARQUITETURA VERTICAL")
        lt_lbl.setObjectName("launcherAccent")
        rv.addWidget(lt_lbl)
        for lid, ltitle in (("kernel", "L1 Kernel"), ("libs", "L2 Libs"), ("taxon", "L3 Táxon"), ("epistemic", "L4 Epist."), ("build", "L5 Build")):
            lr = QHBoxLayout()
            nm = QLabel(ltitle)
            nm.setFixedWidth(72)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(True)
            bar.setFixedHeight(14)
            self.layer_bars[lid] = bar
            lr.addWidget(nm)
            lr.addWidget(bar, 1)
            rv.addLayout(lr)

        rv.addStretch(1)

        self.right_drawer = QScrollArea()
        self.right_drawer.setWidgetResizable(True)
        self.right_drawer.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.right_drawer.setMinimumWidth(272)
        self.right_drawer.setMaximumWidth(316)
        self.right_drawer.setWidget(right_card)
        self.right_drawer.setVisible(False)
        body.addWidget(self.right_drawer)

        root.addLayout(body, 1)
        self._bind_shortcuts()
        self._apply_lua_layout()

    def _bind_shortcuts(self) -> None:
        for key, target in (("F1", "left"), ("F2", "right"), ("F3", "top")):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda t=target: self.toggle_drawer(t))
        sc_esc = QShortcut(QKeySequence("Escape"), self)
        sc_esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc_esc.activated.connect(self.collapse_to_focus)

    def toggle_drawer(self, which: str, forced: bool | None = None) -> None:
        self._focus_mode = False
        if which == "left":
            self._left_open = (not self._left_open) if forced is None else bool(forced)
            self._last_toggled = "left"
        elif which == "right":
            self._right_open = (not self._right_open) if forced is None else bool(forced)
            self._last_toggled = "right"
        elif which == "top":
            self._top_tools_open = (not self._top_tools_open) if forced is None else bool(forced)
        self._apply_lua_layout()

    def collapse_to_focus(self) -> None:
        self._focus_mode = True
        self._apply_lua_layout()

    def toggle_focus_mode(self) -> None:
        if self._left_open or self._right_open or self._top_tools_open:
            self.collapse_to_focus()
        else:
            self._focus_mode = False
            self._left_open = True
            self._last_toggled = "left"
            self._apply_lua_layout()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._apply_lua_layout()

    def _apply_lua_layout(self) -> dict[str, Any]:
        st = self.lua.call("ui_state", "compute_layout", {
            "width": max(640, self.width()),
            "left_open": self._left_open,
            "right_open": self._right_open,
            "top_tools_open": self._top_tools_open,
            "focus_mode": self._focus_mode,
            "last_toggled": self._last_toggled,
            "prompt_words": int(self._last_meta.get("prompt_words", 0)),
            "dirty": bool(self._last_meta.get("dirty", False)),
            "has_crit": self._last_has_crit,
            "ep_active": self._last_ep_active,
        })
        if not st:
            pw = int(self._last_meta.get("prompt_words", 0))
            dirty = bool(self._last_meta.get("dirty", False))
            if self._last_has_crit:
                fb_badge = {"code": "ALERTA", "color_key": "danger", "detail": "Risco alto de alucinação"}
            elif dirty:
                fb_badge = {"code": "MODIFICADO", "color_key": "warn", "detail": "Alterações não salvas"}
            elif pw <= 0:
                fb_badge = {"code": "VAZIO", "color_key": "muted", "detail": "Nenhum prompt sintetizado"}
            else:
                fb_badge = {"code": "PRONTO", "color_key": "good", "detail": f"{pw} palavras · {self._last_ep_active}/6 lentes"}
            st = {
                "left_open": self._left_open,
                "right_open": self._right_open,
                "top_tools_open": self._top_tools_open,
                "visible_controls": 6 + (11 if self._left_open else 0) + (16 if self._right_open else 0) + (8 if self._top_tools_open else 0),
                "station_slots": 4 if self.width() >= 1040 else 3,
                "state_badge": fb_badge,
            }
        self._left_open = bool(st.get("left_open", False))
        self._right_open = bool(st.get("right_open", False))
        self._top_tools_open = bool(st.get("top_tools_open", False))
        self._last_layout_state = st

        self.left_drawer.setVisible(self._left_open)
        self.right_drawer.setVisible(self._right_open)
        self.top_tools_bar.setVisible(self._top_tools_open)

        for btn, val in (
            (self.btn_left_drawer, self._left_open),
            (self.btn_right_drawer, self._right_open),
            (self.btn_top_tools, self._top_tools_open),
        ):
            btn.blockSignals(True)
            btn.setChecked(val)
            btn.blockSignals(False)

        vc = int(st.get("visible_controls", 6))
        clamped_tag = " · Auto-Foco" if st.get("clamped") else ""
        self.budget_lbl.setText(f"HUD: {vc} ativos{clamped_tag}")
        return st

    def latest_layout_state(self) -> dict[str, Any]:
        return dict(self._last_layout_state)

    def _emit_knob(self, key: str, val: int) -> None:
        if not self._syncing:
            self._on_knob_changed(key, val)

    def _emit_ep(self, axis_id: str, enabled: bool, intensity: int) -> None:
        if not self._syncing:
            self._on_epistemic_changed(axis_id, enabled, intensity)

    def _apply_quick_knobs(self, vals: dict[str, int]) -> None:
        for k, v in vals.items():
            if k in self.knobs:
                self.knobs[k].setValue(int(v), emit_signal=True)

    def _randomize_knobs(self) -> None:
        for k in self.knobs:
            self.knobs[k].setValue(self._rng.randint(25, 98), emit_signal=True)

    def _on_3d_node_clicked(self, kind: str, node_id: str) -> None:
        if kind == "knob" and node_id in self.knobs:
            self.toggle_drawer("left", True)
            self.knobs[node_id].trigger_pulse()
        elif kind == "epistemic" and node_id in self.ep_dials:
            self.toggle_drawer("right", True)
            self.ep_dials[node_id].trigger_pulse()
        elif kind == "layer":
            self.mode_switch.setCurrentId("torre", emit_signal=True)

    def apply_skin_tokens(self, tokens: dict[str, Any], skin_id: str) -> None:
        self._syncing = True
        try:
            idx = self.skin_combo.findData(skin_id)
            if idx >= 0:
                self.skin_combo.setCurrentIndex(idx)
        finally:
            self._syncing = False

        self.swatch_bar.apply_tokens(tokens)
        self.mode_switch.apply_tokens(tokens)
        self.ui_mode_switch.apply_tokens(tokens)
        self.hud_switch.apply_tokens(tokens)
        for sw in (self.sw_orbit, self.sw_labels, self.sw_ghost, self.sw_particles, self.sw_contrast, self.sw_all_mods):
            sw.apply_tokens(tokens)
        for d in self.knobs.values():
            d.apply_tokens(tokens)
        for sw in self.ep_switches.values():
            sw.apply_tokens(tokens)
        for d in self.ep_dials.values():
            d.apply_tokens(tokens)
        self.viewport_3d.apply_tokens(tokens)

    def sync_system_controls(self, *, ui_mode: str, hud_size: str, high_contrast: bool, all_modules: bool) -> None:
        self._syncing = True
        try:
            self.ui_mode_switch.setCurrentId(ui_mode, emit_signal=False)
            self.hud_switch.setCurrentId(hud_size, emit_signal=False)
            self.sw_contrast.setChecked(high_contrast, emit_signal=False)
            self.sw_all_mods.setChecked(all_modules, emit_signal=False)
        finally:
            self._syncing = False
        self.viewport_3d.set_options(discreto=(ui_mode == "discreto"))

    def update_state(
        self,
        *,
        knobs: dict[str, int],
        baseline: dict[str, int],
        epistemic_intensities: dict[str, int],
        epistemic_enabled: dict[str, bool],
        meta: dict[str, Any],
    ) -> dict[str, Any]:
        self._syncing = True
        try:
            for k, dial in self.knobs.items():
                if k in baseline:
                    dial.setBaseline(int(baseline[k]))
                if k in knobs:
                    dial.setValue(int(knobs[k]), emit_signal=False)
            for aid, sw in self.ep_switches.items():
                sw.setChecked(bool(epistemic_enabled.get(aid, False)), emit_signal=False)
            for aid, md in self.ep_dials.items():
                if aid in epistemic_intensities:
                    md.setValue(int(epistemic_intensities[aid]), emit_signal=False)
        finally:
            self._syncing = False

        ep_active_map = {aid: (epistemic_intensities.get(aid, 0) if epistemic_enabled.get(aid) else 0) for aid in self.ep_switches}
        metrics = self.lua.call("metrics_engine", "evaluate", {
            "knobs": knobs,
            "baseline": baseline,
            "epistemic": ep_active_map,
            "meta": meta,
        }) or {}

        self._last_meta = dict(meta)
        self._last_ep_active = int(metrics.get("ep_active_count", 0))
        alerts = metrics.get("alerts") or []
        self._last_has_crit = any(str(a.get("level", "")) == "crit" for a in alerts)
        self.btn_right_drawer.setText(f"🎚️ Lentes [{self._last_ep_active}/6] (F2)")

        loads = metrics.get("layer_loads") or {}
        for lid, bar in self.layer_bars.items():
            bar.setValue(int(round(float(loads.get(lid, 0.2)) * 100)))

        self.viewport_3d.set_state(
            knobs=knobs,
            baseline=baseline,
            epistemic=ep_active_map,
            metrics=metrics,
        )
        return self._apply_lua_layout()
