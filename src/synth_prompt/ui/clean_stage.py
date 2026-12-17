"""Palco Visual Generativo Gamificado, Cartão HTML, aba Microseeds/Design e aba de Imagem (v0.8.0)."""
from __future__ import annotations

import html
from typing import Callable

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.microseeds_catalog import (
    DESIGN_GUIDELINES,
    MICROSEEDS,
    MICROSEEDS_BY_ID,
    get_microseeds_by_category,
    render_microseed,
)
from synth_prompt.ui.synth_deck import SeedSelectorBar
from synth_prompt.ui.visual_genome import ENGINE_CATALOG, GamifiedVisualCanvas

QUICK_MICROSEED_BUTTONS: tuple[tuple[str, str], ...] = (
    ("🔬 Estado da Arte (Lista)", "estado_da_arte_lacunas"),
    ("🎨 Design >lista<", "siga_diretrizes_design_lista"),
    ("💀 Premortem", "premortem_12m"),
    ("⚔️ Steelman", "steelman_oposicao"),
    ("🔧 Diff Mínimo", "diff_minimo_cirurgico"),
    ("🛡️ STRIDE", "stride_seguranca"),
    ("⚡ Pareto 80/20", "pareto_brutal"),
    ("🎯 BLUF", "bluf_telegrafico"),
)


def render_clean_html_card(prompt_text: str, mode: str, cleared: bool) -> str:
    """Converte o prompt compilado em uma página HTML limpa de alto contraste."""
    if cleared or not prompt_text.strip():
        return (
            "<html><body style='background:#0b1120;color:#cbd5e1;font-family:DejaVu Sans,sans-serif;"
            "padding:42px;text-align:center;'>"
            "<h2 style='color:#f8fafc;margin-bottom:8px;'>✨ Palco Limpo</h2>"
            "<p style='font-size:14px;'>Nenhum prompt ativo no momento. Escolha um eixo acima ou ajuste os Knobs & Listas.</p>"
            "</body></html>"
        )

    accent = "#f43f5e" if mode == "ultra_paranoid" else "#10b981"
    mode_lbl = "ULTRA_PARANOID" if mode == "ultra_paranoid" else "LAZY_BOY"
    words = len(prompt_text.split())
    tokens = int(words * 1.32)

    lines_html: list[str] = []
    for raw_line in prompt_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        safe = html.escape(line)
        if line.startswith("#") or (line.startswith("[") and line.endswith("]")):
            clean_h = html.escape(line.lstrip("# ").strip())
            lines_html.append(
                f"<div style='margin-top:14px;margin-bottom:6px;padding:7px 12px;"
                f"border-left:4px solid {accent};background:#111827;color:#ffffff;"
                f"font-weight:800;font-size:15px;border-radius:5px;'>{clean_h}</div>"
            )
        elif line.startswith(("-", "*", "•")):
            clean_b = html.escape(line.lstrip("-*• ").strip())
            lines_html.append(
                f"<div style='margin:6px 0 6px 14px;color:#f1f5f9;font-size:14.5px;line-height:1.6;'>"
                f"<span style='color:{accent};font-weight:800;'>▸</span> {clean_b}</div>"
            )
        else:
            lines_html.append(
                f"<p style='margin:8px 0;color:#f8fafc;font-size:14.5px;line-height:1.65;'>{safe}</p>"
            )

    body = "".join(lines_html)
    return (
        f"<html><body style='background:#0b1120;color:#f8fafc;font-family:DejaVu Sans,sans-serif;"
        f"padding:20px 24px;'>"
        f"<div style='display:flex;justify-content:space-between;border-bottom:1px solid #334155;"
        f"padding-bottom:10px;margin-bottom:14px;'>"
        f"<span style='color:{accent};font-weight:800;font-size:14px;'>◈ CARTÃO LIMPO · {mode_lbl}</span>"
        f"<span style='color:#cbd5e1;font-size:13px;'>{words} palavras · ~{tokens} tokens</span>"
        f"</div>"
        f"{body}"
        f"</body></html>"
    )


