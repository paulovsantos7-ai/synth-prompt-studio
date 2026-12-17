"""Módulos Especializados sob Demanda: Lab OSINT Destruidor de Mundos + Bancada Tática de Arquétipo."""
from __future__ import annotations

import random
from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.core.taxonomy_engine import TaxonSpec
from synth_prompt.system.clipboard import copy_text

SEARCH_ENGINES: tuple[tuple[str, str], ...] = (
    ("Google Dorking", "google"),
    ("Bing / DuckDuckGo", "bing_ddg"),
    ("Yandex (Indexação Profunda)", "yandex"),
    ("GitHub Code Search", "github"),
    ("Shodan / Censys (Infra)", "shodan"),
    ("Wayback Machine (Arquivo)", "wayback"),
    ("arXiv / Semantic Scholar", "academic"),
    ("Crossref / Google Scholar / DOI", "doi"),
)

DORK_OPERATORS: tuple[tuple[str, str], ...] = (
    ("Documentos Técnicos (PDF/DOCX/PPTX)", 'filetype:pdf OR filetype:docx OR filetype:pptx'),
    ("Datasets & Planilhas (CSV/XLSX/JSON)", 'filetype:csv OR filetype:xlsx OR filetype:json'),
    ("Diretórios & Índices Abertos", 'intitle:"index of" OR inurl:archive OR inurl:backup'),
    ("Perfis, Autores & Organizações", 'intext:"author" OR intext:"correspondence" OR site:linkedin.com OR site:github.com'),
    ("Papers & Pré-prints Recentes", 'site:arxiv.org OR site:biorxiv.org OR site:ssrn.com OR site:zenodo.org'),
    ("Literatura Cinzenta & Relatórios Gov/Edu", 'site:.gov OR site:.edu OR site:.org filetype:pdf'),
    ("Subdomínios & Endpoints Públicos", 'site:*.ALVO -www'),
    ("Logs / Specs / OpenAPI / Swagger", 'inurl:swagger OR inurl:openapi OR filetype:yaml OR filetype:toml'),
    ("Menções em Fóruns & Issues Técnicas", 'site:reddit.com OR site:news.ycombinator.com OR site:github.com/issues'),
    ("Exclusão de Ruído SEO / Pinterest", '-site:pinterest.* -site:quora.com -inurl:utm_'),
)

SCRAPING_MODULES: tuple[str, ...] = (
    "Descoberta via robots.txt + sitemap.xml + feeds RSS/Atom",
    "Extração estruturada de JSON-LD / OpenGraph / Microdata",
    "Pipeline Python httpx + BeautifulSoup / lxml (estático rápido)",
    "Pipeline Playwright headless c/ espera determinística (SPAs)",
    "Deduplicação por SHA-256 + normalização de datas/entidades",
    "Rate-limiting exponencial, cache local SQLite e respeito a ToS",
    "Exportação limpa em JSONL + CSV + grafo de citações/entidades",
)

IMAGE_FORENSIC_MODULES: tuple[str, ...] = (
    "OCR completo: extrair TODOS os nomes próprios, empresas, @handles e URLs",
    "Tabela de entidades extraídas com nível de confiança (ALTA / MÉDIA / ILEGÍVEL)",
    "Extração de datas, horários, números de série, placas, códigos e marcas d'água",
    "Identificação de UI, sistema operacional, fontes, idioma e contexto geográfico",
    "Pivots de Busca Reversa (Yandex Images, Google Lens, TinEye) + dorks por nome exato",
    "Auditoria de inconsistências visuais (cortes, artefatos, compressão, metadados)",
)

RANDOM_ANGLES: tuple[str, ...] = (
    "perspectiva de literatura cinzenta (teses, relatórios técnicos, RFCs)",
    "busca em idiomas alternativos (EN, DE, FR, ES, RU, ZH) com tradução dos termos",
    "exploração temporal em fatias (antes de 2020 vs. 2023-2026) via Wayback e after:/before:",
    "busca por ferramentas/repositórios abandonados no GitHub e issues fechadas",
    "cruzamento de citações reversas (quem criticou ou replicou o trabalho original)",
    "pesquisa por datasets brutos, anexos suplementares e tabelas em CSV/JSON/PDF",
    "variação de sinônimos técnicos, jargões de nicho e siglas pouco indexadas",
    "exploração de domínios acadêmicos e institucionais (.edu, .ac.uk, .gov, .org)",
)


