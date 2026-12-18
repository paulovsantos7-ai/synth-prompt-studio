"""Barra PyQt6 'Objetivos' + controlador acoplável de forma não-invasiva a ArchetypeInventoryWidget."""
from __future__ import annotations

import sys
import time
from typing import Any, Sequence

from PyQt6.QtCore import QEvent, QObject, QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QKeySequence, QMouseEvent, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.objective_router import (
    ALL_OBJECTIVE,
    OBJECTIVE_MAP,
    OBJECTIVES,
    FilterResult,
    ObjectivePrefsStore,
    ObjectiveRouter,
    get_objective_prefs_store,
)


def _detect_light(tokens: dict[str, Any] | None, widget: QWidget | None = None) -> bool:
    if tokens:
        if str(tokens.get("id", "") or "").lower() == "paper_daylight":
            return True
        bg = QColor(str(tokens.get("bg_deep") or tokens.get("bg") or ""))
        if bg.isValid():
            return bg.lightnessF() > 0.62
    if widget is not None:
        col = widget.window().palette().window().color()
        if col.isValid():
            return col.lightnessF() > 0.62
    return True


def _try_get_telemetry_store() -> Any | None:
    try:
        from synth_prompt.core.persona_telemetry import get_telemetry_store

        return get_telemetry_store()
    except Exception:
        return None