class CleanPromptStageTab(QWidget):
    """Aba 1: Palco Generativo Gamificado (6 motores + Flow Fields) + Cartão HTML + Copiar & Limpar."""

    def __init__(
        self,
        on_open_knobs: Callable[[], None],
        on_pull_clipboard: Callable[[], None],
        on_copy_prompt: Callable[[], None],
        on_clear_prompt: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_copy_prompt = on_copy_prompt
        self._on_clear_prompt = on_clear_prompt
        self._last_state_kwargs: dict = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(8)

        # --- Linha 1: Seletor rápido sem digitação ---
        self.selector_bar = SeedSelectorBar(
            on_open_knobs=on_open_knobs,
            on_pull_clipboard=on_pull_clipboard,
            parent=self,
        )
        root.addWidget(self.selector_bar)

        # --- Linha 2: Modo de visualização + Motor Generativo + Controle de FPS ---
        view_row = QHBoxLayout()
        view_row.setSpacing(6)

        self._view_group = QButtonGroup(self)
        self._view_group.setExclusive(True)
        for idx, txt in (
            (0, "✨ Palco Generativo"),
            (1, "📄 Cartão Limpo"),
            (2, "📝 Texto Bruto"),
        ):
            btn = QPushButton(txt)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.clicked.connect(lambda _=False, i=idx: self.view_stack.setCurrentIndex(i))
            self._view_group.addButton(btn)
            view_row.addWidget(btn)

        view_row.addSpacing(8)
        lbl_eng = QLabel("Motor:")
        lbl_eng.setObjectName("launcherMuted")
        view_row.addWidget(lbl_eng)

        self.engine_combo = QComboBox()
        for eid, elbl in ENGINE_CATALOG:
            self.engine_combo.addItem(elbl, eid)
        self.engine_combo.currentIndexChanged.connect(self._on_engine_changed)
        view_row.addWidget(self.engine_combo)

        self.fps_combo = QComboBox()
        for ms, flbl in ((33, "⚡ 30 FPS"), (16, "🚀 60 FPS"), (0, "⏸ Eco 0Hz")):
            self.fps_combo.addItem(flbl, ms)
        self.fps_combo.currentIndexChanged.connect(self._on_fps_changed)
        view_row.addWidget(self.fps_combo)

        view_row.addStretch()
        self.stage_status_lbl = QLabel("Pronto para copiar.")
        self.stage_status_lbl.setObjectName("launcherMuted")
        view_row.addWidget(self.stage_status_lbl)
        root.addLayout(view_row)

        # --- Centro: Palco Generativo Gamificado ---
        self.view_stack = QStackedWidget()
        self.canvas = GamifiedVisualCanvas()
        self.html_card = QTextBrowser()
        self.html_card.setOpenExternalLinks(False)
        self.raw_view = QPlainTextEdit()
        self.raw_view.setReadOnly(True)
        self.raw_view.setPlaceholderText("Palco limpo.")

        self.view_stack.addWidget(self.canvas)
        self.view_stack.addWidget(self.html_card)
        self.view_stack.addWidget(self.raw_view)
        root.addWidget(self.view_stack, 1)

        # --- Rodapé do Palco: Botões grandes de Limpar e Copiar ---
        cta_row = QHBoxLayout()
        cta_row.setSpacing(10)

        self.btn_clear_stage = QPushButton("🧹 LIMPAR PROMPT")
        self.btn_clear_stage.setMinimumHeight(46)
        self.btn_clear_stage.setMinimumWidth(185)
        self.btn_clear_stage.clicked.connect(self._on_clear_prompt)

        self.btn_copy_stage = QPushButton("⚡ COPIAR PROMPT PARA COLAR  (Ctrl+Enter)")
        self.btn_copy_stage.setMinimumHeight(46)
        self.btn_copy_stage.setStyleSheet(
            "QPushButton { font-size: 15px; font-weight: 800; padding: 8px 20px; "
            "background: #059669; color: #FFFFFF; border: 2px solid #34D399; border-radius: 8px; }"
            "QPushButton:hover { background: #10B981; }"
        )
        self.btn_copy_stage.clicked.connect(self._on_copy_prompt)

        cta_row.addWidget(self.btn_clear_stage)
        cta_row.addWidget(self.btn_copy_stage, 1)
        root.addLayout(cta_row)

    def _on_engine_changed(self) -> None:
        eid = str(self.engine_combo.currentData() or "auto")
        self.canvas.set_engine_override(eid)
        if self._last_state_kwargs:
            self.canvas.update_state(**self._last_state_kwargs)

    def _on_fps_changed(self) -> None:
        ms = int(self.fps_combo.currentData() or 0)
        self.canvas.set_animation_ms(ms)

    def sync_fps_preset(self, ms: int) -> None:
        idx = self.fps_combo.findData(ms)
        if idx >= 0:
            self.fps_combo.blockSignals(True)
            self.fps_combo.setCurrentIndex(idx)
            self.fps_combo.blockSignals(False)
        self.canvas.set_animation_ms(ms)

    def flash_copied(self, msg: str) -> None:
        self.canvas.trigger_copy_flash()
        self.stage_status_lbl.setText(msg)
        orig = "⚡ COPIAR PROMPT PARA COLAR  (Ctrl+Enter)"
        self.btn_copy_stage.setText("✓ COPIADO! PODE COLAR COM CTRL+V")
        QTimer.singleShot(1200, lambda: self.btn_copy_stage.setText(orig))

    def set_prompt_state(
        self,
        *,
        prompt_text: str,
        mode: str,
        cleared: bool,
        headline: str,
        pills: list[str],
        knobs: dict[str, int] | None = None,
        category: str = "",
        list_mode: str = "",
        stack_badge: str = "",
        has_image: bool = False,
        list_counts: tuple[int, int, int] = (0, 0, 0),
    ) -> None:
        self._last_state_kwargs = dict(
            prompt_text=prompt_text,
            mode=mode,
            cleared=cleared,
            headline=headline,
            pills=pills,
            knobs=knobs,
            category=category,
            list_mode=list_mode,
            stack_badge=stack_badge,
            has_image=has_image,
            list_counts=list_counts,
        )
        genome = self.canvas.update_state(**self._last_state_kwargs)
        self.html_card.setHtml(render_clean_html_card(prompt_text, mode, cleared))
        self.raw_view.setPlainText("" if cleared else prompt_text)
        self.btn_copy_stage.setEnabled(not cleared and bool(prompt_text.strip()))
        if not cleared:
            self.stage_status_lbl.setText(
                f"◈ {genome.rarity} · {genome.power_score} PWR · {len(genome.combos)} combo(s)"
            )


class MicroseedsDesignTab(QWidget):
    """Aba 3: Catálogo espaçoso das 32 Microseeds (esquerda) + Diretrizes de Design >lista< (direita)."""

    def __init__(
        self,
        on_apply_text: Callable[[str, bool], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_apply_text = on_apply_text
        self._selected_design_ids: set[str] = {"refactoring_ui", "wcag_22_aa", "nielsen_10"}

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        fast_bar = QFrame()
        fast_bar.setObjectName("skinBar")
        fh = QHBoxLayout(fast_bar)
        fh.setContentsMargins(10, 6, 10, 6)
        fh.setSpacing(6)
        lbl_f = QLabel("⚡ 1-Clique:")
        lbl_f.setStyleSheet("font-weight: 800;")
        fh.addWidget(lbl_f)
        for label, sid in QUICK_MICROSEED_BUTTONS:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, s=sid: self._trigger_seed_id(s))
            fh.addWidget(b)
        fh.addStretch()
        root.addWidget(fast_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 4, 0)
        lv.setSpacing(6)

        lh = QHBoxLayout()
        lbl_m = QLabel(f"🌱 Catálogo de Microseeds ({len(MICROSEEDS)} lentes):")
        lbl_m.setStyleSheet("font-weight: 800;")
        lh.addWidget(lbl_m)
        self.cat_combo = QComboBox()
        self.cat_combo.addItem("Todas Categorias", "__ALL__")
        for cname, items in get_microseeds_by_category().items():
            self.cat_combo.addItem(f"{cname} ({len(items)})", cname)
        self.cat_combo.currentIndexChanged.connect(self._refresh_seeds)
        lh.addWidget(self.cat_combo)
        lv.addLayout(lh)

        self.seed_search = QLineEdit()
        self.seed_search.setPlaceholderText("Filtrar microseeds (ex.: lista, estado da arte, design, premortem, stride)...")
        self.seed_search.textChanged.connect(self._refresh_seeds)
        lv.addWidget(self.seed_search)

        self.seed_list = QListWidget()
        self.seed_list.setAlternatingRowColors(True)
        self.seed_list.currentItemChanged.connect(self._update_seed_preview)
        self.seed_list.itemDoubleClicked.connect(lambda _it: self._apply_current_seed())
        lv.addWidget(self.seed_list, 1)

        self.seed_preview = QLabel("Clique em uma microseed para inspecionar.")
        self.seed_preview.setWordWrap(True)
        self.seed_preview.setStyleSheet("padding: 8px; border: 1px solid #475569; border-radius: 6px;")
        lv.addWidget(self.seed_preview)

        la = QHBoxLayout()
        self.chk_append = QCheckBox("➕ Anexar ao eixo atual")
        self.chk_append.setChecked(True)
        btn_apply_m = QPushButton("⚡ Aplicar Microseed Selecionada")
        btn_apply_m.setMinimumHeight(36)
        btn_apply_m.clicked.connect(self._apply_current_seed)
        la.addWidget(self.chk_append)
        la.addStretch()
        la.addWidget(btn_apply_m)
        lv.addLayout(la)
        splitter.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(4, 0, 0, 0)
        rv.setSpacing(6)

        rh = QHBoxLayout()
        self.design_title = QLabel("🎨 Diretrizes de Design >lista<:")
        self.design_title.setStyleSheet("font-weight: 800;")
        rh.addWidget(self.design_title)
        rh.addStretch()
        btn_saas = QPushButton("Preset SaaS")
        btn_saas.clicked.connect(
            lambda: self._set_design_selection(["linear_craft", "refactoring_ui", "wcag_22_aa", "nielsen_10"])
        )
        btn_clear_d = QPushButton("Limpar")
        btn_clear_d.clicked.connect(lambda: self._set_design_selection([]))
        rh.addWidget(btn_saas)
        rh.addWidget(btn_clear_d)
        rv.addLayout(rh)

        self.design_search = QLineEdit()
        self.design_search.setPlaceholderText("Filtrar diretrizes (WCAG, HIG, Material, Carbon, Nielsen, Bento)...")
        self.design_search.textChanged.connect(self._filter_design)
        rv.addWidget(self.design_search)

        self.design_list = QListWidget()
        self.design_list.setAlternatingRowColors(True)
        self.design_list.itemChanged.connect(self._on_design_item_changed)
        self.design_list.currentItemChanged.connect(self._update_design_preview)
        rv.addWidget(self.design_list, 1)

        self.design_preview = QLabel("Selecione diretrizes para injetar 'Siga as diretrizes de design >lista<'.")
        self.design_preview.setWordWrap(True)
        self.design_preview.setStyleSheet("padding: 8px; border: 1px solid #475569; border-radius: 6px;")
        rv.addWidget(self.design_preview)

        btn_apply_d = QPushButton("🎨 Injetar 'Siga as diretrizes de design >lista<'")
        btn_apply_d.setMinimumHeight(36)
        btn_apply_d.clicked.connect(lambda: self._trigger_seed_id("siga_diretrizes_design_lista"))
        rv.addWidget(btn_apply_d)
        splitter.addWidget(right)

        splitter.setSizes([640, 560])
        root.addWidget(splitter, 1)

        self._refresh_seeds()
        self._populate_design_list()

    def selected_design_ids(self) -> list[str]:
        return [g.id for g in DESIGN_GUIDELINES if g.id in self._selected_design_ids]

    def _refresh_seeds(self) -> None:
        cat = self.cat_combo.currentData()
        needle = self.seed_search.text().strip().lower()
        self.seed_list.clear()
        for seed in MICROSEEDS:
            if cat != "__ALL__" and seed.category != cat:
                continue
            hay = f"{seed.category} {seed.label} {seed.prompt}".lower()
            if needle and needle not in hay:
                continue
            it = QListWidgetItem(f"[{seed.category}] {seed.label}")
            it.setData(Qt.ItemDataRole.UserRole, seed.id)
            it.setToolTip(seed.prompt)
            self.seed_list.addItem(it)
        if self.seed_list.count() > 0:
            self.seed_list.setCurrentRow(0)

    def _update_seed_preview(self, cur: QListWidgetItem | None, _prev) -> None:
        if cur is None:
            return
        sid = cur.data(Qt.ItemDataRole.UserRole)
        seed = MICROSEEDS_BY_ID.get(str(sid))
        if seed is not None:
            self.seed_preview.setText(seed.prompt)

    def _apply_current_seed(self) -> None:
        cur = self.seed_list.currentItem()
        if cur is not None:
            self._trigger_seed_id(str(cur.data(Qt.ItemDataRole.UserRole)))

    def _trigger_seed_id(self, seed_id: str) -> None:
        if seed_id not in MICROSEEDS_BY_ID:
            return
        rendered = render_microseed(seed_id, self.selected_design_ids(), single_line=True)
        self._on_apply_text(rendered, self.chk_append.isChecked())

    def _populate_design_list(self) -> None:
        self.design_list.blockSignals(True)
        self.design_list.clear()
        for g in DESIGN_GUIDELINES:
            it = QListWidgetItem(f"[{g.group}] {g.name}")
            it.setData(Qt.ItemDataRole.UserRole, g.id)
            it.setData(Qt.ItemDataRole.ToolTipRole, g.rules)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(
                Qt.CheckState.Checked if g.id in self._selected_design_ids else Qt.CheckState.Unchecked
            )
            self.design_list.addItem(it)
        self.design_list.blockSignals(False)
        self.design_title.setText(f"🎨 Diretrizes de Design >lista< ({len(self._selected_design_ids)}):")

    def _filter_design(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.design_list.count()):
            it = self.design_list.item(i)
            hay = f"{it.text()} {it.data(Qt.ItemDataRole.ToolTipRole)}".lower()
            it.setHidden(bool(needle) and needle not in hay)

    def _on_design_item_changed(self, item: QListWidgetItem) -> None:
        gid = str(item.data(Qt.ItemDataRole.UserRole))
        if item.checkState() == Qt.CheckState.Checked:
            self._selected_design_ids.add(gid)
        else:
            self._selected_design_ids.discard(gid)
        self.design_title.setText(f"🎨 Diretrizes de Design >lista< ({len(self._selected_design_ids)}):")

    def _update_design_preview(self, cur: QListWidgetItem | None, _prev) -> None:
        if cur is not None:
            self.design_preview.setText(str(cur.data(Qt.ItemDataRole.ToolTipRole)))

    def _set_design_selection(self, ids: list[str]) -> None:
        self._selected_design_ids = set(ids)
        self._populate_design_list()


class ImageStageTab(QWidget):
    """Aba 5: Área limpa dedicada para carregar/visualizar/copiar imagem via Ctrl+V / Ctrl+C."""

    def __init__(
        self,
        on_paste_request: Callable[[], None],
        on_copy_request: Callable[[], None],
        on_attach_ref: Callable[[str], None],
        on_cleared: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_attach_ref = on_attach_ref
        self._on_cleared = on_cleared
        self._image: QImage | None = None
        self._source: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        self.info_lbl = QLabel(
            "🖼️ Nenhuma imagem carregada — aperte Ctrl+V em qualquer aba para colar print ou arquivo do Nemo."
        )
        self.info_lbl.setStyleSheet("font-weight: 700;")
        top.addWidget(self.info_lbl, 1)

        btn_paste = QPushButton("📥 Colar (Ctrl+V)")
        btn_paste.clicked.connect(on_paste_request)
        self.btn_copy = QPushButton("📋 Copiar (Ctrl+C)")
        self.btn_copy.setEnabled(False)
        self.btn_copy.clicked.connect(on_copy_request)
        self.btn_ref = QPushButton("🔗 Anexar Ref. ao Prompt")
        self.btn_ref.setEnabled(False)
        self.btn_ref.clicked.connect(self._emit_ref)
        self.btn_save = QPushButton("💾 Salvar PNG")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self._save_png)
        self.btn_clear = QPushButton("🧹 Limpar Imagem")
        self.btn_clear.setEnabled(False)
        self.btn_clear.clicked.connect(self.clear_image)

        for b in (btn_paste, self.btn_copy, self.btn_ref, self.btn_save, self.btn_clear):
            top.addWidget(b)
        root.addLayout(top)

        self.preview_lbl = QLabel("Cole uma imagem com Ctrl+V\n(print, navegador ou arquivo copiado com Ctrl+C)")
        self.preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_lbl.setMinimumHeight(340)
        self.preview_lbl.setStyleSheet(
            "border: 2px dashed #475569; border-radius: 12px; color: #CBD5E1; font-size: 14px;"
        )
        root.addWidget(self.preview_lbl, 1)

    def current_image(self) -> QImage | None:
        return self._image

    def summary_badge(self) -> str:
        if self._image is None or self._image.isNull():
            return ""
        return f"🖼️ Img {self._image.width()}x{self._image.height()}"

    def set_image(self, image: QImage, source: str) -> None:
        self._image = image
        self._source = source
        pix = QPixmap.fromImage(image).scaled(
            820,
            460,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview_lbl.setPixmap(pix)
        self.info_lbl.setText(
            f"🖼️ Imagem carregada: {image.width()}x{image.height()} px ({source}) — Ctrl+C copia de volta"
        )
        for b in (self.btn_copy, self.btn_ref, self.btn_save, self.btn_clear):
            b.setEnabled(True)

    def _emit_ref(self) -> None:
        if self._image is None:
            return
        tag = f"[REFERÊNCIA VISUAL: {self._image.width()}x{self._image.height()}px | origem={self._source}]"
        self._on_attach_ref(tag)

    def _save_png(self) -> None:
        if self._image is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvar imagem colada", "anexo.png", "PNG (*.png)")
        if path:
            self._image.save(path, "PNG")
            self.info_lbl.setText(f"✓ Imagem salva em: {path}")

    def clear_image(self) -> None:
        self._image = None
        self._source = ""
        self.preview_lbl.clear()
        self.preview_lbl.setText("Cole uma imagem com Ctrl+V\n(print, navegador ou arquivo copiado com Ctrl+C)")
        self.info_lbl.setText("🖼️ Imagem removida. Aperte Ctrl+V em qualquer aba para carregar outra.")
        for b in (self.btn_copy, self.btn_ref, self.btn_save, self.btn_clear):
            b.setEnabled(False)
        self._on_cleared()