class DestruidorDeMundosTab(QWidget):
    """Módulo Especializado: OSINT Pesada, Dorking, Pesquisa Acadêmica, Randomização, Web Scraping e Extração de Imagens/Nomes."""

    def __init__(
        self,
        taxon: TaxonSpec,
        on_inject_prompt: Callable[[str, bool], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.taxon = taxon
        self._on_inject_prompt = on_inject_prompt
        self._rng = random.Random()

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # Cabeçalho do Módulo Especializado
        hdr = QFrame()
        hdr.setObjectName("skinBar")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(10, 6, 10, 6)
        lbl = QLabel(f"{taxon.icon} {taxon.archetype.upper()} — {taxon.species_name}  ({taxon.binomial})")
        lbl.setStyleSheet(f"font-weight: 900; color: {taxon.accent_color};")
        hl.addWidget(lbl, 1)

        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("Alvo / Tema / Domínio / Entidade (opcional — ou use seleções abaixo)...")
        self.target_input.setMinimumWidth(330)
        hl.addWidget(self.target_input, 1)

        btn_rand = QPushButton("🎲 Randomizar Vetores")
        btn_rand.setToolTip("Embaralha operadores, motores e ângulos de busca para furar bolhas")
        btn_rand.clicked.connect(self._randomize_queries)
        hl.addWidget(btn_rand)
        root.addWidget(hdr)

        # Sub-abas limpas do Destruidor de Mundos
        sub = QTabWidget()

        # --- Sub-aba 1: Dorking, Motores & Randomização ---
        tab_dork = QWidget()
        dg = QGridLayout(tab_dork)
        dg.setSpacing(8)

        self.list_engines = self._make_multi_list(dg, 0, "1. 🌐 Motores de Busca & Índices")
        for label, code in SEARCH_ENGINES:
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, code)
            self.list_engines.addItem(it)
        for i in (0, 2, 3, 6):
            self.list_engines.item(i).setSelected(True)

        self.list_dorks = self._make_multi_list(dg, 1, "2. 🗡️ Operadores de Dorking & Referências")
        for label, expr in DORK_OPERATORS:
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, expr)
            it.setToolTip(expr)
            self.list_dorks.addItem(it)
        for i in (0, 4, 5, 9):
            self.list_dorks.item(i).setSelected(True)

        # Painel direito: Queries compiladas/randomizadas prontas
        qbox = QWidget()
        qv = QVBoxLayout(qbox)
        qv.setContentsMargins(0, 0, 0, 0)
        qv.addWidget(QLabel("3. ⚡ Bateria de Dorks & Consultas (Prontas p/ Copiar)"))
        self.dork_output = QPlainTextEdit()
        self.dork_output.setReadOnly(True)
        qv.addWidget(self.dork_output, 1)

        qbtns = QHBoxLayout()
        btn_gen = QPushButton("🔄 Compilar Dorks")
        btn_gen.clicked.connect(self._compile_dorks)
        btn_copy_d = QPushButton("📋 Copiar Só Dorks")
        btn_copy_d.clicked.connect(self._copy_dorks_only)
        qbtns.addWidget(btn_gen)
        qbtns.addWidget(btn_copy_d)
        qv.addLayout(qbtns)
        dg.addWidget(qbox, 0, 2)
        sub.addTab(tab_dork, "🗡️ Dorking, Motores & Randomização")

        # --- Sub-aba 2: Web Scraping & Pesquisa Acadêmica ---
        tab_scrape = QWidget()
        sg = QGridLayout(tab_scrape)
        sg.setSpacing(8)

        self.list_scraping = self._make_multi_list(sg, 0, "🕸️ Arquitetura de Web Scraping & Coleta")
        for s in SCRAPING_MODULES:
            self.list_scraping.addItem(s)
        self.list_scraping.item(0).setSelected(True)
        self.list_scraping.item(1).setSelected(True)
        self.list_scraping.item(4).setSelected(True)

        self.list_academic = self._make_multi_list(sg, 1, "📚 Protocolo de Pesquisa Acadêmica & Snowballing")
        for a in (
            "Revisão sistemática: quem já resolveu + ferramentas + lacunas reais",
            "Snowballing reverso (referências citadas) e direto (quem citou depois)",
            "Extração de benchmarks, datasets públicos e hiperparâmetros exatos",
            "Triangulação arXiv + Semantic Scholar + GitHub (código reproduzível)",
            "Mapeamento de controvérsias, replicações falhas e limitações metodológicas",
            "Separar consenso consolidado vs. fronteira experimental 2025-2026",
        ):
            self.list_academic.addItem(a)
        self.list_academic.item(0).setSelected(True)
        self.list_academic.item(1).setSelected(True)
        sub.addTab(tab_scrape, "🕸️ Web Scraping & Pesquisa Acadêmica")

        # --- Sub-aba 3: Análise de Imagens & Extração de Nomes ---
        tab_img = QWidget()
        iv = QVBoxLayout(tab_img)
        iv.setSpacing(8)
        iv.addWidget(
            QLabel(
                "👁️ Protocolo Forense de Análise de Imagens & Extração de Nomes "
                "(cole a imagem com Ctrl+V na aba Imagem e selecione as extrações abaixo):"
            )
        )
        self.list_img_forensics = QListWidget()
        self.list_img_forensics.setAlternatingRowColors(True)
        self.list_img_forensics.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for item_txt in IMAGE_FORENSIC_MODULES:
            self.list_img_forensics.addItem(item_txt)
        for i in (0, 1, 2, 4):
            self.list_img_forensics.item(i).setSelected(True)
        iv.addWidget(self.list_img_forensics, 1)
        sub.addTab(tab_img, "👁️ Análise de Imagens & Extração de Nomes")

        root.addWidget(sub, 1)

        # Rodapé: Injeção direta no Articulador
        foot = QHBoxLayout()
        self.chk_append = QCheckBox("➕ Mesclar com seleções atuais dos Knobs")
        self.chk_append.setChecked(True)
        self.status_lbl = QLabel("Selecione operadores/protocolos ou clique em Randomizar.")
        self.status_lbl.setObjectName("launcherMuted")
        btn_inject = QPushButton("☄️ INJETAR PACOTE DESTRUIDOR NO PROMPT")
        btn_inject.setMinimumHeight(38)
        btn_inject.setStyleSheet(
            "QPushButton { background: #BE123C; color: #FFFFFF; font-weight: 800; "
            "border: 1.5px solid #FB7185; border-radius: 7px; padding: 6px 16px; }"
            "QPushButton:hover { background: #E11D48; }"
        )
        btn_inject.clicked.connect(self._inject_full_package)
        foot.addWidget(self.chk_append)
        foot.addWidget(self.status_lbl, 1)
        foot.addWidget(btn_inject)
        root.addLayout(foot)

        self._compile_dorks()

    def _make_multi_list(self, grid: QGridLayout, col: int, title: str) -> QListWidget:
        box = QWidget()
        vl = QVBoxLayout(box)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(4)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: 800;")
        lw = QListWidget()
        lw.setAlternatingRowColors(True)
        lw.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        vl.addWidget(lbl)
        vl.addWidget(lw, 1)
        grid.addWidget(box, 0, col)
        return lw

    def _compile_dorks(self, extra_angles: list[str] | None = None) -> str:
        target = self.target_input.text().strip() or "<ALVO_OU_TEMA>"
        engines = [it.text() for it in self.list_engines.selectedItems()] or ["Google Dorking"]
        exprs = [str(it.data(Qt.ItemDataRole.UserRole)) for it in self.list_dorks.selectedItems()]
        if not exprs:
            exprs = ['filetype:pdf', 'site:arxiv.org OR site:github.com']

        lines: list[str] = [f"# BATERIA OSINT & DORKING — ALVO: {target}", f"# MOTORES: {', '.join(engines)}", ""]
        for idx, ex in enumerate(exprs, 1):
            q = ex.replace("ALVO", target)
            if "ALVO" not in ex:
                q = f'"{target}" {q}'
            lines.append(f"{idx}. {q}")

        if extra_angles:
            lines.append("")
            lines.append("# VETORES RANDOMIZADOS (ANTI-BOLHA):")
            for ang in extra_angles:
                lines.append(f"- {ang}")

        compiled = "\n".join(lines)
        self.dork_output.setPlainText(compiled)
        return compiled

    def _randomize_queries(self) -> None:
        # Randomiza seleção de motores + operadores + 3 ângulos de entropia
        for lw, k_min, k_max in ((self.list_engines, 2, 4), (self.list_dorks, 3, 5)):
            lw.clearSelection()
            n = lw.count()
            picks = self._rng.sample(range(n), min(n, self._rng.randint(k_min, k_max)))
            for i in picks:
                lw.item(i).setSelected(True)
        angles = self._rng.sample(list(RANDOM_ANGLES), 3)
        self._compile_dorks(extra_angles=angles)
        self.status_lbl.setText("🎲 Vetores, motores e ângulos randomizados para máxima cobertura!")

    def _copy_dorks_only(self) -> None:
        txt = self.dork_output.toPlainText().strip()
        if not txt:
            return
        copy_text(txt, qt_fallback=lambda s: QApplication.clipboard().setText(s) if QApplication.clipboard() else None)
        self.status_lbl.setText("✓ Dorks copiados para o clipboard!")

    def _inject_full_package(self) -> None:
        dorks = self._compile_dorks()
        scraping = [it.text() for it in self.list_scraping.selectedItems()]
        academic = [it.text() for it in self.list_academic.selectedItems()]
        forensics = [it.text() for it in self.list_img_forensics.selectedItems()]

        blocks = [self.taxon.system_directive]
        blocks.append("DORKS & MOTORES:\n" + dorks)
        if academic:
            blocks.append("PESQUISA ACADÊMICA: " + "; ".join(academic))
        if scraping:
            blocks.append("WEB SCRAPING: " + "; ".join(scraping))
        if forensics:
            blocks.append("ANÁLISE DE IMAGEM & EXTRAÇÃO DE NOMES: " + "; ".join(forensics))

        self._on_inject_prompt(" | ".join(blocks), self.chk_append.isChecked())
        self.status_lbl.setText("✓ Pacote OSINT / Extração injetado no Articulador!")


