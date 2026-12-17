"""Árvore Filogenética compacta para TaxonSpec (Reino › Filo › Ordem › Família › Arquétipo › Espécie)."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Callable, Iterable

from PyQt6.QtCore import QModelIndex, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

RANK_PREFIX_RE = re.compile(
    r"^(?:regnum|phylum|classis|ordo|familia|genus|species|reino|filo|classe|ordem|fam[ií]lia|sub-?ramo)\s+",
    re.I,
)
TRAILING_PARENS_RE = re.compile(r"^(.*?)\s*\(([^()]+)\)\s*$")

TAXON_RANK_LEVELS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("REINO", ("kingdom", "reino", "regnum", "domain", "area")),
    ("FILO", ("phylum", "filo", "division", "divisao", "branch")),
    ("ORDEM", ("order", "ordem", "ordo", "group", "grupo")),
    ("FAMÍLIA", ("family_name", "family", "familia", "category", "categoria")),
)


def compact_rank_label(raw: str, *, is_rank: bool = True) -> tuple[str, str]:
    """Encurta rótulos taxonômicos mantendo o subtítulo entre parênteses como hint."""
    txt = str(raw or "").strip()
    if not txt:
        return ("Sem nome", "")
    hint = ""
    m = TRAILING_PARENS_RE.match(txt)
    if m:
        txt, hint = m.group(1).strip(), m.group(2).strip()
    if is_rank:
        short = RANK_PREFIX_RE.sub("", txt).strip()
        return (short or txt, hint)
    return (txt, hint)


def _compact_hint(raw: str, limit: int = 16) -> str:
    base = str(raw or "").split("&", 1)[0].split(",", 1)[0].split("—", 1)[0].strip()
    if len(base) <= limit:
        return base
    return base[: limit - 1].rstrip() + "…"


def _extract_field(obj: Any, candidates: tuple[str, ...]) -> Any:
    if isinstance(obj, dict):
        for key in candidates:
            val = obj.get(key)
            if val not in (None, ""):
                return val
        return None
    for key in candidates:
        val = getattr(obj, key, None)
        if val not in (None, ""):
            return val
    return None


class _CladogramTree(QTreeWidget):
    """QTreeWidget que desenha linhas contínuas de cladograma e nós + / −."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._line_color = QColor("#38BDF8")
        self._line_color.setAlpha(120)
        self._node_fill = QColor("#0E254C")
        self._node_border = QColor("#38BDF8")
        self._leaf_dot = QColor("#10B981")
        self._leaf_off_dot = QColor("#64748B")

        self.setColumnCount(2)
        self.setHeaderHidden(True)
        self.setIndentation(20)
        self.setUniformRowHeights(True)
        self.setAnimated(True)
        self.setRootIsDecorated(True)
        self.setItemsExpandable(True)
        self.setExpandsOnDoubleClick(False)
        self.setWordWrap(False)
        self.setAllColumnsShowFocus(True)

        hdr = self.header()
        hdr.setStretchLastSection(False)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

    def apply_palette_colors(self, accent: str, surface: str, good: str, muted: str) -> None:
        self._line_color = QColor(accent)
        self._line_color.setAlpha(125)
        self._node_fill = QColor(surface)
        self._node_border = QColor(accent)
        self._leaf_dot = QColor(good)
        self._leaf_off_dot = QColor(muted)
        self.viewport().update()

    def _has_visible_sibling_below(self, index: QModelIndex) -> bool:
        mdl = self.model()
        if mdl is None:
            return False
        parent = index.parent()
        rows = mdl.rowCount(parent)
        for r in range(index.row() + 1, rows):
            if not self.isRowHidden(r, parent):
                return True
        return False

    def _has_visible_sibling_above(self, index: QModelIndex) -> bool:
        parent = index.parent()
        for r in range(index.row() - 1, -1, -1):
            if not self.isRowHidden(r, parent):
                return True
        return False

    def _has_visible_children(self, index: QModelIndex) -> bool:
        mdl = self.model()
        if mdl is None:
            return False
        return mdl.hasChildren(index)

    def drawBranches(self, painter: QPainter, rect: QRect, index: QModelIndex) -> None:
        if rect.width() <= 0 or self.model() is None:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        indent = max(14, self.indentation())
        half = indent // 2
        cur_x = rect.right() - half
        mid_y = rect.center().y()

        painter.setPen(QPen(self._line_color, 1))

        # Troncos verticais contínuos dos ancestrais com irmãos visíveis abaixo
        p_idx = index.parent()
        step = 1
        while p_idx.isValid():
            ax = cur_x - step * indent
            if ax >= rect.left() and self._has_visible_sibling_below(p_idx):
                painter.drawLine(ax, rect.top(), ax, rect.bottom())
            p_idx = p_idx.parent()
            step += 1

        # Conector vertical/horizontal do ramo atual (sem haste acima do 1º Reino)
        has_prev = index.parent().isValid() or self._has_visible_sibling_above(index)
        has_next = self._has_visible_sibling_below(index)
        top_y = rect.top() if has_prev else mid_y
        bot_y = rect.bottom() if has_next else mid_y
        if has_prev or has_next:
            painter.drawLine(cur_x, top_y, cur_x, bot_y)
        painter.drawLine(cur_x, mid_y, rect.right() + 1, mid_y)

        # Nó bifurcado (+ / −) para clados ou ponto discreto para folha
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._has_visible_children(index):
            box = QRectF(cur_x - 5.5, mid_y - 5.5, 11.0, 11.0)
            painter.setBrush(self._node_fill)
            painter.setPen(QPen(self._node_border, 1.2))
            painter.drawRoundedRect(box, 2.5, 2.5)
            painter.setPen(QPen(self._node_border, 1.4))
            painter.drawLine(int(cur_x - 3), mid_y, int(cur_x + 3), mid_y)
            if not self.isExpanded(index):
                painter.drawLine(cur_x, int(mid_y - 3), cur_x, int(mid_y + 3))
        else:
            is_loaded = bool(index.data(PhylogeneticTreeWidget.ROLE_LOADED))
            dot = QRectF(cur_x - 2.6, mid_y - 2.6, 5.2, 5.2)
            painter.setBrush(self._leaf_dot if is_loaded else self._leaf_off_dot)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(dot)

        painter.restore()


