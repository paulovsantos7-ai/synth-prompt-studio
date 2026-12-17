"""Seletor pesquisável de diretrizes de design para a microseed 'Siga as diretrizes de design >lista<'."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from synth_prompt.core.microseeds_catalog import DESIGN_GUIDELINES


class DesignGuidelinesDialog(QDialog):
    def __init__(self, selected_ids: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Diretrizes de Design — Selecione >lista<")
        self.resize(680, 520)
        self._selected: set[str] = set(selected_ids or [])

        layout = QVBoxLayout(self)

        title = QLabel("Selecione uma ou mais diretrizes para compor a >lista< injetada no prompt:")
        title.setStyleSheet("font-weight: 700;")
        layout.addWidget(title)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Filtrar (ex.: WCAG, Material, HIG, Nielsen, Brutalismo, Carbon, Bento, Refactoring)..."
        )
        self.search_input.textChanged.connect(self._filter_items)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.itemChanged.connect(self._on_item_changed)
        self.list_widget.currentItemChanged.connect(self._update_preview)
        layout.addWidget(self.list_widget, 1)

        self.preview_label = QLabel("Clique em uma diretriz para inspecionar as regras aplicadas.")
        self.preview_label.setWordWrap(True)
        self.preview_label.setStyleSheet("padding: 6px; border: 1px solid #475569; border-radius: 4px;")
        layout.addWidget(self.preview_label)

        row = QHBoxLayout()
        self.count_label = QLabel("")
        btn_preset_saas = QPushButton("Preset SaaS Moderno")
        btn_preset_saas.clicked.connect(
            lambda: self._apply_preset(["linear_craft", "refactoring_ui", "wcag_22_aa", "nielsen_10"])
        )
        btn_clear = QPushButton("Limpar")
        btn_clear.clicked.connect(self._clear_all)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        row.addWidget(self.count_label)
        row.addStretch()
        row.addWidget(btn_preset_saas)
        row.addWidget(btn_clear)
        row.addWidget(buttons)
        layout.addLayout(row)

        self._populate()
        self._update_count()

    def _populate(self) -> None:
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for g in DESIGN_GUIDELINES:
            item = QListWidgetItem(f"[{g.group}] {g.name}")
            item.setData(Qt.ItemDataRole.UserRole, g.id)
            item.setData(Qt.ItemDataRole.ToolTipRole, g.rules)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if g.id in self._selected else Qt.CheckState.Unchecked
            )
            self.list_widget.addItem(item)
        self.list_widget.blockSignals(False)

    def _filter_items(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            haystack = f"{item.text()} {item.data(Qt.ItemDataRole.ToolTipRole)}".lower()
            item.setHidden(bool(needle) and needle not in haystack)

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        gid = item.data(Qt.ItemDataRole.UserRole)
        if item.checkState() == Qt.CheckState.Checked:
            self._selected.add(gid)
        else:
            self._selected.discard(gid)
        self._update_count()

    def _update_preview(self, current: QListWidgetItem | None, _prev) -> None:
        if current is not None:
            self.preview_label.setText(str(current.data(Qt.ItemDataRole.ToolTipRole)))

    def _update_count(self) -> None:
        self.count_label.setText(f"Selecionadas: {len(self._selected)}")

    def _apply_preset(self, ids: list[str]) -> None:
        self._selected = set(ids)
        self._populate()
        self._update_count()

    def _clear_all(self) -> None:
        self._selected.clear()
        self._populate()
        self._update_count()

    def selected_ids(self) -> list[str]:
        return [g.id for g in DESIGN_GUIDELINES if g.id in self._selected]