class ArchetypeWorkbenchTab(QWidget):
    """Bancada Tática Modular para qualquer Arquétipo (O Analista, Arquiteto do Universo, Máquina de Copiar, Imperatriz, etc.)."""

    def __init__(
        self,
        taxon: TaxonSpec,
        on_inject_prompt: Callable[[str, bool], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.taxon = taxon
        self._on_inject_prompt = on_inject_prompt

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        card = QFrame()
        card.setObjectName("skinBar")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(12, 10, 12, 10)
        cv.setSpacing(4)

        title = QLabel(f"{taxon.icon} {taxon.archetype} — {taxon.species_name}")
        title.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {taxon.accent_color};")
        tax_path = QLabel(f"Taxonomia: {taxon.taxonomy_path()}  |  Espécie: {taxon.binomial}")
        tax_path.setObjectName("launcherMuted")
        tagline = QLabel(taxon.tagline)
        tagline.setWordWrap(True)
        cv.addWidget(title)
        cv.addWidget(tax_path)
        cv.addWidget(tagline)
        root.addWidget(card)

        root.addWidget(QLabel("📋 Checklist Tático da Espécie (clique para ligar/desligar diretivas):"))
        self.checklist = QListWidget()
        self.checklist.setAlternatingRowColors(True)
        self.checklist.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for item_txt in taxon.tactical_checklist:
            self.checklist.addItem(item_txt)
        for i in range(self.checklist.count()):
            self.checklist.item(i).setSelected(True)
        root.addWidget(self.checklist, 1)

        self.directive_box = QPlainTextEdit()
        self.directive_box.setReadOnly(True)
        self.directive_box.setMaximumHeight(110)
        self.directive_box.setPlainText(taxon.system_directive)
        root.addWidget(self.directive_box)

        row = QHBoxLayout()
        self.chk_append = QCheckBox("➕ Mesclar com Knobs & Listas")
        self.chk_append.setChecked(True)
        btn_apply = QPushButton(f"{taxon.icon} APLICAR PROTOCOLO DE {taxon.archetype.upper()}")
        btn_apply.setMinimumHeight(38)
        btn_apply.clicked.connect(self._inject)
        row.addWidget(self.chk_append)
        row.addStretch()
        row.addWidget(btn_apply)
        root.addLayout(row)

    def _inject(self) -> None:
        picked = [it.text() for it in self.checklist.selectedItems()]
        payload = self.taxon.system_directive
        if picked:
            payload += " | PROTOCOLO TÁTICO: " + "; ".join(picked)
        self._on_inject_prompt(payload, self.chk_append.isChecked())
