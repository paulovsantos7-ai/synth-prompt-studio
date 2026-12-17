"""Popup de Tutorial interativo e Manual do Sistema pesquisável — SYNTH-PROMPT / DEVe."""
from __future__ import annotations

import unicodedata
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


def _fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


MANUAL_SECTIONS: tuple[dict[str, str], ...] = (
    {
        "id": "deve",
        "icon": "⚡",
        "title": "1. Filosofia DEVe",
        "keywords": "deve declare compile verify god fluxo inicio tutorial",
        "body": """
        <h2>DEVe — Declare the idea. Compile the intention. Verify like GOD.</h2>
        <p>O <b>SYNTH-PROMPT</b> transforma intenções humanas soltas em prompts cirúrgicos, auditáveis e reproduzíveis
        em três etapas:</p>
        <ol>
          <li><b>DECLARE:</b> escolha um arquétipo no <i>Inventário Rápido</i> (1 clique) ou filtre por palavra-chave.</li>
          <li><b>COMPILE:</b> ajuste os <i>Knobs</i> (rigor, densidade, crítica, pragmatismo, profundidade) e o contexto da tarefa.</li>
          <li><b>VERIFY:</b> inspecione entregas, restrições e critérios epistêmicos antes de disparar o prompt para qualquer LLM.</li>
        </ol>
        <p>Use o botão <b>📖 Manual</b> a qualquer momento (ou <code>F1</code>) para consultar este guia.</p>
        """,
    },
    {
        "id": "inventory",
        "icon": "🎒",
        "title": "2. Inventário Rápido & Filtros",
        "keywords": "inventario rapido grade busca filtro palavra chave icone slots arvore",
        "body": """
        <h2>Inventário Rápido de Arquétipos</h2>
        <p>Sem precisar expandir árvores para achar o que precisa: o <b>Inventário Rápido</b> exibe todos os arquétipos
        em uma grade clicável com indicadores visuais imediatos:</p>
        <ul>
          <li><b>Abas de Categoria (Topo):</b> filtre por Reino (<i>Investigatio, Architectura, Strategia, Poiesis…</i>) em 1 clique.</li>
          <li><b>Filtro por Palavra-Chave:</b> digite qualquer termo (com ou sem acento, ex.: <code>codigo</code>, <code>memoria</code>,
          <code>marketing</code>, <code>semiotica</code>, <code>osint</code>) para filtrar nome, binômio, domínios e entregas em tempo real.</li>
          <li><b>Chips Rápidos:</b> clique em tags prontas abaixo da busca para recortar instantaneamente a grade.</li>
          <li><b>Indicadores Visuais no Slot:</b> cada card exibe o ícone, a cor do táxon e mini-medidores de DNA:
          <b>R</b> (Rigor), <b>C</b> (Criatividade) e <b>P</b> (Profundidade).</li>
          <li><b>Clique simples</b> seleciona e mostra prévia; <b>Duplo clique</b> (ou <i>▶ Usar Arquétipo</i>) abre direto no Estúdio.</li>
          <li>Caso deseje explorar a taxonomia hierárquica completa, alterne para <b>🌿 Árvore Filogenética</b> no topo do painel.</li>
        </ul>
        """,
    },
    {
        "id": "pantheon",
        "icon": "🏛️",
        "title": "3. Panteão de Arquétipos Especiais",
        "keywords": "homero deus menino code naturalist mutus liber inquisidor arquetipos panteao",
        "body": """
        <h2>Arquétipos de Assinatura do Panteão</h2>
        <ul>
          <li><b>📜 Homero:</b> guardião da memória, ontologia e gênese — constrói timelines gráficas em 6 atos
          (<i>"Canta, ó Musa"</i>) da primeira pergunta até o código real implementado.</li>
          <li><b>🔥 O Deus Menino:</b> Eros promovido ao trono de Zeus sob o signo de Mamon — transforma ideias abstratas
          em ofertas irresistíveis, copy visceral, guerrilha e plano de caixa em 72h.</li>
          <li><b>🧬 _Code_naturalist:</b> o Pai do Código — escopo estrito em arquitetura, linhas de código, API/ABI/FFI,
          interoperabilidade e dissecação até a medula na Matriz do Todo Indivisível.</li>
          <li><b>👁️ MUTUS LIBER:</b> o Livro Mudo — voto absoluto de silêncio verbal; responde exclusivamente por cores
          (HEX/OKLCH), grafismos, loops recursivos <i>metameta</i>, randomização paralela e apontamento obsessivo (<code>☞</code>) com revisão dupla.</li>
        </ul>
        """,
    },
    {
        "id": "skins",
        "icon": "🎨",
        "title": "4. Motor de Skins OKLCH / APCA",
        "keywords": "skin tema cor contraste apca wcag oklch paper daylight amber brutalist crimson",
        "body": """
        <h2>Skins Neuroergonômicas e Temas Clássicos</h2>
        <p>O motor de skins combina espaço perceptual <b>OKLCH</b>, verificação de contraste <b>APCA 0.0.98G-4g</b>
        (anti-halation) e <b>WCAG 2.x AA/AAA</b>:</p>
        <ul>
          <li><b>🌙 Nocturne Calm:</b> foco profundo de longa duração.</li>
          <li><b>📄 E-Ink Paper:</b> polaridade clara diurna sem ofuscamento.</li>
          <li><b>🕯️ Circadian Amber:</b> uso noturno com baixa luz azul.</li>
          <li><b>🌿 Sage Neuro:</b> baixo ruído visual e cantos suaves.</li>
          <li><b>⬛ Brutalist Terminal:</b> monoespaçado de alta velocidade, zero ornamento.</li>
          <li><b>🛡️ Zero-Trust Red-Team:</b> auditoria e alerta tático.</li>
        </ul>
        <p>Todas as skins clássicas (<i>Cyber Glass, Phosphor CRT, Winamp Classic 98, High Contrast Flat</i>) também
        preservam suas paletas reais com <code>Fusion + QPalette</code>.</p>
        """,
    },
    {
        "id": "shortcuts",
        "icon": "⌨️",
        "title": "5. Atalhos & Dicas de Produtividade",
        "keywords": "atalho teclado hotkey ctrl f1 esc enter busca rapido",
        "body": """
        <h2>Atalhos do Sistema</h2>
        <ul>
          <li><code>Ctrl + K</code> — abre o Inventário Rápido e foca imediatamente o filtro por palavra-chave.</li>
          <li><code>Duplo Clique</code> no ícone do arquétipo — entra direto no Estúdio configurado.</li>
          <li><code>F1</code> — abre este Manual do Sistema a qualquer momento.</li>
          <li><code>ESC</code> — pula a cortina de inicialização (Boot Curtain) ou fecha janelas de tutorial/manual.</li>
        </ul>
        """,
    },
)


