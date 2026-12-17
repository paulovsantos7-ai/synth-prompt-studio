"""Componente PyQt6 que adiciona tooltips etimológicos ricos e cartão 'Por que esse nome?' à Árvore Filogenética."""
from __future__ import annotations

import sys
from typing import Any

from PyQt6.QtCore import QEvent, QModelIndex, QObject, Qt, QTimer
from PyQt6.QtGui import QColor, QHelpEvent
from PyQt6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolTip,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.taxonomy_glossary import (
    CladeExplanation,
    clean_clade_name,
    detect_rank_from_hint,
    explain_node,
)

_PHYLO_MARKERS = (
    "investigatio",
    "architectura",
    "strategia",
    "episteme",
    "codex vivus",
    "imperium",
)


def _detect_light(widget: QWidget) -> bool:
    win = widget.window()
    if win is not None:
        col = win.palette().window().color()
        if col.isValid():
            return col.lightnessF() > 0.62
    return True


def is_phylo_tree(widget: QWidget) -> bool:
    if not isinstance(widget, QTreeView):
        return False
    model = widget.model()
    if model is None:
        return False
    rows = model.rowCount()
    if rows <= 0:
        return False
    hits = 0
    for r in range(min(rows, 25)):
        idx = model.index(r, 0)
        txt = str(idx.data(Qt.ItemDataRole.DisplayRole) or "").lower()
        if any(m in txt for m in _PHYLO_MARKERS):
            hits += 1
        elif model.rowCount(idx) > 0:
            for cr in range(min(model.rowCount(idx), 6)):
                ctxt = str(model.index(cr, 0, idx).data(Qt.ItemDataRole.DisplayRole) or "").lower()
                if any(m in ctxt for m in _PHYLO_MARKERS):
                    hits += 1
                    break
    return hits >= 2


def explanation_for_index(idx: QModelIndex) -> CladeExplanation | None:
    if not idx.isValid():
        return None
    col0 = idx.siblingAtColumn(0)
    col1 = idx.siblingAtColumn(1)
    raw_name = str(col0.data(Qt.ItemDataRole.DisplayRole) or "").strip()
    if not raw_name:
        return None
    raw_sub = str(col1.data(Qt.ItemDataRole.DisplayRole) or "").strip() if col1.isValid() and col1 != col0 else ""
    orig_tip = str(col0.data(Qt.ItemDataRole.ToolTipRole) or "").strip()

    parents: list[str] = []
    cur = col0.parent()
    while cur.isValid():
        pname = clean_clade_name(str(cur.data(Qt.ItemDataRole.DisplayRole) or ""))
        if pname:
            parents.append(pname)
        cur = cur.parent()
    parents.reverse()

    rank_key = detect_rank_from_hint(orig_tip, len(parents))
    return explain_node(
        raw_name,
        rank_key,
        parent_chain=parents,
        raw_subtitle=raw_sub,
        orig_tooltip=orig_tip,
    )