class ObjectiveFilterBar(QFrame):
    """Pílulas de intenção (6 Objetivos + Todos) + modo Só Top 3 + ação rápida 'Usar #1'."""

    objective_changed = pyqtSignal(str)
    top3_toggled = pyqtSignal(bool)
    pick_top_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("objectiveFilterBar")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._buttons: dict[str, QPushButton] = {}
        self._id_order: list[str] = [ALL_OBJECTIVE.id, *[o.id for o in OBJECTIVES]]
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._current_id = "all"
        self._is_light = True
        self._build_ui()
        self.apply_theme(is_light=True)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(4)

        # Linha 1: Objetivo + pílulas
        row1 = QHBoxLayout()
        row1.setSpacing(5)
        lbl = QLabel("OBJETIVO:")
        f_lbl = QFont()
        f_lbl.setPixelSize(10)
        f_lbl.setBold(True)
        lbl.setFont(f_lbl)
        row1.addWidget(lbl)

        for idx, oid in enumerate(self._id_order):
            spec = OBJECTIVE_MAP[oid]
            btn = QPushButton(f"{spec.icon} {spec.label}")
            btn.setCheckable(True)
            btn.setObjectName("objPill")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(f"{spec.hint} (Atalho: Alt+{idx})")
            btn.setChecked(oid == "all")
            self._group.addButton(btn, idx)
            self._buttons[oid] = btn
            row1.addWidget(btn)

        self._group.idClicked.connect(self._on_group_clicked)
        row1.addStretch(1)

        self.btn_top3 = QPushButton("★ Só Top 3")
        self.btn_top3.setCheckable(True)
        self.btn_top3.setObjectName("objUtilBtn")
        self.btn_top3.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_top3.setToolTip("Exibe apenas as 3 personas mais alinhadas ao objetivo ativo")
        self.btn_top3.toggled.connect(self.top3_toggled.emit)
        row1.addWidget(self.btn_top3)

        self.btn_pick_top = QPushButton("▶ Usar #1")
        self.btn_pick_top.setObjectName("objCtaBtn")
        self.btn_pick_top.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pick_top.setToolTip("Seleciona e foca imediatamente a persona #1 recomendada")
        self.btn_pick_top.clicked.connect(self.pick_top_clicked.emit)
        row1.addWidget(self.btn_pick_top)

        root.addLayout(row1)

        # Linha 2: Dica contextual + contador + top 3 + limpar
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.hint_lbl = QLabel(ALL_OBJECTIVE.hint)
        f_hint = QFont()
        f_hint.setPixelSize(10)
        self.hint_lbl.setFont(f_hint)
        row2.addWidget(self.hint_lbl, 1)

        self.stats_lbl = QLabel("")
        f_st = QFont("Monospace")
        f_st.setPixelSize(10)
        self.stats_lbl.setFont(f_st)
        row2.addWidget(self.stats_lbl)

        self.btn_reset = QPushButton("Limpar")
        self.btn_reset.setObjectName("objResetBtn")
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self.reset_clicked.emit)
        self.btn_reset.setVisible(False)
        row2.addWidget(self.btn_reset)
        root.addLayout(row2)

    def _on_group_clicked(self, idx: int) -> None:
        if 0 <= idx < len(self._id_order):
            oid = self._id_order[idx]
            self._current_id = oid
            self.objective_changed.emit(oid)

    def set_active_silent(self, objective_id: str, top3_only: bool) -> None:
        oid = objective_id if objective_id in self._buttons else "all"
        self._current_id = oid
        self._group.blockSignals(True)
        self._buttons[oid].setChecked(True)
        self._group.blockSignals(False)
        self.btn_top3.blockSignals(True)
        self.btn_top3.setChecked(bool(top3_only))
        self.btn_top3.blockSignals(False)

    def set_counts(self, counts: dict[str, int]) -> None:
        for oid, btn in self._buttons.items():
            spec = OBJECTIVE_MAP[oid]
            n = int(counts.get(oid, 0))
            btn.setText(f"{spec.label} ({n})" if self.property("hgCompact") else f"{spec.icon} {spec.label} ({n})")

    def update_result(self, res: FilterResult, *, median_ttfa_ms: float | None = None) -> None:
        oid = res.objective.id
        is_filtered = oid != "all"
        self.btn_reset.setVisible(is_filtered)
        self.btn_pick_top.setEnabled(bool(res.ranked))

        if not is_filtered:
            self.hint_lbl.setText(
                f"{res.objective.hint} · Escolha 1 objetivo acima (-{res.entropy_reduction_pct:.0f}% entropia de decisão)."
            )
            ttfa_txt = "" if median_ttfa_ms is None else f" · TTFA {median_ttfa_ms / 1000.0:.1f}s"
            self.stats_lbl.setText(f"{res.total_source}/{res.total_source} personas{ttfa_txt}")
            return

        top_names = [str(getattr(r.spec, "archetype", r.taxon_id))[:22] for r in res.ranked[:3]]
        top_str = " · ".join(f"#{i + 1} {name}" for i, name in enumerate(top_names))
        fb = " [Fallback Top 3]" if res.used_fallback else ""
        self.hint_lbl.setText(f"{res.objective.hint}  |  {top_str}{fb}")
        ttfa_txt = "" if median_ttfa_ms is None else f" · TTFA {median_ttfa_ms / 1000.0:.1f}s"
        self.stats_lbl.setText(f"{len(res.ranked)}/{res.total_source} · -{res.entropy_reduction_pct:.0f}% bits{ttfa_txt}")

    def apply_theme(self, *, is_light: bool) -> None:
        self._is_light = bool(is_light)
        if self.property('hgCompact'):
            from synth_prompt.ui.holy_grail_taxonomy import style_objectives
            style_objectives(self,is_light);return
        if is_light:
            bg = "#F4EFE4"
            border = "#1E242B"
            txt = "#11161D"
            muted = "#4A5568"
            pill_bg = "#FAF7F0"
            active_bg = "#B45309"
            active_fg = "#FAF7F0"
            cta_bg = "#7F1D1D"
            cta_fg = "#FAF7F0"
        else:
            bg = "#111A2C"
            border = "#334155"
            txt = "#F8FAFC"
            muted = "#94A3B8"
            pill_bg = "#1A263D"
            active_bg = "#38BDF8"
            active_fg = "#081220"
            cta_bg = "#059669"
            cta_fg = "#F8FAFC"

        self.setStyleSheet(
            f"""
            QFrame#objectiveFilterBar {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 7px;
            }}
            QLabel {{
                color: {txt};
                background: transparent;
                border: none;
            }}
            QPushButton#objPill, QPushButton#objUtilBtn, QPushButton#objResetBtn {{
                background-color: {pill_bg};
                color: {txt};
                border: 1px solid {border};
                border-radius: 5px;
                padding: 3px 8px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton#objPill:checked, QPushButton#objUtilBtn:checked {{
                background-color: {active_bg};
                color: {active_fg};
                border-color: {active_bg};
            }}
            QPushButton#objCtaBtn {{
                background-color: {cta_bg};
                color: {cta_fg};
                border: 1px solid {cta_bg};
                border-radius: 5px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton#objCtaBtn:disabled {{
                opacity: 0.45;
            }}
            QPushButton#objResetBtn {{
                color: {muted};
                padding: 2px 7px;
            }}
            """
        )