class SystemManualDialog(QDialog):
    """Manual completo do sistema com índice lateral, busca instantânea e adaptação à skin ativa."""

    def __init__(self, tokens: dict[str, Any] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens: dict[str, Any] = dict(tokens or {})
        self.setWindowTitle("📖 Manual do Sistema — SYNTH-PROMPT (DEVe)")
        self.resize(860, 560)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        title = QLabel("📖 Manual do Sistema — DEVe")
        title.setObjectName("launcherTitle")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔎 Pesquisar no manual (ex.: Inventário, Homero, skins, atalhos)…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumWidth(320)
        self.search_edit.textChanged.connect(self._filter_sections)
        top.addWidget(title)
        top.addStretch(1)
        top.addWidget(self.search_edit)
        lay.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.nav_list = QListWidget()
        self.nav_list.setMinimumWidth(240)
        self.nav_list.setMaximumWidth(300)
        self.nav_list.currentRowChanged.connect(self._on_section_changed)

        self.viewer = QTextBrowser()
        self.viewer.setOpenExternalLinks(True)

        splitter.addWidget(self.nav_list)
        splitter.addWidget(self.viewer)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        lay.addWidget(splitter, 1)

        foot = QHBoxLayout()
        motto = QLabel("DEVe — Declare the idea. Compile the intention. Verify like GOD.")
        motto.setObjectName("launcherMuted")
        close_btn = QPushButton("Fechar Manual")
        close_btn.setObjectName("articulateBtn")
        close_btn.clicked.connect(self.accept)
        foot.addWidget(motto)
        foot.addStretch(1)
        foot.addWidget(close_btn)
        lay.addLayout(foot)

        self._filtered: list[dict[str, str]] = []
        self._filter_sections("")

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        self._render_current()

    def _filter_sections(self, query: str) -> None:
        q = _fold(query).strip()
        self.nav_list.blockSignals(True)
        self.nav_list.clear()
        self._filtered = []
        for sec in MANUAL_SECTIONS:
            hay = _fold(f"{sec['title']} {sec['keywords']} {sec['body']}")
            if not q or all(tok in hay for tok in q.split()):
                self._filtered.append(sec)
                item = QListWidgetItem(f"{sec['icon']}  {sec['title']}")
                self.nav_list.addItem(item)
        self.nav_list.blockSignals(False)
        if self._filtered:
            self.nav_list.setCurrentRow(0)
            self._render_current()
        else:
            self.viewer.setHtml("<p>Nenhum capítulo corresponde à busca.</p>")

    def _on_section_changed(self, _row: int) -> None:
        self._render_current()

    def _render_current(self) -> None:
        row = self.nav_list.currentRow()
        if row < 0 or row >= len(self._filtered):
            return
        sec = self._filtered[row]
        text = str(self._tokens.get("text") or self._tokens.get("fg", "#F1F5F9"))
        accent = str(self._tokens.get("accent", "#38BDF8"))
        surface = str(self._tokens.get("surface", "#162033"))
        border = str(self._tokens.get("border", "#334155"))
        html = f"""
        <html><head><style>
            body {{ color: {text}; font-size: 13px; line-height: 1.55; margin: 10px 14px; }}
            h2 {{ color: {accent}; margin-top: 2px; border-bottom: 1px solid {border}; padding-bottom: 6px; }}
            li {{ margin-bottom: 6px; }}
            code {{ background-color: {surface}; color: {accent}; padding: 2px 5px; border-radius: 4px; }}
        </style></head><body>{sec['body']}</body></html>
        """
        self.viewer.setHtml(html)


class TutorialWelcomePopup(QDialog):
    """Popup rápido de tutorial que apresenta o fluxo DEVe e abre o Manual completo em 1 clique."""

    def __init__(
        self,
        tokens: dict[str, Any] | None = None,
        *,
        hide_checked: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tokens: dict[str, Any] = dict(tokens or {})
        self.setWindowTitle("⚡ Tutorial Rápido — SYNTH-PROMPT (DEVe)")
        self.setMinimumWidth(560)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)

        hdr = QLabel("⚡ Guia Rápido — DEVe")
        hdr.setObjectName("launcherTitle")
        sub = QLabel("Declare the idea. Compile the intention. Verify like GOD.")
        sub.setObjectName("launcherAccent")
        lay.addWidget(hdr)
        lay.addWidget(sub)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        steps = (
            ("🎒 1. DECLARE", "Clique direto no ícone do arquétipo no Inventário Rápido ou filtre por palavra-chave."),
            ("🎛️ 2. COMPILE", "Calibre os knobs, adicione contexto e deixe o sistema montar a arquitetura do prompt."),
            ("🛡️ 3. VERIFY", "Revise restrições, evidências e entregas com rigor antes de executar."),
        )
        for st_title, st_desc in steps:
            box = QFrame()
            box.setObjectName("blueGlassCard")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            bl.setSpacing(6)
            lt = QLabel(st_title)
            lt.setObjectName("launcherAccent")
            ld = QLabel(st_desc)
            ld.setWordWrap(True)
            bl.addWidget(lt)
            bl.addWidget(ld, 1)
            cards_row.addWidget(box, 1)
        lay.addLayout(cards_row)

        self.dont_show_chk = QCheckBox("Não mostrar este tutorial automaticamente ao iniciar")
        self.dont_show_chk.setChecked(bool(hide_checked))
        lay.addWidget(self.dont_show_chk)

        btn_row = QHBoxLayout()
        self.manual_btn = QPushButton("📖 Abrir Manual do Sistema")
        self.manual_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manual_btn.clicked.connect(self._open_manual)

        self.start_btn = QPushButton("▶ Começar Agora")
        self.start_btn.setObjectName("articulateBtn")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.clicked.connect(self.accept)

        btn_row.addWidget(self.manual_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.start_btn)
        lay.addLayout(btn_row)

    def dont_show_again(self) -> bool:
        return bool(self.dont_show_chk.isChecked())

    def _open_manual(self) -> None:
        dlg = SystemManualDialog(tokens=self._tokens, parent=self)
        dlg.exec()