class PhylogeneticTreeWidget(QFrame):
    """Widget filogenético completo: ramos cladísticos, modo Curto/Full, filtro vivo e breadcrumb."""

    taxonSelected = pyqtSignal(object)
    taxonActivated = pyqtSignal(object)
    familySelected = pyqtSignal(str)
    branchSelected = pyqtSignal(dict)
    lineageChanged = pyqtSignal(str)

    ROLE_PAYLOAD = Qt.ItemDataRole.UserRole
    ROLE_IS_LEAF = Qt.ItemDataRole.UserRole + 1
    ROLE_FULL_NAME = Qt.ItemDataRole.UserRole + 2
    ROLE_SHORT_NAME = Qt.ItemDataRole.UserRole + 3
    ROLE_HINT = Qt.ItemDataRole.UserRole + 4
    ROLE_SEARCH = Qt.ItemDataRole.UserRole + 5
    ROLE_RANK = Qt.ItemDataRole.UserRole + 6
    ROLE_FAMILY_ID = Qt.ItemDataRole.UserRole + 7
    ROLE_IS_EXT_ZIP = Qt.ItemDataRole.UserRole + 8
    ROLE_LOADED = Qt.ItemDataRole.UserRole + 9
    ROLE_NODE_KEY = Qt.ItemDataRole.UserRole + 10
    ROLE_SRC_ZIP = Qt.ItemDataRole.UserRole + 11

    def __init__(self, parent: QWidget | None = None, *, show_search: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("blueGlassCard")
        self._compact_mode = True
        self._tokens: dict[str, Any] = {}
        self._leaf_by_id: dict[str, QTreeWidgetItem] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(5)

        self.hdr_lbl = QLabel("🌳 ÁRVORE FILOGENÉTICA")
        self.hdr_lbl.setObjectName("launcherAccent")
        top.addWidget(self.hdr_lbl)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filtrar reino, filo, família ou táxon…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(lambda q: self.set_filter(q, auto_select_first=False))
        self.search_edit.setVisible(show_search)
        top.addWidget(self.search_edit, 1)

        if not show_search:
            top.addStretch(1)

        self.btn_mode = QPushButton("Curto")
        self.btn_mode.setCheckable(True)
        self.btn_mode.setChecked(True)
        self.btn_mode.setToolTip("Alternar nomes encurtados (economiza espaço) e nomes completos")
        self.btn_mode.clicked.connect(self.set_compact_mode)
        top.addWidget(self.btn_mode)

        btn_exp = QPushButton("⊞")
        btn_exp.setFixedWidth(30)
        btn_exp.setToolTip("Expandir todos os ramos")
        top.addWidget(btn_exp)

        btn_col = QPushButton("⊟")
        btn_col.setFixedWidth(30)
        btn_col.setToolTip("Recolher tudo (mostrar apenas os Reinos)")
        top.addWidget(btn_col)
        root.addLayout(top)

        self.tree = _CladogramTree(self)
        btn_exp.clicked.connect(self.tree.expandAll)
        btn_col.clicked.connect(self.tree.collapseAll)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.currentItemChanged.connect(lambda cur, _prev: self._emit_selection(cur))
        root.addWidget(self.tree, 1)

        self.breadcrumb = QLabel("Clique em um Reino para abrir os ramos")
        self.breadcrumb.setObjectName("launcherMuted")
        self.breadcrumb.setWordWrap(True)
        root.addWidget(self.breadcrumb)

        self._apply_stylesheet()

    def set_search_visible(self, visible: bool) -> None:
        self.search_edit.setVisible(visible)

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.btn_mode.blockSignals(True)
        self.btn_mode.setChecked(self._compact_mode)
        self.btn_mode.blockSignals(False)
        self.btn_mode.setText("Curto" if self._compact_mode else "Full")
        self._relabel_items(self.tree.invisibleRootItem())

    def _apply_stylesheet(self) -> None:
        accent = str(self._tokens.get("accent", "#38BDF8"))
        surface = str(self._tokens.get("surface", "#0E254C"))
        bg_deep = str(self._tokens.get("bg_deep", "#040B1A"))
        text = str(self._tokens.get("text", "#E2E8F0"))
        good = str(self._tokens.get("good", "#10B981"))
        muted = str(self._tokens.get("muted", "#94A3B8"))

        self.tree.setStyleSheet(
            f"QTreeWidget {{ background: {bg_deep}; color: {text}; border: 1px solid {surface}; "
            f"border-radius: 6px; padding: 3px; }}"
            f"QTreeWidget::item {{ padding: 4px 6px; border-radius: 4px; }}"
            f"QTreeWidget::item:selected {{ background: {accent}; color: {bg_deep}; font-weight: 700; }}"
            f"QTreeWidget::item:hover:!selected {{ background: {surface}; }}"
        )
        self.tree.apply_palette_colors(accent, surface, good, muted)

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens)
        self._apply_stylesheet()
        self._relabel_items(self.tree.invisibleRootItem())

    def _snapshot_expanded(self) -> set[tuple[str, ...]]:
        expanded: set[tuple[str, ...]] = set()

        def _walk(parent: QTreeWidgetItem) -> None:
            for i in range(parent.childCount()):
                it = parent.child(i)
                if it.isExpanded():
                    key = it.data(0, self.ROLE_NODE_KEY)
                    if isinstance(key, tuple):
                        expanded.add(key)
                _walk(it)

        _walk(self.tree.invisibleRootItem())
        return expanded

    def _restore_expanded(self, expanded: set[tuple[str, ...]]) -> None:
        def _walk(parent: QTreeWidgetItem) -> None:
            for i in range(parent.childCount()):
                it = parent.child(i)
                key = it.data(0, self.ROLE_NODE_KEY)
                if isinstance(key, tuple) and key in expanded:
                    it.setExpanded(True)
                _walk(it)

        _walk(self.tree.invisibleRootItem())

    def _count_leaves(self, item: QTreeWidgetItem) -> int:
        if bool(item.data(0, self.ROLE_IS_LEAF)):
            return 1
        return sum(self._count_leaves(item.child(i)) for i in range(item.childCount()))

    def _relabel_items(self, parent: QTreeWidgetItem) -> None:
        muted_col = QColor(str(self._tokens.get("muted", "#94A3B8")))
        text_col = QColor(str(self._tokens.get("text", "#E2E8F0")))
        off_col = QColor(str(self._tokens.get("muted", "#64748B")))

        for i in range(parent.childCount()):
            it = parent.child(i)
            full_name = str(it.data(0, self.ROLE_FULL_NAME) or "")
            short_name = str(it.data(0, self.ROLE_SHORT_NAME) or full_name)
            hint = str(it.data(0, self.ROLE_HINT) or "")
            rank = str(it.data(0, self.ROLE_RANK) or "")
            is_leaf = bool(it.data(0, self.ROLE_IS_LEAF))
            is_ext = bool(it.data(0, self.ROLE_IS_EXT_ZIP))
            loaded = bool(it.data(0, self.ROLE_LOADED))

            it.setText(0, short_name if self._compact_mode else full_name)
            it.setForeground(0, text_col if loaded else off_col)
            it.setForeground(1, muted_col)

            if is_leaf:
                parts: list[str] = []
                if not loaded:
                    parts.append("OFF")
                if is_ext:
                    parts.append("📦")
                if self._compact_mode and hint:
                    parts.append(_compact_hint(hint, 18))
                it.setText(1, " · ".join(parts))
            else:
                cnt = self._count_leaves(it)
                tags: list[str] = []
                if rank == "FAMÍLIA":
                    tags.append("●" if loaded else "○ OFF")
                    if is_ext:
                        tags.append("📦")
                if self._compact_mode and hint:
                    tags.append(_compact_hint(hint, 14))
                tags.append(str(cnt))
                it.setText(1, " · ".join(tags))
            self._relabel_items(it)

    def _make_branch_node(
        self,
        parent_item: QTreeWidgetItem,
        *,
        rank: str,
        full_name: str,
        short_name: str,
        hint: str,
        node_key: tuple[str, ...],
        family_id: str,
        is_ext_zip: bool,
        src_zip: str,
        loaded: bool,
        is_root: bool,
    ) -> QTreeWidgetItem:
        node = QTreeWidgetItem(parent_item)
        node.setData(0, self.ROLE_IS_LEAF, False)
        node.setData(0, self.ROLE_RANK, rank)
        node.setData(0, self.ROLE_FULL_NAME, full_name)
        node.setData(0, self.ROLE_SHORT_NAME, short_name)
        node.setData(0, self.ROLE_HINT, hint)
        node.setData(0, self.ROLE_FAMILY_ID, family_id)
        node.setData(0, self.ROLE_IS_EXT_ZIP, is_ext_zip)
        node.setData(0, self.ROLE_SRC_ZIP, src_zip)
        node.setData(0, self.ROLE_LOADED, loaded)
        node.setData(0, self.ROLE_NODE_KEY, node_key)
        node.setData(0, self.ROLE_SEARCH, f"{rank} {full_name} {short_name} {hint} {family_id}".lower())
        tip_extra = f"\nMódulo: {src_zip}" if (rank == "FAMÍLIA" and src_zip) else ""
        node.setToolTip(0, f"[{rank}] {full_name}{tip_extra}")
        node.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if is_root:
            bold = QFont()
            bold.setBold(True)
            node.setFont(0, bold)
        return node

    def populate_records(
        self,
        records: Iterable[Any],
        *,
        is_family_loaded: Callable[[str], bool] | None = None,
        expand_depth: int = -1,
        preserve_expanded: bool = False,
    ) -> None:
        """Constrói o cladograma a partir de TaxonSpec (colapsa arquétipos com 1 única espécie)."""
        prev_expanded = self._snapshot_expanded() if preserve_expanded else set()
        items = list(records)

        # Conta espécies por (reino, filo, ordem, família, arquétipo) para eliminar aninhamento redundante
        arch_counts: Counter[tuple[str, ...]] = Counter()
        for rec in items:
            arch = str(_extract_field(rec, ("archetype", "arquetipo")) or "").strip()
            k_tuple = tuple(str(_extract_field(rec, keys) or "").strip() for _r, keys in TAXON_RANK_LEVELS) + (arch,)
            arch_counts[k_tuple] += 1

        self.tree.blockSignals(True)
        self.tree.clear()
        self._leaf_by_id.clear()
        branch_cache: dict[tuple[str, ...], QTreeWidgetItem] = {}

        for rec in items:
            fam_id = str(_extract_field(rec, ("family_id",)) or "").strip()
            src_zip = str(_extract_field(rec, ("source_zip",)) or "builtin").strip()
            is_ext_zip = bool(src_zip and src_zip != "builtin")
            loaded = bool(is_family_loaded(fam_id)) if (is_family_loaded and fam_id) else True

            parent_item = self.tree.invisibleRootItem()
            acc_key: list[str] = []
            raw_levels: list[str] = []
            for rank_name, keys in TAXON_RANK_LEVELS:
                val = str(_extract_field(rec, keys) or "").strip()
                raw_levels.append(val)
                if not val:
                    continue
                acc_key.append(f"{rank_name}:{val}")
                tkey = tuple(acc_key)
                node = branch_cache.get(tkey)
                if node is None:
                    short, hint = compact_rank_label(val, is_rank=True)
                    node = self._make_branch_node(
                        parent_item,
                        rank=rank_name,
                        full_name=val,
                        short_name=short,
                        hint=hint,
                        node_key=tkey,
                        family_id=fam_id if rank_name == "FAMÍLIA" else "",
                        is_ext_zip=is_ext_zip if rank_name == "FAMÍLIA" else False,
                        src_zip=src_zip if rank_name == "FAMÍLIA" else "",
                        loaded=loaded if rank_name == "FAMÍLIA" else True,
                        is_root=(len(acc_key) == 1),
                    )
                    branch_cache[tkey] = node
                elif loaded and not bool(node.data(0, self.ROLE_LOADED)):
                    node.setData(0, self.ROLE_LOADED, True)
                parent_item = node

            icon = str(_extract_field(rec, ("icon", "emoji")) or "").strip()
            arch = str(_extract_field(rec, ("archetype", "arquetipo")) or "").strip()
            species = str(_extract_field(rec, ("species_name", "name", "title", "label", "id")) or "Táxon").strip()
            binomial = str(_extract_field(rec, ("binomial",)) or "").strip()
            tagline = str(_extract_field(rec, ("tagline", "description", "summary")) or "").strip()
            rec_id = str(_extract_field(rec, ("id",)) or "").strip()

            arch_key = tuple(raw_levels) + (arch,)
            if arch and arch_counts[arch_key] >= 2 and arch.lower() != species.lower():
                acc_key.append(f"ARQUÉTIPO:{arch}")
                tkey = tuple(acc_key)
                a_node = branch_cache.get(tkey)
                if a_node is None:
                    a_label = f"{icon} {arch}".strip() if icon else arch
                    a_node = self._make_branch_node(
                        parent_item,
                        rank="ARQUÉTIPO",
                        full_name=a_label,
                        short_name=a_label,
                        hint="",
                        node_key=tkey,
                        family_id=fam_id,
                        is_ext_zip=False,
                        src_zip=src_zip,
                        loaded=loaded,
                        is_root=False,
                    )
                    branch_cache[tkey] = a_node
                parent_item = a_node
                short_leaf = species
                full_leaf = species
                leaf_hint = binomial
            else:
                base_short = f"{icon} {arch}".strip() if (icon and arch) else (arch or f"{icon} {species}".strip())
                short_leaf = base_short
                if arch and species.lower() != arch.lower():
                    full_leaf = f"{base_short} — {species}"
                    leaf_hint = species
                else:
                    full_leaf = base_short
                    leaf_hint = binomial

            leaf = QTreeWidgetItem(parent_item)
            leaf.setData(0, self.ROLE_PAYLOAD, rec)
            leaf.setData(0, self.ROLE_IS_LEAF, True)
            leaf.setData(0, self.ROLE_RANK, "ESPÉCIE")
            leaf.setData(0, self.ROLE_FULL_NAME, full_leaf)
            leaf.setData(0, self.ROLE_SHORT_NAME, short_leaf)
            leaf.setData(0, self.ROLE_HINT, leaf_hint)
            leaf.setData(0, self.ROLE_FAMILY_ID, fam_id)
            leaf.setData(0, self.ROLE_IS_EXT_ZIP, is_ext_zip)
            leaf.setData(0, self.ROLE_SRC_ZIP, src_zip)
            leaf.setData(0, self.ROLE_LOADED, loaded)
            leaf.setData(0, self.ROLE_SEARCH, f"{full_leaf} {arch} {species} {binomial} {tagline} {rec_id}".lower())
            leaf.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            tip_lines = [full_leaf]
            if binomial:
                tip_lines.append(binomial)
            if tagline:
                tip_lines.append(tagline)
            leaf.setToolTip(0, "\n".join(tip_lines))
            if rec_id:
                self._leaf_by_id[rec_id] = leaf

        self._relabel_items(self.tree.invisibleRootItem())
        if preserve_expanded and prev_expanded:
            self._restore_expanded(prev_expanded)
        elif expand_depth < 0:
            self.tree.collapseAll()
        else:
            self.tree.expandToDepth(expand_depth)
        self.tree.blockSignals(False)

    def current_taxon(self) -> Any:
        item = self.tree.currentItem()
        if item is not None and bool(item.data(0, self.ROLE_IS_LEAF)):
            return item.data(0, self.ROLE_PAYLOAD)
        return self._first_leaf_under(item) if item is not None else None

    def _first_leaf_under(self, item: QTreeWidgetItem | None) -> Any:
        if item is None:
            return None
        if bool(item.data(0, self.ROLE_IS_LEAF)):
            return item.data(0, self.ROLE_PAYLOAD)
        for i in range(item.childCount()):
            child = item.child(i)
            if not child.isHidden():
                found = self._first_leaf_under(child)
                if found is not None:
                    return found
        return None

    def select_taxon_by_id(self, taxon_id: str, *, expand_ancestors: bool = True) -> bool:
        leaf = self._leaf_by_id.get(str(taxon_id))
        if leaf is None:
            return False
        if expand_ancestors:
            cur = leaf.parent()
            while cur is not None:
                cur.setExpanded(True)
                cur = cur.parent()
        self.tree.setCurrentItem(leaf)
        self.tree.scrollToItem(leaf)
        self._emit_selection(leaf)
        return True

    def _lineage_text(self, item: QTreeWidgetItem) -> str:
        chain: list[str] = []
        cur: QTreeWidgetItem | None = item
        while cur is not None:
            chain.append(str(cur.data(0, self.ROLE_SHORT_NAME) or cur.text(0)))
            cur = cur.parent()
        return " › ".join(reversed(chain))

    def _on_item_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        if not bool(item.data(0, self.ROLE_IS_LEAF)):
            item.setExpanded(not item.isExpanded())
        self._emit_selection(item)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        if bool(item.data(0, self.ROLE_IS_LEAF)):
            self.taxonActivated.emit(item.data(0, self.ROLE_PAYLOAD))

    def _emit_selection(self, item: QTreeWidgetItem | None) -> None:
        if item is None:
            return
        lineage = self._lineage_text(item)
        hint = str(item.data(0, self.ROLE_HINT) or "")
        self.breadcrumb.setText(f"{lineage}  —  {hint}" if hint else lineage)
        self.lineageChanged.emit(lineage)

        fam_id = str(item.data(0, self.ROLE_FAMILY_ID) or "")
        if not fam_id:
            rep = self._first_leaf_under(item)
            if rep is not None:
                fam_id = str(_extract_field(rep, ("family_id",)) or "")
        if fam_id:
            self.familySelected.emit(fam_id)

        if bool(item.data(0, self.ROLE_IS_LEAF)):
            self.taxonSelected.emit(item.data(0, self.ROLE_PAYLOAD))
        else:
            self.branchSelected.emit({
                "rank": str(item.data(0, self.ROLE_RANK) or ""),
                "full_name": str(item.data(0, self.ROLE_FULL_NAME) or ""),
                "short_name": str(item.data(0, self.ROLE_SHORT_NAME) or ""),
                "hint": hint,
                "lineage": lineage,
                "family_id": fam_id,
                "src_zip": str(item.data(0, self.ROLE_SRC_ZIP) or ""),
                "loaded": bool(item.data(0, self.ROLE_LOADED)),
                "leaf_count": self._count_leaves(item),
                "first_taxon": self._first_leaf_under(item),
            })

    def set_filter(self, query: str, *, auto_select_first: bool = False) -> None:
        q = query.strip().lower()
        first_leaf: list[QTreeWidgetItem] = []

        def _visit(node: QTreeWidgetItem) -> bool:
            hay = str(node.data(0, self.ROLE_SEARCH) or "")
            self_match = bool(not q or q in hay)
            child_match = False
            for i in range(node.childCount()):
                if _visit(node.child(i)):
                    child_match = True
            visible = self_match or child_match
            node.setHidden(not visible)
            if q and child_match:
                node.setExpanded(True)
            if q and visible and not first_leaf and bool(node.data(0, self.ROLE_IS_LEAF)):
                first_leaf.append(node)
            return visible

        root = self.tree.invisibleRootItem()
        for idx in range(root.childCount()):
            _visit(root.child(idx))
        self.tree.viewport().update()

        if auto_select_first and first_leaf:
            self.tree.setCurrentItem(first_leaf[0])
            self.tree.scrollToItem(first_leaf[0])
            self._emit_selection(first_leaf[0])


if __name__ == "__main__":
    import sys

    app = QApplication(sys.argv)
    demo = PhylogeneticTreeWidget()
    demo.resize(520, 560)
    demo.setWindowTitle("Preview — Árvore Filogenética (TaxonSpec)")
    from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA
    demo.populate_records(BUILTIN_TAXA)
    demo.show()
    raise SystemExit(app.exec())