class CladeExplainerPanel(QFrame):
    """Faixa compacta e retrátil exibindo etimologia, motivo do nome e lógica hierárquica do nó selecionado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cladeExplainerPanel")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self._last_exp: CladeExplanation | None = None
        self._collapsed = False
        self._is_light = True
        self._build_ui()
        self.apply_theme(is_light=True)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 5, 8, 5)
        outer.setSpacing(3)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self.title_lbl = QLabel("Por que esse nome? (clique ou passe o mouse em um Reino, Filo, Ordem ou Família)")
        self.title_lbl.setStyleSheet("font-weight: 700; font-size: 11px;")
        hdr.addWidget(self.title_lbl, 1)

        self.btn_toggle = QPushButton("Ocultar")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setFixedHeight(20)
        self.btn_toggle.clicked.connect(self._toggle_collapsed)
        hdr.addWidget(self.btn_toggle)
        outer.addLayout(hdr)

        self.body_lbl = QLabel("")
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        outer.addWidget(self.body_lbl)
        self.body_lbl.setVisible(False)

    def _toggle_collapsed(self) -> None:
        self._collapsed = not self._collapsed
        self.btn_toggle.setText("Mostrar" if self._collapsed else "Ocultar")
        self.body_lbl.setVisible(not self._collapsed and self._last_exp is not None)

    def set_explanation(self, exp: CladeExplanation | None) -> None:
        self._last_exp = exp
        if exp is None:
            self.title_lbl.setText("Por que esse nome? (clique ou passe o mouse em um Reino, Filo, Ordem ou Família)")
            self.body_lbl.setVisible(False)
            return
        self.title_lbl.setText(f"Por que '{exp.name}'?  [{exp.rank_label} · {exp.rank_latin}]")
        self.body_lbl.setText(exp.to_panel_html(is_light=self._is_light))
        self.body_lbl.setVisible(not self._collapsed)

    def apply_theme(self, *, is_light: bool) -> None:
        self._is_light = bool(is_light)
        if is_light:
            bg, border, fg, btn_bg = "#F4EFE4", "#C9BEAA", "#11161D", "#FAF7F0"
        else:
            bg, border, fg, btn_bg = "#111A2C", "#334155", "#F8FAFC", "#1E293B"
        self.setStyleSheet(
            f"""
            QFrame#cladeExplainerPanel {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 6px;
            }}
            QLabel {{ color: {fg}; background: transparent; border: none; }}
            QPushButton {{
                background-color: {btn_bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 0 7px;
                font-size: 10px;
            }}
            """
        )
        if self._last_exp is not None:
            self.body_lbl.setText(self._last_exp.to_panel_html(is_light=self._is_light))


class CladeExplainerController(QObject):
    """Gerencia tooltip HTML rico no hover e atualização do painel ao selecionar itens na árvore."""

    def __init__(self, tree: QTreeView) -> None:
        super().__init__(tree)
        self._tree = tree
        self._panel: CladeExplainerPanel | None = None
        self._attached = True
        self._mounted = False

        vp = tree.viewport()
        if vp is not None:
            vp.setMouseTracking(True)
            vp.installEventFilter(self)

        tree.clicked.connect(self._on_index_selected)
        self._hook_selection_model()
        self._mount_panel()

    @property
    def panel(self) -> CladeExplainerPanel | None:
        return self._panel

    def _hook_selection_model(self) -> None:
        sm = self._tree.selectionModel()
        if sm is not None:
            try:
                sm.currentChanged.connect(self._on_current_changed)
            except Exception:
                pass

    def _mount_panel(self) -> None:
        par = self._tree.parentWidget()
        if par is None:
            return
        lay = par.layout()
        if isinstance(lay, QVBoxLayout):
            self._panel = CladeExplainerPanel(par)
            self._panel.apply_theme(is_light=_detect_light(self._tree))
            idx = lay.indexOf(self._tree)
            if idx >= 0:
                lay.insertWidget(idx + 1, self._panel)
            else:
                lay.addWidget(self._panel)
            self._mounted = True
        elif isinstance(lay, QBoxLayout):
            self._panel = CladeExplainerPanel(par)
            self._panel.apply_theme(is_light=_detect_light(self._tree))
            lay.addWidget(self._panel)
            self._mounted = True

    def _on_current_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        self._on_index_selected(current)

    def _on_index_selected(self, idx: QModelIndex) -> None:
        from PyQt6 import sip
        if not self._attached or self._panel is None or sip.isdeleted(self._tree) or sip.isdeleted(self._panel):
            return
        self._panel.apply_theme(is_light=_detect_light(self._tree))
        self._panel.set_explanation(explanation_for_index(idx))

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        from PyQt6 import sip
        tree = getattr(self, '_tree', None)
        if tree is None or sip.isdeleted(tree):
            self._attached = False
            return False
        if self._attached and obj is tree.viewport() and event.type() == QEvent.Type.ToolTip:
            if isinstance(event, QHelpEvent):
                idx = self._tree.indexAt(event.pos())
                exp = explanation_for_index(idx)
                if exp is not None:
                    tip_html = exp.to_tooltip_html(is_light=_detect_light(self._tree))
                    QToolTip.showText(event.globalPos(), tip_html, self._tree.viewport(), self._tree.visualRect(idx))
                    return True
        return False

    def detach(self) -> None:
        self._attached = False
        from PyQt6 import sip
        if sip.isdeleted(self._tree):
            return
        try:
            self._tree.clicked.disconnect(self._on_index_selected)
            sm = self._tree.selectionModel()
            if sm is not None:
                sm.currentChanged.disconnect(self._on_current_changed)
        except (RuntimeError, TypeError):
            pass
        vp = self._tree.viewport()
        if vp is not None:
            try:
                vp.removeEventFilter(self)
            except RuntimeError:
                pass
        if self._panel is not None and not sip.isdeleted(self._panel):
            par = self._tree.parentWidget()
            if par is not None and par.layout() is not None:
                par.layout().removeWidget(self._panel)
            self._panel.setParent(None)
            self._panel.deleteLater()
            self._panel = None
        if hasattr(self._tree, "_sp_clade_ctrl"):
            try:
                delattr(self._tree, "_sp_clade_ctrl")
            except Exception:
                pass


def attach_clade_explainer_to_tree(tree: QTreeView) -> CladeExplainerController:
    existing = getattr(tree, "_sp_clade_ctrl", None)
    if isinstance(existing, CladeExplainerController):
        return existing
    ctrl = CladeExplainerController(tree)
    setattr(tree, "_sp_clade_ctrl", ctrl)
    return ctrl


class _GlobalTreeWatcher(QObject):
    """Observa QTreeViews mostrados na UI e anexa o explicador apenas à Árvore Filogenética."""

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._pending: set[int] = set()

    def _try_attach(self, tree: QTreeView) -> None:
        self._pending.discard(id(tree))
        try:
            if getattr(tree, "_sp_clade_ctrl", None) is not None:
                return
            if is_phylo_tree(tree):
                attach_clade_explainer_to_tree(tree)
        except RuntimeError:
            pass

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Show and isinstance(obj, QTreeView):
            if getattr(obj, "_sp_clade_ctrl", None) is None and id(obj) not in self._pending:
                if is_phylo_tree(obj):
                    attach_clade_explainer_to_tree(obj)
                else:
                    # Caso o modelo seja populado logo após show()
                    self._pending.add(id(obj))
                    QTimer.singleShot(350, lambda t=obj: self._try_attach(t))
        return False


def install_global_clade_explainer(app: QApplication | None = None) -> _GlobalTreeWatcher | None:
    target = app if app is not None else QApplication.instance()
    if target is None:
        return None
    existing = getattr(target, "_sp_clade_watcher", None)
    if isinstance(existing, _GlobalTreeWatcher):
        return existing
    watcher = _GlobalTreeWatcher(target)
    target.installEventFilter(watcher)
    setattr(target, "_sp_clade_watcher", watcher)

    for w in list(target.allWidgets()):
        if isinstance(w, QTreeView) and is_phylo_tree(w):
            attach_clade_explainer_to_tree(w)
    return watcher
