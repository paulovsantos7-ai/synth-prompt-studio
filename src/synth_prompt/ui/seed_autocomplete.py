"""Engine de Zero-Typing, Autocomplete (MatchContains), Histórico MRU e Compositor 3-Cliques para seed_input."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from PyQt6.QtCore import QEvent, QModelIndex, QObject, Qt, QTimer
from PyQt6.QtGui import (
    QAction,
    QKeySequence,
    QShortcut,
    QStandardItem,
    QStandardItemModel,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

HISTORY_FILE = Path.home() / ".config" / "synth-prompt" / "seed_history.json"
MAX_HISTORY = 30

# ============================================================================
# EIXOS ESTRUTURADORES PRONTOS (42 problemas-base em 7 categorias)
# ============================================================================
PROBLEM_AXES: dict[str, list[tuple[str, str]]] = {
    "🐞 Debug & Correção": [
        ("Corrigir bug com causa raiz + diff mínimo", "Corrigir bug identificando a causa raiz comprovada, aplicando o menor diff seguro e teste de regressão."),
        ("Investigar erro intermitente / race condition", "Diagnosticar falha intermitente ou condição de corrida, isolar o gatilho determinístico e propor correção segura."),
        ("Resolver crash / exceção a partir de traceback", "Analisar o erro/traceback fornecido, apontar a linha exata da falha e entregar a correção testável."),
        ("Corrigir regressão após última atualização", "Identificar o que quebrou após a mudança recente, restaurar o comportamento esperado e blindar contra nova regressão."),
        ("Resolver conflito de dependências / ambiente Python", "Diagnosticar conflito de pacotes, venv ou build (PyInstaller/pip) e entregar comandos exatos de correção."),
        ("Corrigir vazamento de memória / travamento de UI", "Investigar leak de memória, bloqueio de thread principal ou congelamento de interface e corrigir sem degradar fluidez."),
    ],
    "🏗️ Arquitetura & Feature": [
        ("Implementar nova funcionalidade ponta a ponta", "Projetar e implementar nova funcionalidade com arquitetura limpa, tratamento de bordas e integração mínima no código atual."),
        ("Refatorar código legado sem quebrar comportamento", "Refatorar módulo complexo reduzindo acoplamento e dívida técnica preservando 100% do contrato atual."),
        ("Integrar API externa / webhook com resiliência", "Integrar API externa com validação de schema, timeout, retry com backoff e fallback em caso de indisponibilidade."),
        ("Modelar banco de dados / schema SQLite-SQL", "Desenhar schema relacional, índices, migrações seguras e consultas otimizadas para o domínio descrito."),
        ("Criar sistema de plugins / extensões modular", "Projetar arquitetura modular extensível com contratos explícitos, carregamento seguro e isolamento de falhas."),
        ("Definir MVP enxuto para validar em 48h", "Cortar escopo ao núcleo essencial e definir especificação mínima entregável para validação rápida."),
    ],
    "🎨 UI / UX & Design": [
        ("Eliminar fricção e digitação excessiva na interface", "Redesenhar o fluxo da interface para reduzir cliques, eliminar digitação repetitiva e acelerar ações frequentes."),
        ("Criar componente/tela seguindo diretrizes de design", "Projetar interface com hierarquia visual clara, contraste WCAG AA, estados completos (hover/focus/erro/vazio) e layout limpo."),
        ("Auditar usabilidade e corrigir gargalos cognitivos", "Auditar a tela atual apontando sobrecarga visual, rótulos ambíguos e estados não tratados, com correção objetiva."),
        ("Criar sistema de temas / skins consistentes (QSS/CSS)", "Estruturar tokens visuais (cor, espaçamento, tipografia, bordas) garantindo contraste e consistência entre temas."),
        ("Melhorar responsividade e ergonomia desktop/mobile", "Ajustar layout, atalhos de teclado e adaptação de janelas para uso contínuo sem fadiga."),
        ("Eliminar visual genérico / clichês de UI", "Substituir estética genérica por direção visual intencional, sóbria, funcional e com alta legibilidade."),
    ],
    "⚡ Performance & Escala": [
        ("Encontrar e eliminar gargalo de latência/CPU", "Perfilar o fluxo crítico, localizar o principal gargalo de CPU/I/O e otimizar com ganho mensurável."),
        ("Otimizar consulta SQL e índices lentos", "Analisar plano de execução, eliminar full table scans/N+1 e propor índices e reescrita da query."),
        ("Reduzir consumo de RAM e tempo de boot do app", "Otimizar carregamento inicial (lazy loading), reduzir memória residente e eliminar trabalho em idle."),
        ("Preparar sistema para carga 10x / 100x", "Simular crescimento de 10x/100x, apontar o que quebra primeiro e priorizar mudanças estruturais vs. prematuras."),
        ("Implementar cache seguro sem dados obsoletos", "Desenhar estratégia de cache com invalidação clara, limites de memória e fallback consistente."),
        ("Reduzir custo de infraestrutura ou chamadas de LLM", "Identificar desperdício de tokens, chamadas redundantes ou recursos ociosos e cortar custo preservando qualidade."),
    ],
    "🛡️ Segurança & Confiabilidade": [
        ("Auditoria de segurança (STRIDE + superfície de ataque)", "Auditar o sistema contra vulnerabilidades reais (injeção, vazamento, privilégio, DoS) e entregar mitigações exatas."),
        ("Blindar escrita de arquivos e persistência atômica", "Garantir escrita atômica (tempfile + fsync + replace), permissões restritas, backup SHA-256 e rollback seguro."),
        ("Revisar manipulação de segredos, tokens e clipboard", "Auditar exposição de credenciais, variáveis de ambiente, logs e área de transferência aplicando fail-closed."),
        ("Criar estratégia de testes automatizados (pytest)", "Escrever suíte pytest determinística cobrindo caminho feliz, bordas críticas, falhas de I/O e regressões."),
        ("Montar plano de contingência, backup e rollback", "Definir procedimento verificável de backup, restauração e rollback rápido em caso de incidente."),
        ("Revisar permissões e hardening em Linux", "Auditar permissões de arquivos, serviços systemd, scripts e superfície local em Linux Mint/Debian."),
    ],
    "🔬 Pesquisa & Decisão": [
        ("Estado da arte: quem resolveu, ferramentas e lacunas (Lista)", "Quem já resolveu este problema, com quais ferramentas, e o que ainda permanece genuinamente sem solução? Retorne em formato de lista estruturada."),
        ("Comparar ferramentas / bibliotecas sem camuflagem", "Comparar alternativas reais em matriz de trade-offs (ganho, custo oculto, lock-in, manutenção) com regra objetiva de escolha."),
        ("Premortem: por que esta solução pode fracassar", "Assumir que o projeto fracassou em 12 meses, listar as causas mais silenciosas e o sinal precoce de cada risco."),
        ("Validar viabilidade técnica antes de construir", "Extrair premissas críticas, verificar limitações reais e desenhar teste barato de validação em <48h."),
        ("Reconstruir solução por primeiros princípios", "Descartar convenções herdadas, quebrar o problema em restrições fundamentais e propor arquitetura do zero."),
        ("Definir Anti-Roadmap (o que NÃO fazer agora)", "Delimitar explicitamente o que cortar ou adiar nesta fase para concentrar esforço no gargalo principal."),
    ],
    "⚙️ Automação & Linux/DevOps": [
        ("Criar script Bash seguro (strict mode + dry-run)", "Escrever script Bash idempotente com set -euo pipefail, validação de pré-condições, --dry-run e mensagens claras."),
        ("Criar patch Python atômico com rollback", "Gerar script Python aplicador de patch com verificação de âncoras, backup SHA-256, py_compile e rollback."),
        ("Empacotar e distribuir app Desktop Linux (PyInstaller/.desktop)", "Ajustar build PyInstaller, ícones, atalho .desktop e verificação pós-build no Linux Mint / Cinnamon."),
        ("Criar runbook de diagnóstico passo a passo", "Construir árvore determinística de diagnóstico: sintoma -> comando de checagem -> causa raiz -> correção."),
        ("Automatizar tarefa repetitiva local via CLI", "Criar utilitário CLI enxuto com argparse, saída limpa, códigos de retorno corretos e zero dependências extras."),
        ("Configurar CI/lint/typecheck minimalista", "Configurar pipeline enxuto de validação automática (ruff/pytest/compile) sem burocracia desnecessária."),
    ],
}

# ============================================================================
# COMPOSITOR 0-DIGITAÇÃO (3 CLIQUES = PROBLEMA COMPLETO)
# ============================================================================
BUILDER_ACTIONS: list[str] = [
    "Corrigir bug em",
    "Auditar e blindar",
    "Projetar do zero",
    "Refatorar sem regressão",
    "Otimizar performance de",
    "Redesenhar UX/UI de",
    "Pesquisar estado da arte e lacunas sobre",
    "Comparar alternativas e trade-offs para",
    "Automatizar via script seguro",
    "Criar testes pytest críticos para",
    "Diagnosticar causa raiz em",
    "Cortar complexidade e simplificar",
]

BUILDER_TARGETS: list[str] = [
    "interface PyQt6 / fluxo de interação",
    "sistema de prompts / microseeds",
    "pipeline de build Linux / PyInstaller",
    "persistência local / SQLite / arquivos",
    "clipboard / atalhos de teclado",
    "API / integração externa",
    "script Bash / automação de sistema",
    "arquitetura de módulos Python",
    "segurança, permissões e segredos",
    "sistema de design / temas QSS-CSS",
    "gargalo de memória / CPU / latência",
    "contexto colado do clipboard",
]

BUILDER_CONSTRAINTS: list[str] = [
    "com diff mínimo, causa raiz comprovada e zero over-engineering.",
    "em formato de lista estruturada e objetiva.",
    "seguindo diretrizes de design, contraste WCAG AA e zero digitação desnecessária.",
    "com patch Python atômico (backup SHA-256, py_compile e rollback).",
    "cobrindo edge cases, falhas de I/O e fallback seguro.",
    "entregando apenas artefato pronto para uso, sem rodeios.",
    "com critérios de aceite binários (Pass/Fail) e comandos de teste.",
    "identificando o que já existe, ferramentas usadas e o que segue sem solução.",
    "com foco em latência mínima e consumo ultraleve de recursos.",
    "com veredito direto na primeira linha (BLUF).",
]


def _load_history() -> list[str]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(x).strip() for x in data if isinstance(x, str) and x.strip()][:MAX_HISTORY]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _save_history(items: list[str]) -> None:
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(items[:MAX_HISTORY], ensure_ascii=False, indent=2) + "\n"
        fd, tmp = tempfile.mkstemp(prefix=".seed_hist.", dir=str(HISTORY_FILE.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, HISTORY_FILE)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    except OSError:
        pass


class ZeroTypingBuilderDialog(QDialog):
    """Compositor de problema em 3 cliques (Ação + Alvo + Critério), zero digitação."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("🧩 Compositor 0-Digitação — Monte o Problema em 3 Cliques")
        self.resize(860, 440)
        self._result_text = ""

        root = QVBoxLayout(self)

        hint = QLabel("Clique em 1 item por coluna (ou duplo clique para aplicar direto). Sem precisar digitar:")
        hint.setStyleSheet("font-weight: 700;")
        root.addWidget(hint)

        cols = QHBoxLayout()
        cols.setSpacing(10)

        self.list_action = self._make_col(cols, "1. Ação / Objetivo", BUILDER_ACTIONS)
        self.list_target = self._make_col(cols, "2. Alvo / Domínio", BUILDER_TARGETS)
        self.list_constraint = self._make_col(cols, "3. Critério / Saída", BUILDER_CONSTRAINTS)
        root.addLayout(cols, 1)

        self.preview_lbl = QLabel("")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setStyleSheet(
            "padding: 8px; border: 1px solid #38bdf8; border-radius: 5px; font-weight: 600;"
        )
        root.addWidget(self.preview_lbl)

        bot = QHBoxLayout()
        btn_clip = QPushButton("📋 Mesclar Clipboard no Alvo")
        btn_clip.clicked.connect(self._use_clipboard_target)
        bot.addWidget(btn_clip)
        bot.addStretch()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        bot.addWidget(buttons)
        root.addLayout(bot)

        self.list_action.setCurrentRow(0)
        self.list_target.setCurrentRow(0)
        self.list_constraint.setCurrentRow(0)
        self._rebuild_preview()

    def _make_col(self, parent_layout: QHBoxLayout, title: str, items: list[str]) -> QListWidget:
        box = QVBoxLayout()
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: 700;")
        lw = QListWidget()
        lw.addItems(items)
        lw.currentTextChanged.connect(lambda _t: self._rebuild_preview())
        lw.itemDoubleClicked.connect(lambda _it: self.accept())
        box.addWidget(lbl)
        box.addWidget(lw, 1)
        parent_layout.addLayout(box, 1)
        return lw

    def _use_clipboard_target(self) -> None:
        cb = QApplication.clipboard()
        if cb is None:
            return
        raw = " ".join(cb.text().split())
        if not raw:
            return
        snippet = raw[:180] + ("…" if len(raw) > 180 else "")
        item_text = f"este contexto: {snippet}"
        self.list_target.insertItem(0, item_text)
        self.list_target.setCurrentRow(0)
        self._rebuild_preview()

    def _rebuild_preview(self) -> None:
        a = self.list_action.currentItem().text() if self.list_action.currentItem() else ""
        t = self.list_target.currentItem().text() if self.list_target.currentItem() else ""
        c = self.list_constraint.currentItem().text() if self.list_constraint.currentItem() else ""
        self._result_text = f"{a} {t}, {c}".strip()
        self.preview_lbl.setText(f"Prévia: {self._result_text}")

    def composed_text(self) -> str:
        return self._result_text


