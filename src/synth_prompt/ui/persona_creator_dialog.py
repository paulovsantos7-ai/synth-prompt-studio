"""Modal PyQt6 para criação e edição de Personas customizadas no SYNTH-PROMPT."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.custom_personas import (
    builtin_ids,
    dict_to_spec,
    save_custom_persona,
    slugify_persona_id,
)
from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA, TaxonSpec

KNOB_SPECS: tuple[tuple[str, str, int], ...] = (
    ("rigor", "Rigor (R)", 90),
    ("criatividade", "Criatividade (C)", 75),
    ("profundidade", "Profundidade (P)", 90),
    ("densidade", "Densidade Semântica", 85),
    ("pragmatismo", "Pragmatismo", 85),
    ("critica", "Senso Crítico", 80),
    ("listas", "Estruturação / Listas", 75),
    ("seguranca", "Segurança / Auditabilidade", 85),
)

ACCENT_PRESETS: tuple[str, ...] = (
    "#22D3EE",
    "#E2B46D",
    "#F59E0B",
    "#10B981",
    "#E879F9",
    "#EF4444",
    "#60A5FA",
    "#A78BFA",
)


class PersonaCreatorDialog(QDialog):
    """Criador/Editor visual de Personas com prévia de retrato e gerador de prompt ilustrativo."""

    def __init__(
        self,
        *,
        edit_spec: TaxonSpec | None = None,
        tokens: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._edit_spec = edit_spec
        self._tokens = dict(tokens or {})
        self._id_manually_edited = edit_spec is not None
        self._accent_hex = str(getattr(edit_spec, "accent_color", "#22D3EE") or "#22D3EE")
        self._portrait_source: Path | None = None
        self._clear_portrait = False
        self.created_spec: TaxonSpec | None = None

        self.setWindowTitle("Editar Persona" if edit_spec else "Nova Persona — SYNTH-PROMPT")
        self.resize(900, 650)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        body = QHBoxLayout()
        body.setSpacing(14)

        # --- COLUNA ESQUERDA: PRÉVIA DA PERSONA ---
        preview_card = QFrame()
        preview_card.setObjectName("blueGlassCard")
        preview_card.setFixedWidth(250)
        pl = QVBoxLayout(preview_card)
        pl.setContentsMargins(14, 14, 14, 14)
        pl.setSpacing(10)

        title_prev = QLabel("PRÉVIA DA PERSONA")
        title_prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_prev.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 1px;")
        pl.addWidget(title_prev)

        self.portrait_lbl = QLabel()
        self.portrait_lbl.setFixedSize(148, 148)
        self.portrait_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pl.addWidget(self.portrait_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        self.preview_name = QLabel("Nova Persona")
        self.preview_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_name.setWordWrap(True)
        self.preview_name.setStyleSheet("font-size: 15px; font-weight: 800;")
        pl.addWidget(self.preview_name)

        self.preview_sub = QLabel("Espécie / Papel")
        self.preview_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_sub.setWordWrap(True)
        self.preview_sub.setStyleSheet("font-size: 11px; opacity: 0.8;")
        pl.addWidget(self.preview_sub)

        self.preview_dna = QLabel("R:90 · C:75 · P:90")
        self.preview_dna.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_dna.setStyleSheet("font-size: 11px; font-weight: 700;")
        pl.addWidget(self.preview_dna)

        btn_pick_img = QPushButton("🖼️ Escolher retrato…")
        btn_pick_img.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_pick_img.clicked.connect(self._pick_portrait)
        pl.addWidget(btn_pick_img)

        btn_clear_img = QPushButton("♻️ Usar retrato procedural")
        btn_clear_img.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_img.clicked.connect(self._reset_portrait)
        pl.addWidget(btn_clear_img)

        btn_copy_prompt = QPushButton("🎨 Copiar prompt de retrato")
        btn_copy_prompt.setToolTip(
            "Copia um prompt pronto no padrão editorial do Panteão para gerar o retrato desta persona."
        )
        btn_copy_prompt.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy_prompt.clicked.connect(self._copy_portrait_prompt)
        pl.addWidget(btn_copy_prompt)

        self.portrait_status = QLabel("Modo: busto procedural")
        self.portrait_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.portrait_status.setWordWrap(True)
        self.portrait_status.setStyleSheet("font-size: 10px;")
        pl.addWidget(self.portrait_status)
        pl.addStretch(1)

        body.addWidget(preview_card)

        # --- COLUNA DIREITA: FORMULÁRIO EM ABAS ---
        self.tabs = QTabWidget()
        body.addWidget(self.tabs, 1)

        # Aba 1: Identidade
        tab_id = QWidget()
        f1 = QFormLayout(tab_id)
        f1.setSpacing(9)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Ex.: O Cartógrafo de Sistemas")
        self.name_edit.textChanged.connect(self._on_name_changed)
        f1.addRow("Nome da Persona*:", self.name_edit)

        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("ex.: cartografo_sistemas (usado no arquivo do retrato)")
        self.id_edit.textEdited.connect(self._on_id_manual)
        if edit_spec is not None:
            self.id_edit.setReadOnly(True)
        f1.addRow("ID (TaxonSpec.id)*:", self.id_edit)

        self.kingdom_combo = QComboBox()
        self.kingdom_combo.setEditable(True)
        kingdoms = sorted({str(getattr(t, "kingdom", "")) for t in BUILTIN_TAXA if getattr(t, "kingdom", "")})
        if not kingdoms:
            kingdoms = [
                "Regnum Architectura (Arquitetura, Código & Sistemas)",
                "Regnum Investigatio (Pesquisa, OSINT & Evidências)",
                "Regnum Strategia (Estratégia & Mercado)",
                "Regnum Poiesis (Arte, Narrativa & Semiótica)",
                "Regnum Paideia (Pedagogia & Didática)",
            ]
        self.kingdom_combo.addItems(kingdoms)
        f1.addRow("Reino / Categoria:", self.kingdom_combo)

        self.species_edit = QLineEdit()
        self.species_edit.setPlaceholderText("Ex.: Arquiteto Forense · Mapeamento de Dependências")
        self.species_edit.textChanged.connect(self._refresh_preview)
        f1.addRow("Papel / Espécie:", self.species_edit)

        self.binomial_edit = QLineEdit()
        self.binomial_edit.setPlaceholderText("Ex.: Architectus cartographus · var. nexus")
        f1.addRow("Nome Binomial:", self.binomial_edit)

        # Linha ícone + cor
        style_row = QHBoxLayout()
        self.icon_edit = QLineEdit("✦")
        self.icon_edit.setMaximumWidth(64)
        self.icon_edit.textChanged.connect(self._refresh_preview)
        style_row.addWidget(QLabel("Símbolo:"))
        style_row.addWidget(self.icon_edit)

        self.color_btn = QPushButton(self._accent_hex)
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.color_btn.clicked.connect(self._pick_color)
        style_row.addWidget(QLabel("Cor:"))
        style_row.addWidget(self.color_btn)

        for hx in ACCENT_PRESETS:
            sw = QPushButton()
            sw.setFixedSize(20, 20)
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.setStyleSheet(f"background-color: {hx}; border: 1px solid #475569; border-radius: 4px;")
            sw.clicked.connect(lambda _=False, c=hx: self._set_color(c))
            style_row.addWidget(sw)
        style_row.addStretch(1)
        f1.addRow("Visual:", style_row)

        self.tagline_edit = QPlainTextEdit()
        self.tagline_edit.setPlaceholderText("Resumo curto de 1–2 frases exibido no tooltip e na barra de prévia.")
        self.tagline_edit.setMaximumHeight(92)
        f1.addRow("Tagline*:", self.tagline_edit)

        self.tabs.addTab(tab_id, "1. Identidade")

        # Aba 2: Diretiva & DNA (Knobs)
        tab_dir = QWidget()
        l2 = QVBoxLayout(tab_dir)
        l2.setSpacing(8)

        l2.addWidget(QLabel("Diretiva de Sistema (system_directive)* — como esta persona pensa e responde:"))
        self.directive_edit = QPlainTextEdit()
        self.directive_edit.setPlaceholderText(
            "[ARQUÉTIPO: ...] Atue como... Defina princípios invioláveis, etapas obrigatórias e formato de saída."
        )
        l2.addWidget(self.directive_edit, 1)

        knobs_box = QFrame()
        kf = QFormLayout(knobs_box)
        kf.setSpacing(5)
        self._knob_sliders: dict[str, QSlider] = {}
        self._knob_labels: dict[str, QLabel] = {}
        for key, label, default_val in KNOB_SPECS:
            row = QHBoxLayout()
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(0, 100)
            sld.setValue(default_val)
            val_lbl = QLabel(str(default_val))
            val_lbl.setMinimumWidth(30)
            sld.valueChanged.connect(lambda v, lb=val_lbl: (lb.setText(str(v)), self._refresh_preview()))
            row.addWidget(sld, 1)
            row.addWidget(val_lbl)
            self._knob_sliders[key] = sld
            self._knob_labels[key] = val_lbl
            kf.addRow(label + ":", row)
        l2.addWidget(knobs_box)
        self.tabs.addTab(tab_dir, "2. Diretiva & DNA")

        # Aba 3: Escopo tático
        tab_scope = QWidget()
        f3 = QFormLayout(tab_scope)
        f3.setSpacing(8)

        self.domains_edit = QPlainTextEdit()
        self.domains_edit.setPlaceholderText("Um domínio por linha (ex.: Engenharia de Contexto)")
        self.domains_edit.setMaximumHeight(85)
        f3.addRow("Domínios:", self.domains_edit)

        self.deliverables_edit = QPlainTextEdit()
        self.deliverables_edit.setPlaceholderText("Um entregável por linha (ex.: Plano de execução auditável)")
        self.deliverables_edit.setMaximumHeight(85)
        f3.addRow("Entregáveis:", self.deliverables_edit)

        self.checklist_edit = QPlainTextEdit()
        self.checklist_edit.setPlaceholderText("Um item do checklist tático por linha")
        self.checklist_edit.setMaximumHeight(95)
        f3.addRow("Checklist Tático:", self.checklist_edit)

        self.constraints_edit = QPlainTextEdit()
        self.constraints_edit.setPlaceholderText("Uma restrição inviolável por linha")
        self.constraints_edit.setMaximumHeight(85)
        f3.addRow("Restrições:", self.constraints_edit)

        self.tabs.addTab(tab_scope, "3. Escopo & Regras")

        root.addLayout(body, 1)

        # --- RODAPÉ ---
        footer = QHBoxLayout()
        footer.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        self.btn_save = QPushButton("💾 Salvar Persona")
        self.btn_save.setObjectName("articulateBtn")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.clicked.connect(self._on_save)
        footer.addWidget(btn_cancel)
        footer.addWidget(self.btn_save)
        root.addLayout(footer)

        if edit_spec is not None:
            self._load_spec(edit_spec)
        self._set_color(self._accent_hex)
        self._refresh_preview()

    def _load_spec(self, spec: TaxonSpec) -> None:
        self.name_edit.setText(str(getattr(spec, "archetype", "")))
        self.id_edit.setText(str(getattr(spec, "id", "")))
        kingdom = str(getattr(spec, "kingdom", ""))
        if kingdom:
            idx = self.kingdom_combo.findText(kingdom)
            if idx >= 0:
                self.kingdom_combo.setCurrentIndex(idx)
            else:
                self.kingdom_combo.setEditText(kingdom)
        self.species_edit.setText(str(getattr(spec, "species_name", "")))
        self.binomial_edit.setText(str(getattr(spec, "binomial", "")))
        self.icon_edit.setText(str(getattr(spec, "icon", "✦")))
        self._accent_hex = str(getattr(spec, "accent_color", "#22D3EE") or "#22D3EE")
        self.tagline_edit.setPlainText(str(getattr(spec, "tagline", "")))
        self.directive_edit.setPlainText(str(getattr(spec, "system_directive", "")))

        knobs = dict(getattr(spec, "knobs", {}) or {})
        for k, sld in self._knob_sliders.items():
            if k in knobs:
                sld.setValue(int(knobs[k]))

        self.domains_edit.setPlainText("\n".join(getattr(spec, "default_domains", ()) or ()))
        self.deliverables_edit.setPlainText("\n".join(getattr(spec, "default_deliverables", ()) or ()))
        self.checklist_edit.setPlainText("\n".join(getattr(spec, "tactical_checklist", ()) or ()))
        self.constraints_edit.setPlainText("\n".join(getattr(spec, "default_constraints", ()) or ()))

    def _on_name_changed(self, text: str) -> None:
        if not self._id_manually_edited:
            self.id_edit.setText(slugify_persona_id(text))
        self._refresh_preview()

    def _on_id_manual(self, _text: str) -> None:
        self._id_manually_edited = True

    def _set_color(self, hex_code: str) -> None:
        self._accent_hex = hex_code
        self.color_btn.setText(hex_code.upper())
        self.color_btn.setStyleSheet(
            f"background-color: {hex_code}; color: #090B10; font-weight: 800; padding: 3px 10px; border-radius: 5px;"
        )
        self._refresh_preview()

    def _pick_color(self) -> None:
        col = QColorDialog.getColor(QColor(self._accent_hex), self, "Escolher cor da Persona")
        if col.isValid():
            self._set_color(col.name())

    def _pick_portrait(self) -> None:
        src, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher retrato da Persona",
            str(Path.home()),
            "Imagens (*.png *.jpg *.jpeg *.webp *.svg)",
        )
        if not src:
            return
        self._portrait_source = Path(src)
        self._clear_portrait = False
        self.portrait_status.setText(f"Retrato: {self._portrait_source.name}")
        self._refresh_preview()

    def _reset_portrait(self) -> None:
        self._portrait_source = None
        self._clear_portrait = True
        self.portrait_status.setText("Modo: busto procedural")
        self._refresh_preview()

    def _copy_portrait_prompt(self) -> None:
        name = self.name_edit.text().strip() or "Nova Persona"
        role = self.species_edit.text().strip() or self.tagline_edit.toPlainText().strip() or "master strategist"
        prompt = (
            f"Stylized editorial head-and-shoulders portrait representing '{name}' ({role}), "
            f"clean graphic novel ink linework and painterly digital illustration style, "
            f"subtle geometric halo rings and thematic sigils floating behind against a deep dark slate background, "
            f"dramatic rim lighting in {self._accent_hex}, face centered in frame, 1:1 aspect ratio, no text."
        )
        QApplication.clipboard().setText(prompt)
        self.portrait_status.setText("Prompt de retrato copiado!")

    def _lines(self, editor: QPlainTextEdit) -> tuple[str, ...]:
        return tuple(ln.strip() for ln in editor.toPlainText().splitlines() if ln.strip())

    def _build_draft_dict(self) -> dict[str, Any]:
        name = self.name_edit.text().strip() or "Nova Persona"
        sid = slugify_persona_id(self.id_edit.text().strip() or name)
        kingdom = self.kingdom_combo.currentText().strip() or "Regnum Architectura (Arquitetura, Código & Sistemas)"
        species = self.species_edit.text().strip() or f"Persona Customizada · {name}"
        binomial = self.binomial_edit.text().strip() or f"Persona customis · var. {sid}"
        icon = (self.icon_edit.text().strip() or "✦")[:4]
        tagline = self.tagline_edit.toPlainText().strip() or species
        directive = self.directive_edit.toPlainText().strip() or f"[ARQUÉTIPO: {name}] Atue como {species}. {tagline}"
        knobs = {k: sld.value() for k, sld in self._knob_sliders.items()}

        return {
            "id": sid,
            "kingdom": kingdom,
            "phylum": "Phylum Customis (Personas do Usuário)",
            "order": f"Ordo {name}",
            "family_id": f"fam_{sid}",
            "family_name": f"Familia {name}",
            "archetype": name,
            "species_name": species,
            "binomial": binomial,
            "icon": icon,
            "accent_color": self._accent_hex,
            "tagline": tagline,
            "system_directive": directive,
            "knobs": knobs,
            "default_tabs": ("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
            "specialized_tool": "archetype",
            "tactical_checklist": self._lines(self.checklist_edit) or ("Aplicar rigor estrutural e clareza técnica",),
            "default_domains": self._lines(self.domains_edit) or (kingdom,),
            "default_deliverables": self._lines(self.deliverables_edit) or ("Entrega estruturada no perfil da persona",),
            "default_constraints": self._lines(self.constraints_edit) or ("Não inventar fatos ou símbolos ausentes",),
        }

    def _refresh_preview(self) -> None:
        from synth_prompt.ui.archetype_inventory import render_persona_portrait

        draft = dict_to_spec(self._build_draft_dict())
        self.preview_name.setText(draft.archetype)
        self.preview_sub.setText(draft.species_name)
        r = self._knob_sliders["rigor"].value()
        c = self._knob_sliders["criatividade"].value()
        p = self._knob_sliders["profundidade"].value()
        self.preview_dna.setText(f"R:{r}  ·  C:{c}  ·  P:{p}")
        self.preview_dna.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {self._accent_hex};")

        bg_hex = str(self._tokens.get("bg_deep") or self._tokens.get("bg", "#0F172A"))
        if self._portrait_source is not None and self._portrait_source.is_file():
            # Renderiza preview direto da imagem escolhida sem precisar salvar antes
            src = QPixmap(str(self._portrait_source))
            if not src.isNull():
                pix = src.scaled(
                    144,
                    144,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                sx = max(0, (pix.width() - 144) // 2)
                sy = max(0, (pix.height() - 144) // 2)
                self.portrait_lbl.setPixmap(pix.copy(sx, sy, 144, 144))
                self.portrait_lbl.setStyleSheet(
                    f"border: 2px solid {self._accent_hex}; border-radius: 14px; padding: 1px;"
                )
                return

        self.portrait_lbl.setStyleSheet("background: transparent;")
        pix = render_persona_portrait(
            draft,
            accent_hex=self._accent_hex,
            bg_hex=bg_hex,
            size=144,
            selected=True,
        )
        self.portrait_lbl.setPixmap(pix)

    def _on_save(self) -> None:
        name = self.name_edit.text().strip()
        directive = self.directive_edit.toPlainText().strip()
        if not name:
            QMessageBox.warning(self, "Campo obrigatório", "Informe o nome da persona.")
            self.tabs.setCurrentIndex(0)
            self.name_edit.setFocus()
            return
        if not directive:
            QMessageBox.warning(self, "Campo obrigatório", "Informe a diretiva de sistema (aba 2).")
            self.tabs.setCurrentIndex(1)
            self.directive_edit.setFocus()
            return

        draft_dict = self._build_draft_dict()
        sid = draft_dict["id"]
        if self._edit_spec is None and sid in builtin_ids():
            QMessageBox.warning(
                self,
                "ID reservado",
                f"O ID '{sid}' pertence a uma persona nativa. Escolha outro ID para sua persona.",
            )
            self.tabs.setCurrentIndex(0)
            self.id_edit.setFocus()
            return

        self.created_spec = save_custom_persona(
            draft_dict,
            portrait_source=self._portrait_source,
            clear_portrait=self._clear_portrait,
        )
        self.accept()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.preview:
        app = QApplication(sys.argv)
        dlg = PersonaCreatorDialog()
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.created_spec is not None:
            print(f"[SALVO] {dlg.created_spec.id} -> {dlg.created_spec.archetype}")
        raise SystemExit(0)