class ObjectiveFilterController(QObject):
    """Acopla ObjectiveFilterBar a ArchetypeInventoryWidget preservando layout, skin e HUD."""

    def __init__(
        self,
        inventory_widget: QWidget,
        *,
        router: ObjectiveRouter | None = None,
        prefs_store: ObjectivePrefsStore | None = None,
        telemetry_store: Any | None = None,
    ) -> None:
        super().__init__(inventory_widget)
        self._inv = inventory_widget
        self._router = router or ObjectiveRouter()
        self._prefs = prefs_store or get_objective_prefs_store()
        self._telemetry = telemetry_store if telemetry_store is not None else _try_get_telemetry_store()
        self._bar = ObjectiveFilterBar(inventory_widget)
        self._shortcuts: list[QShortcut] = []

        self._source_records: list[Any] = self._snapshot_existing_records()
        self._last_result: FilterResult | None = None
        self._internal_populate = False
        self._filter_started_at = time.monotonic()

        snap = self._prefs.snapshot()
        self._active_obj = snap.last_objective
        self._top3_only = snap.top3_only
        self._bar.set_active_silent(self._active_obj, self._top3_only)

        self._orig_populate = getattr(inventory_widget, "populate_records", None)
        self._orig_apply_skin = getattr(inventory_widget, "apply_skin_tokens", None)

        self._mount_into_layout()
        self._install_wrappers()
        self._install_shortcuts()

        self._bar.objective_changed.connect(self.set_objective)
        self._bar.top3_toggled.connect(self.set_top3_only)
        self._bar.pick_top_clicked.connect(self.pick_top_persona)
        self._bar.reset_clicked.connect(lambda: self.set_objective("all"))

        self._bar.apply_theme(is_light=_detect_light(None, inventory_widget))
        self._apply_current_filter(persist=False)

    @property
    def bar(self) -> ObjectiveFilterBar:
        return self._bar

    @property
    def last_result(self) -> FilterResult | None:
        return self._last_result

    def _snapshot_existing_records(self) -> list[Any]:
        seen: set[str] = set()
        out: list[Any] = []
        recs = getattr(self._inv, "_records", None)
        if isinstance(recs, (list, tuple)) and recs:
            for spec in recs:
                sid = str(getattr(spec, "id", "") or "").strip()
                if sid and sid not in seen:
                    seen.add(sid)
                    out.append(spec)
            if out:
                return out
        cards = getattr(self._inv, "_cards", None)
        if isinstance(cards, dict):
            for card in cards.values():
                spec = getattr(card, "spec", None)
                sid = str(getattr(spec, "id", "") or "").strip()
                if spec is not None and sid and sid not in seen:
                    seen.add(sid)
                    out.append(spec)
        return out

    def _mount_into_layout(self) -> None:
        from synth_prompt.ui.holy_grail_taxonomy import mount_objectives  # SYNTH_HOLY_GRAIL_V1
        if mount_objectives(self):return
        lay = self._inv.layout()
        if isinstance(lay, QVBoxLayout):
            lay.insertWidget(0, self._bar)
            self._bar.show()
        else:
            print(
                "[AVISO] ObjectiveFilterController: layout de ArchetypeInventoryWidget não é QVBoxLayout; "
                "barra mantida em modo API.",
                file=sys.stderr,
            )

    def _install_wrappers(self) -> None:
        if callable(self._orig_populate):
            def _wrapped_populate(records: Sequence[Any], *args: Any, **kwargs: Any) -> Any:
                if self._internal_populate:
                    return self._orig_populate(records, *args, **kwargs)
                self._internal_populate = True
                try:
                    self._orig_populate(records, *args, **kwargs)
                finally:
                    self._internal_populate = False
                self._source_records = self._snapshot_existing_records()
                return self._apply_current_filter(
                    persist=False,
                    already_populated_full=True,
                )

            setattr(self._inv, "populate_records", _wrapped_populate)

        if callable(self._orig_apply_skin):
            def _wrapped_skin(tokens: dict[str, Any], *args: Any, **kwargs: Any) -> Any:
                res = self._orig_apply_skin(tokens, *args, **kwargs)
                self._bar.apply_theme(is_light=_detect_light(tokens, self._inv))
                return res

            setattr(self._inv, "apply_skin_tokens", _wrapped_skin)

    def _install_shortcuts(self) -> None:
        id_order = [ALL_OBJECTIVE.id, *[o.id for o in OBJECTIVES]]
        for idx, oid in enumerate(id_order):
            sc = QShortcut(QKeySequence(f"Alt+{idx}"), self._inv)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda target=oid: self.set_objective(target))
            self._shortcuts.append(sc)

    def set_objective(self, objective_id: str) -> FilterResult:
        self._active_obj = objective_id if objective_id in OBJECTIVE_MAP else "all"
        self._filter_started_at = time.monotonic()
        self._bar.set_active_silent(self._active_obj, self._top3_only)
        return self._apply_current_filter(persist=True)

    def set_top3_only(self, enabled: bool) -> FilterResult:
        self._top3_only = bool(enabled)
        self._bar.set_active_silent(self._active_obj, self._top3_only)
        self._prefs.set_top3_only(self._top3_only)
        return self._apply_current_filter(persist=False)

    def _apply_current_filter(
        self,
        *,
        persist: bool,
        already_populated_full: bool = False,
    ) -> FilterResult:
        if persist:
            self._prefs.record_switch(self._active_obj)

        counts = self._router.count_by_objective(self._source_records, telemetry_store=self._telemetry)
        self._bar.set_counts(counts)

        res = self._router.filter_for_objective(
            self._source_records,
            self._active_obj,
            top3_only=self._top3_only,
            telemetry_store=self._telemetry,
        )
        self._last_result = res

        is_unfiltered = self._active_obj == "all" and not self._top3_only
        target_specs = [r.spec for r in res.ranked]
        allowed_ids = {r.taxon_id for r in res.ranked}

        if self._source_records and not (already_populated_full and is_unfiltered):
            apply_filters = getattr(self._inv, "_apply_filters", None)
            if hasattr(self._inv, "_records") and callable(apply_filters):
                try:
                    self._inv._records = list(target_specs)
                    rebuild_chips = getattr(self._inv, "_rebuild_keyword_chips", None)
                    if callable(rebuild_chips):
                        rebuild_chips()
                    apply_filters()
                except Exception as exc:
                    print(f"[ERRO] Falha em _apply_filters ({exc}); usando fallback visibility.", file=sys.stderr)
                    self._fallback_visibility(allowed_ids)
            elif callable(self._orig_populate):
                self._internal_populate = True
                try:
                    self._orig_populate(target_specs)
                except Exception as exc:
                    print(f"[ERRO] Falha em populate_records filtrado ({exc}); usando fallback visibility.", file=sys.stderr)
                finally:
                    self._internal_populate = False
                self._fallback_visibility(allowed_ids)

            # SYNTH_HG_POLISH_V3
            # A busca/categoria deve continuar intersectada com o objetivo.
            if hasattr(self._inv,"_hg_shell"):
                allowed_ids = set(getattr(self._inv,"_visible_ids",allowed_ids))
            cards = getattr(self._inv, "_cards", None)
            if isinstance(cards, dict):
                for sid, card in cards.items():
                    if isinstance(card, QWidget):
                        card.setVisible(sid in allowed_ids)

            select_fn = getattr(self._inv, "select_taxon_by_id", None)
            sel_id = str(getattr(self._inv, "_selected_id", "") or "")
            if callable(select_fn) and target_specs and sel_id not in allowed_ids:
                try:
                    if hasattr(self._inv,"_hg_shell"):
                        visible=getattr(self._inv,"_visible_ids",[])
                        if visible:select_fn(visible[0],emit_signal=True)
                    else:select_fn(str(getattr(target_specs[0], "id", "")))
                except Exception:
                    pass

        snap = self._prefs.snapshot()
        self._bar.update_result(res, median_ttfa_ms=snap.median_ttfa_ms())
        return res

    def _fallback_visibility(self, visible_ids: set[str]) -> None:
        cards = getattr(self._inv, "_cards", None)
        if not isinstance(cards, dict):
            return
        for sid, card in cards.items():
            if isinstance(card, QWidget):
                card.setVisible(sid in visible_ids)

    def pick_top_persona(self) -> str | None:
        if self._last_result is None or not self._last_result.ranked:
            return None
        top = self._last_result.ranked[0]
        ttfa_ms = max(0.0, (time.monotonic() - self._filter_started_at) * 1000.0)
        self._prefs.record_top1_pick(ttfa_ms)
        self._bar.update_result(self._last_result, median_ttfa_ms=self._prefs.snapshot().median_ttfa_ms())

        cards = getattr(self._inv, "_cards", None)
        card = cards.get(top.taxon_id) if isinstance(cards, dict) else None
        if isinstance(card, QWidget):
            node = card.parentWidget()
            while node is not None and node is not self._inv.window():
                if isinstance(node, QScrollArea):
                    node.ensureWidgetVisible(card)
                    break
                node = node.parentWidget()
            card.setFocus()

        select_fn = getattr(self._inv, "select_taxon_by_id", None)
        if callable(select_fn):
            select_fn(top.taxon_id)
            return top.taxon_id

        if isinstance(card, QWidget):
            local_f = QPointF(card.rect().center())
            global_f = QPointF(card.mapToGlobal(card.rect().center()))
            for et, btns in (
                (QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton),
            ):
                ev = QMouseEvent(
                    et, local_f, local_f, global_f,
                    Qt.MouseButton.LeftButton, btns, Qt.KeyboardModifier.NoModifier,
                )
                QApplication.sendEvent(card, ev)
        return top.taxon_id

    def detach(self) -> None:
        if callable(self._orig_populate):
            setattr(self._inv, "populate_records", self._orig_populate)
        if callable(self._orig_apply_skin):
            setattr(self._inv, "apply_skin_tokens", self._orig_apply_skin)
        lay = self._inv.layout()
        if lay is not None:
            lay.removeWidget(self._bar)
        self._bar.setParent(None)
        self._bar.deleteLater()
        for sc in self._shortcuts:
            sc.setEnabled(False)
            sc.deleteLater()
        self._shortcuts.clear()


def attach_objective_filter(
    inventory_widget: QWidget,
    *,
    prefs_store: ObjectivePrefsStore | None = None,
    telemetry_store: Any | None = None,
) -> ObjectiveFilterController:
    """Anexa de forma idempotente o filtro de Objetivos a um ArchetypeInventoryWidget."""
    existing = getattr(inventory_widget, "_sp_obj_ctrl", None)
    if isinstance(existing, ObjectiveFilterController):
        return existing
    ctrl = ObjectiveFilterController(
        inventory_widget,
        prefs_store=prefs_store,
        telemetry_store=telemetry_store,
    )
    setattr(inventory_widget, "_sp_obj_ctrl", ctrl)
    return ctrl