class SeedZeroTypingController(QObject):
    """Acopla QCompleter (MatchContains), menu categorizado, compositor 3-cliques e clipboard ao seed_input."""

    def __init__(self, studio: QWidget, seed_input: QLineEdit) -> None:
        super().__init__(seed_input)
        self.studio = studio
        self.seed_input = seed_input
        self._history: list[str] = _load_history()

        self.seed_input.setPlaceholderText(
            "Clique (ou ↓ / Ctrl+Space) para escolher sem digitar • ou filtre com 2 letras • Ctrl+K compositor"
        )

        # 1. QCompleter com filtro por substring (MatchContains)
        self.model = QStandardItemModel(self)
        self.completer = QCompleter(self.model, self.seed_input)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setCompletionRole(Qt.ItemDataRole.DisplayRole)
        self.completer.setMaxVisibleItems(14)
        self.completer.popup().setMinimumWidth(680)
        self.completer.activated[QModelIndex].connect(self._on_completer_selected)
        self.seed_input.setCompleter(self.completer)

        # 2. Ações clicáveis embutidas dentro do próprio campo (zero digitação)
        act_menu = QAction("▾", self.seed_input)
        act_menu.setToolTip("Escolher eixo de problema pronto ou histórico (0 digitação)")
        act_menu.triggered.connect(self.open_category_menu)
        self.seed_input.addAction(act_menu, QLineEdit.ActionPosition.TrailingPosition)

        act_builder = QAction("🧩", self.seed_input)
        act_builder.setToolTip("Compositor 0-Digitação em 3 cliques (Ctrl+K)")
        act_builder.triggered.connect(self.open_builder_dialog)
        self.seed_input.addAction(act_builder, QLineEdit.ActionPosition.TrailingPosition)

        act_clip = QAction("📋", self.seed_input)
        act_clip.setToolTip("Usar texto do clipboard direto como problema")
        act_clip.triggered.connect(self.use_clipboard_as_seed)
        self.seed_input.addAction(act_clip, QLineEdit.ActionPosition.TrailingPosition)

        # 3. Atalhos de teclado rápidos
        sc_pop = QShortcut(QKeySequence("Ctrl+Space"), self.seed_input)
        sc_pop.activated.connect(self.open_autocomplete_popup)
        sc_bld = QShortcut(QKeySequence("Ctrl+K"), studio)
        sc_bld.activated.connect(self.open_builder_dialog)

        # 4. EventFilter: clicar no campo vazio ou apertar ↓ abre a lista imediatamente
        self.seed_input.installEventFilter(self)
        self.seed_input.returnPressed.connect(self._record_current_text)
        if hasattr(self.studio, "btn_copy"):
            self.studio.btn_copy.clicked.connect(self._record_current_text)

        self._rebuild_model()

    def eventFilter(self, watched, event) -> bool:
        if watched is self.seed_input:
            if event.type() == QEvent.Type.MouseButtonPress:
                if not self.seed_input.text().strip():
                    QTimer.singleShot(0, self.open_autocomplete_popup)
            elif event.type() == QEvent.Type.KeyPress:
                if event.key() == Qt.Key.Key_Down and not self.completer.popup().isVisible():
                    self.open_autocomplete_popup()
                    return True
        return super().eventFilter(watched, event)

    def _rebuild_model(self) -> None:
        self.model.clear()
        seen: set[str] = set()

        # Recentes primeiro (MRU)
        for text in self._history:
            if text in seen:
                continue
            seen.add(text)
            short = text if len(text) <= 95 else text[:92] + "…"
            item = QStandardItem(f"[🕒 Recente] {short}")
            item.setData(text, Qt.ItemDataRole.UserRole)
            self.model.appendRow(item)

        # Eixos de problema categorizados
        for cat, entries in PROBLEM_AXES.items():
            for short_label, full_text in entries:
                if full_text in seen:
                    continue
                seen.add(full_text)
                item = QStandardItem(f"[{cat}] {short_label}")
                item.setData(full_text, Qt.ItemDataRole.UserRole)
                item.setToolTip(full_text)
                self.model.appendRow(item)

        # Indexa também as microseeds ampliadas (se disponíveis)
        try:
            from synth_prompt.core.microseeds_catalog import MICROSEEDS

            for seed in MICROSEEDS:
                if seed.requires_design_list or seed.prompt in seen:
                    continue
                seen.add(seed.prompt)
                item = QStandardItem(f"[🌱 {seed.category}] {seed.label}")
                item.setData(seed.prompt, Qt.ItemDataRole.UserRole)
                item.setToolTip(seed.prompt)
                self.model.appendRow(item)
        except Exception:
            pass

    def open_autocomplete_popup(self) -> None:
        self.seed_input.setFocus()
        prefix = self.seed_input.text().strip()
        self.completer.setCompletionPrefix(prefix)
        self.completer.complete()

    def _on_completer_selected(self, index: QModelIndex) -> None:
        clean = index.data(Qt.ItemDataRole.UserRole) or index.data(Qt.ItemDataRole.DisplayRole)
        if clean:
            QTimer.singleShot(0, lambda t=str(clean): self._apply_seed(t))

    def open_category_menu(self) -> None:
        menu = QMenu(self.seed_input)

        act_bld = menu.addAction("🧩 Montar em 3 Cliques (Compositor 0-Digitação)  [Ctrl+K]")
        act_bld.triggered.connect(self.open_builder_dialog)
        act_clip = menu.addAction("📋 Puxar Clipboard como Problema")
        act_clip.triggered.connect(self.use_clipboard_as_seed)
        menu.addSeparator()

        if self._history:
            rec_menu = menu.addMenu(f"🕒 Recentes ({len(self._history)})")
            for h in self._history[:12]:
                lbl = h if len(h) <= 72 else h[:69] + "…"
                a = rec_menu.addAction(lbl)
                a.triggered.connect(lambda _=False, t=h: self._apply_seed(t))
            menu.addSeparator()

        for cat, entries in PROBLEM_AXES.items():
            sub = menu.addMenu(cat)
            for short_label, full_text in entries:
                a = sub.addAction(short_label)
                a.setToolTip(full_text)
                a.triggered.connect(lambda _=False, t=full_text: self._apply_seed(t))

        pos = self.seed_input.mapToGlobal(self.seed_input.rect().bottomLeft())
        menu.exec(pos)

    def open_builder_dialog(self) -> None:
        dlg = ZeroTypingBuilderDialog(parent=self.studio)
        if dlg.exec():
            text = dlg.composed_text()
            if text:
                self._apply_seed(text)

    def use_clipboard_as_seed(self) -> None:
        cb = QApplication.clipboard()
        if cb is None:
            return
        raw = " ".join(cb.text().split())
        if not raw:
            if hasattr(self.studio, "status_lbl"):
                self.studio.status_lbl.setText("Clipboard vazio (sem texto para usar como problema).")
            return
        snippet = raw[:420] + ("…" if len(raw) > 420 else "")
        self._apply_seed(f"Analisar e resolver este contexto: {snippet}")

    def _apply_seed(self, text: str) -> None:
        clean = text.strip()
        if not clean:
            return
        self.seed_input.setText(clean)
        self.seed_input.setCursorPosition(len(clean))
        self._record_text(clean)
        if hasattr(self.studio, "recompile_prompt"):
            auto = False
            if hasattr(self.studio, "auto_copy_chk"):
                auto = bool(self.studio.auto_copy_chk.isChecked())
            self.studio.recompile_prompt(auto_copy=auto)

    def _record_current_text(self) -> None:
        self._record_text(self.seed_input.text())

    def _record_text(self, text: str) -> None:
        clean = text.strip()
        if len(clean) < 6:
            return
        updated = [clean] + [x for x in self._history if x != clean]
        self._history = updated[:MAX_HISTORY]
        _save_history(self._history)
        self._rebuild_model()


def attach_zero_typing_seed(studio: QWidget) -> SeedZeroTypingController | None:
    """Conecta o controlador de autocomplete/zero-digitação ao seed_input do SynthPromptWindow."""
    seed_input = getattr(studio, "seed_input", None)
    if not isinstance(seed_input, QLineEdit):
        return None
    existing = getattr(studio, "_seed_zero_typing", None)
    if isinstance(existing, SeedZeroTypingController):
        return existing
    ctrl = SeedZeroTypingController(studio=studio, seed_input=seed_input)
    setattr(studio, "_seed_zero_typing", ctrl)
    return ctrl
