"""Aba especial: Linguagens com Ícones, Seleção de Frameworks e Cola Comandos (Linux / Windows / macOS)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from synth_prompt.system.clipboard import copy_text

CUSTOM_COMMANDS_FILE = Path.home() / ".config" / "synth-prompt" / "custom_commands.json"


@dataclass(frozen=True)
class LanguageSpec:
    id: str
    name: str
    badge: str
    bg: str
    fg: str
    frameworks: tuple[str, ...]


@dataclass(frozen=True)
class CommandSnippet:
    lang: str  # id da linguagem ou "geral"
    category: str
    title: str
    linux: str
    windows: str
    macos: str

    def for_os(self, os_key: str) -> str:
        if os_key == "windows":
            return self.windows
        if os_key == "macos":
            return self.macos
        return self.linux


LANGUAGES: tuple[LanguageSpec, ...] = (
    LanguageSpec(
        "python", "Python", "PY", "#3776AB", "#FFD43B",
        ("PyQt6", "PySide6", "FastAPI", "Django", "Flask", "Pytest", "PyInstaller", "Pydantic", "SQLAlchemy", "Pandas/Polars", "uv", "Ruff"),
    ),
    LanguageSpec(
        "javascript", "JavaScript", "JS", "#F7DF1E", "#111827",
        ("React", "Next.js", "Vite", "Vue 3", "Svelte", "Node.js", "Express", "Electron", "Tailwind CSS", "Playwright", "Vitest"),
    ),
    LanguageSpec(
        "typescript", "TypeScript", "TS", "#3178C6", "#FFFFFF",
        ("Next.js", "React", "NestJS", "Vite", "Astro", "tRPC", "Prisma", "Zod", "Tailwind CSS", "Playwright", "Bun"),
    ),
    LanguageSpec(
        "rust", "Rust", "RS", "#CE422B", "#FFFFFF",
        ("Tokio", "Axum", "Actix-Web", "Tauri", "Serde", "Clap", "SQLx", "Bevy"),
    ),
    LanguageSpec(
        "go", "Go", "GO", "#00ADD8", "#FFFFFF",
        ("Gin", "Fiber", "Echo", "Chi", "GORM", "Cobra", "Wails"),
    ),
    LanguageSpec(
        "bash", "Bash / Shell", "SH", "#2E7D32", "#E8F5E9",
        ("Strict Bash", "Systemd", "Cron", "Tmux", "SSH", "Awk/Sed", "Rsync", "Git CLI"),
    ),
    LanguageSpec(
        "cpp", "C / C++", "C++", "#00599C", "#FFFFFF",
        ("CMake", "Meson", "Qt 6", "SDL2", "Boost", "GDB/Valgrind", "Catch2"),
    ),
    LanguageSpec(
        "java", "Java", "JV", "#EA2D2E", "#FFFFFF",
        ("Spring Boot", "Quarkus", "Maven", "Gradle", "JUnit 5", "Hibernate"),
    ),
    LanguageSpec(
        "csharp", "C# / .NET", "C#", "#512BD4", "#FFFFFF",
        ("ASP.NET Core", "Entity Framework", "Blazor", "MAUI", "Avalonia", "xUnit"),
    ),
    LanguageSpec(
        "php", "PHP", "PHP", "#777BB4", "#FFFFFF",
        ("Laravel", "Symfony", "Livewire", "Composer", "PHPUnit", "Filament"),
    ),
    LanguageSpec(
        "sql", "SQL / DB", "SQL", "#D97706", "#FFFFFF",
        ("SQLite", "PostgreSQL", "MySQL", "Redis", "DuckDB", "Alembic"),
    ),
    LanguageSpec(
        "docker", "Docker / Ops", "DK", "#2496ED", "#FFFFFF",
        ("Docker Compose", "Podman", "Nginx", "GitHub Actions", "Kubernetes", "Terraform"),
    ),
)

LANGUAGES_BY_ID: dict[str, LanguageSpec] = {lang.id: lang for lang in LANGUAGES}


BUILTIN_COMMANDS: tuple[CommandSnippet, ...] = (
    # --- Python / Venv / Build ---
    CommandSnippet(
        "python", "Venv", "Criar ambiente virtual (.venv)",
        linux="python3 -m venv .venv",
        windows=r"py -m venv .venv",
        macos="python3 -m venv .venv",
    ),
    CommandSnippet(
        "python", "Venv", "Ativar ambiente virtual (.venv)",
        linux="source .venv/bin/activate",
        windows=r".\.venv\Scripts\Activate.ps1",
        macos="source .venv/bin/activate",
    ),
    CommandSnippet(
        "python", "Venv", "Ativar venv (CMD clássico / fallback)",
        linux="source .venv/bin/activate",
        windows=r".venv\Scripts\activate.bat",
        macos="source .venv/bin/activate",
    ),
    CommandSnippet(
        "python", "Venv", "Criar + ativar venv rápido com uv",
        linux="uv venv && source .venv/bin/activate",
        windows=r"uv venv; .\.venv\Scripts\Activate.ps1",
        macos="uv venv && source .venv/bin/activate",
    ),
    CommandSnippet(
        "python", "Venv", "Desativar ambiente virtual",
        linux="deactivate",
        windows="deactivate",
        macos="deactivate",
    ),
    CommandSnippet(
        "python", "Deps", "Instalar requirements.txt + atualizar pip",
        linux=".venv/bin/pip install -U pip && .venv/bin/pip install -r requirements.txt",
        windows=r".\.venv\Scripts\python.exe -m pip install -U pip; .\.venv\Scripts\pip.exe install -r requirements.txt",
        macos=".venv/bin/pip install -U pip && .venv/bin/pip install -r requirements.txt",
    ),
    CommandSnippet(
        "python", "Deps", "Exportar dependências (freeze)",
        linux=".venv/bin/pip freeze > requirements.txt",
        windows=r".\.venv\Scripts\pip.exe freeze > requirements.txt",
        macos=".venv/bin/pip freeze > requirements.txt",
    ),
    CommandSnippet(
        "python", "Run", "Rodar synth-prompt em modo dev (src-layout)",
        linux="PYTHONPATH=src .venv/bin/python -m synth_prompt",
        windows=r'$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m synth_prompt',
        macos="PYTHONPATH=src .venv/bin/python -m synth_prompt",
    ),
    CommandSnippet(
        "python", "Build", "Recompilar executável PyInstaller limpo (.spec)",
        linux=".venv/bin/pyinstaller --clean --noconfirm synth-prompt.spec",
        windows=r".\.venv\Scripts\pyinstaller.exe --clean --noconfirm synth-prompt.spec",
        macos=".venv/bin/pyinstaller --clean --noconfirm synth-prompt.spec",
    ),
    CommandSnippet(
        "python", "Testes", "Rodar Pytest detalhado (falha curta)",
        linux="PYTHONPATH=src .venv/bin/pytest -v --tb=short",
        windows=r'$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe -v --tb=short',
        macos="PYTHONPATH=src .venv/bin/pytest -v --tb=short",
    ),
    CommandSnippet(
        "python", "Qualidade", "Validar sintaxe de todo src/ (compileall)",
        linux=".venv/bin/python -m compileall -q src/",
        windows=r".\.venv\Scripts\python.exe -m compileall -q src/",
        macos=".venv/bin/python -m compileall -q src/",
    ),
    CommandSnippet(
        "python", "Web", "Levantar servidor FastAPI / Uvicorn reload",
        linux=".venv/bin/uvicorn main:app --reload --port 8000",
        windows=r".\.venv\Scripts\uvicorn.exe main:app --reload --port 8000",
        macos=".venv/bin/uvicorn main:app --reload --port 8000",
    ),
    # --- JS / TS ---
    CommandSnippet(
        "javascript", "Deps", "Instalar dependências (npm ci limpo)",
        linux="npm ci",
        windows="npm ci",
        macos="npm ci",
    ),
    CommandSnippet(
        "javascript", "Dev", "Levantar servidor dev (Vite / Next)",
        linux="npm run dev",
        windows="npm run dev",
        macos="npm run dev",
    ),
    CommandSnippet(
        "javascript", "Limpeza", "Apagar node_modules e reinstalar",
        linux="rm -rf node_modules package-lock.json && npm install",
        windows="Remove-Item -Recurse -Force node_modules, package-lock.json; npm install",
        macos="rm -rf node_modules package-lock.json && npm install",
    ),
    CommandSnippet(
        "typescript", "Check", "Checar tipos TypeScript sem emitir build",
        linux="npx tsc --noEmit",
        windows="npx tsc --noEmit",
        macos="npx tsc --noEmit",
    ),
    # --- Rust ---
    CommandSnippet(
        "rust", "Build", "Compilar release otimizado + Clippy",
        linux="cargo clippy --all-targets && cargo build --release",
        windows="cargo clippy --all-targets; cargo build --release",
        macos="cargo clippy --all-targets && cargo build --release",
    ),
    # --- Go ---
    CommandSnippet(
        "go", "Testes", "Rodar testes com detector de race condition",
        linux="go test -v -race ./...",
        windows="go test -v -race ./...",
        macos="go test -v -race ./...",
    ),
    # --- Bash / Sistema / Linux Mint ---
    CommandSnippet(
        "bash", "Rede", "Descobrir qual processo ocupa a porta 8000",
        linux="ss -tulpn | grep :8000",
        windows="netstat -ano | findstr :8000",
        macos="lsof -i :8000",
    ),
    CommandSnippet(
        "bash", "Rede", "Encerrar processo na porta 8000",
        linux="fuser -k 8000/tcp",
        windows="Stop-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess -Force",
        macos="lsof -ti :8000 | xargs kill -9",
    ),
    CommandSnippet(
        "bash", "Permissões", "Tornar script executável / liberar execução",
        linux="chmod +x script.sh && ./script.sh",
        windows="Set-ExecutionPolicy -Scope CurrentUser RemoteSigned",
        macos="chmod +x script.sh && ./script.sh",
    ),
    CommandSnippet(
        "bash", "Desktop", "Atualizar menu de apps e copiar atalho p/ Desktop",
        linux='update-desktop-database ~/.local/share/applications && cp ~/.local/share/applications/synth-prompt.desktop "$(xdg-user-dir DESKTOP)/" && chmod +x "$(xdg-user-dir DESKTOP)/synth-prompt.desktop"',
        windows=r'$d=[Environment]::GetFolderPath("Desktop"); Write-Host "Desktop: $d"',
        macos="ls -la ~/Desktop",
    ),
    CommandSnippet(
        "bash", "Busca", "Buscar texto recursivamente em src/",
        linux='grep -rn "TERMO" src/',
        windows='Select-String -Path src\\* -Pattern "TERMO" -Recurse',
        macos='grep -rn "TERMO" src/',
    ),
    CommandSnippet(
        "bash", "Sistema", "Ver uso de memória RAM e disco",
        linux="free -h && df -h .",
        windows="Get-PSDrive -PSProvider FileSystem",
        macos="vm_stat && df -h .",
    ),
    # --- Git (geral) ---
    CommandSnippet(
        "geral", "Git", "Status curto + branch atual",
        linux="git status -sb",
        windows="git status -sb",
        macos="git status -sb",
    ),
    CommandSnippet(
        "geral", "Git", "Desfazer último commit mantendo alterações",
        linux="git reset --soft HEAD~1",
        windows="git reset --soft HEAD~1",
        macos="git reset --soft HEAD~1",
    ),
    CommandSnippet(
        "geral", "Git", "Testar e aplicar arquivo .patch com segurança",
        linux="git apply --check mudanca.patch && git apply mudanca.patch",
        windows="git apply --check mudanca.patch; if ($?) { git apply mudanca.patch }",
        macos="git apply --check mudanca.patch && git apply mudanca.patch",
    ),
    CommandSnippet(
        "geral", "Git", "Guardar trabalho temporário (stash) / restaurar",
        linux="git stash push -u -m 'wip'  # restaurar: git stash pop",
        windows="git stash push -u -m 'wip'  # restaurar: git stash pop",
        macos="git stash push -u -m 'wip'  # restaurar: git stash pop",
    ),
    # --- C/C++, Java, C#, PHP, SQL, Docker ---
    CommandSnippet(
        "cpp", "Build", "Configurar e compilar com CMake",
        linux="cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j$(nproc)",
        windows="cmake -B build; cmake --build build --config Release",
        macos="cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j$(sysctl -n hw.ncpu)",
    ),
    CommandSnippet(
        "java", "Dev", "Subir Spring Boot via Maven Wrapper",
        linux="./mvnw spring-boot:run",
        windows=r".\mvnw.cmd spring-boot:run",
        macos="./mvnw spring-boot:run",
    ),
    CommandSnippet(
        "csharp", "Dev", "Rodar projeto .NET com hot reload",
        linux="dotnet watch run",
        windows="dotnet watch run",
        macos="dotnet watch run",
    ),
    CommandSnippet(
        "php", "Dev", "Subir servidor local Laravel",
        linux="php artisan serve --port=8000",
        windows="php artisan serve --port=8000",
        macos="php artisan serve --port=8000",
    ),
    CommandSnippet(
        "sql", "SQLite", "Listar tabelas e schema de um banco SQLite",
        linux='sqlite3 banco.db ".tables" ".schema"',
        windows='sqlite3 banco.db ".tables" ".schema"',
        macos='sqlite3 banco.db ".tables" ".schema"',
    ),
    CommandSnippet(
        "docker", "Compose", "Subir containers reconstruindo imagens",
        linux="docker compose up -d --build",
        windows="docker compose up -d --build",
        macos="docker compose up -d --build",
    ),
    CommandSnippet(
        "docker", "Logs", "Acompanhar logs em tempo real (últimas 100 linhas)",
        linux="docker compose logs -f --tail=100",
        windows="docker compose logs -f --tail=100",
        macos="docker compose logs -f --tail=100",
    ),
)


def detect_default_os() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def make_language_icon(badge: str, bg_hex: str, fg_hex: str, size: int = 28) -> QIcon:
    """Desenha um ícone vetorial nítido em memória (100% offline e compatível com PyInstaller)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QColor(bg_hex))
    painter.setPen(QPen(QColor("#0F172A"), 1.2))
    painter.drawRoundedRect(1, 1, size - 2, size - 2, 6, 6)

    font = QFont("DejaVu Sans", 8 if len(badge) >= 3 else 9)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(fg_hex))
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, badge)
    painter.end()
    return QIcon(pix)


def _load_custom_commands() -> list[CommandSnippet]:
    if not CUSTOM_COMMANDS_FILE.exists():
        return []
    try:
        raw = json.loads(CUSTOM_COMMANDS_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        result: list[CommandSnippet] = []
        for item in raw:
            if isinstance(item, dict) and item.get("title"):
                result.append(
                    CommandSnippet(
                        lang=str(item.get("lang", "geral")),
                        category=str(item.get("category", "Custom")),
                        title=str(item.get("title", "")),
                        linux=str(item.get("linux", "")),
                        windows=str(item.get("windows", item.get("linux", ""))),
                        macos=str(item.get("macos", item.get("linux", ""))),
                    )
                )
        return result
    except (OSError, json.JSONDecodeError):
        return []


def _save_custom_commands(items: list[CommandSnippet]) -> None:
    CUSTOM_COMMANDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = [
        {
            "lang": c.lang,
            "category": c.category,
            "title": c.title,
            "linux": c.linux,
            "windows": c.windows,
            "macos": c.macos,
        }
        for c in items
    ]
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".custom_cmds.", dir=str(CUSTOM_COMMANDS_FILE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, CUSTOM_COMMANDS_FILE)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class AddCommandDialog(QDialog):
    """Modal para salvar comandos próprios na Cola Comandos (Linux/Windows/macOS)."""

    def __init__(self, active_lang: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("➕ Novo Comando na Cola Comandos")
        self.resize(560, 260)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("Geral / Todos", "geral")
        for lang in LANGUAGES:
            self.lang_combo.addItem(lang.name, lang.id)
        idx = self.lang_combo.findData(active_lang)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)

        self.cat_edit = QLineEdit("Custom")
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Ex.: Rodar script de build + atalho")
        self.linux_edit = QLineEdit()
        self.linux_edit.setPlaceholderText("Comando Linux (obrigatório)")
        self.win_edit = QLineEdit()
        self.win_edit.setPlaceholderText("Comando Windows (se vazio, usa o de Linux)")
        self.mac_edit = QLineEdit()
        self.mac_edit.setPlaceholderText("Comando macOS (se vazio, usa o de Linux)")

        form.addRow("Linguagem:", self.lang_combo)
        form.addRow("Categoria:", self.cat_edit)
        form.addRow("Descrição:", self.title_edit)
        form.addRow("🐧 Linux:", self.linux_edit)
        form.addRow("🪟 Windows:", self.win_edit)
        form.addRow("🍎 macOS:", self.mac_edit)
        layout.addLayout(form)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def build_snippet(self) -> CommandSnippet | None:
        title = self.title_edit.text().strip()
        linux_cmd = self.linux_edit.text().strip()
        if not title or not linux_cmd:
            return None
        return CommandSnippet(
            lang=str(self.lang_combo.currentData() or "geral"),
            category=self.cat_edit.text().strip() or "Custom",
            title=title,
            linux=linux_cmd,
            windows=self.win_edit.text().strip() or linux_cmd,
            macos=self.mac_edit.text().strip() or linux_cmd,
        )


class DevStackCommandsTab(QWidget):
    """Aba especial: Ícones de Linguagem, Seleção de Frameworks e Cola Comandos filtrável por SO."""

    def __init__(
        self,
        on_inject_seed: Callable[[str, bool], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("always_visible", True)
        self._on_inject_seed = on_inject_seed
        self._active_os: str = detect_default_os()
        self._focused_lang: str = "python"
        self._selected_langs: set[str] = {"python"}
        self._selected_frameworks: dict[str, set[str]] = {"python": {"PyQt6"}}
        self._custom_commands: list[CommandSnippet] = _load_custom_commands()

        self._lang_buttons: dict[str, QPushButton] = {}
        self._build_ui()
        self._refresh_frameworks()
        self._refresh_commands_table()
        self._update_stack_summary()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- Cabeçalho: Filtro de SO + Busca + Ações de Stack ---
        top = QFrame()
        top.setObjectName("skinBar")
        th = QHBoxLayout(top)
        th.setContentsMargins(10, 6, 10, 6)
        th.setSpacing(8)

        os_lbl = QLabel("SO Alvo:")
        os_lbl.setStyleSheet("font-weight: 800;")
        th.addWidget(os_lbl)

        self._os_group = QButtonGroup(self)
        self._os_group.setExclusive(True)
        for os_key, os_label in (
            ("linux", "🐧 Linux"),
            ("windows", "🪟 Windows"),
            ("macos", "🍎 macOS"),
        ):
            btn = QPushButton(os_label)
            btn.setCheckable(True)
            btn.setChecked(os_key == self._active_os)
            btn.clicked.connect(lambda _=False, k=os_key: self._set_os(k))
            self._os_group.addButton(btn)
            th.addWidget(btn)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Filtrar comandos (ex.: venv, ativar, pip, pyinstaller, porta, git, docker)..."
        )
        self.search_input.textChanged.connect(self._refresh_commands_table)
        th.addWidget(self.search_input, 1)

        self.chk_only_active_lang = QCheckBox("Só linguagem ativa")
        self.chk_only_active_lang.setChecked(True)
        self.chk_only_active_lang.toggled.connect(self._refresh_commands_table)
        th.addWidget(self.chk_only_active_lang)

        btn_add_cmd = QPushButton("➕ Novo Comando")
        btn_add_cmd.clicked.connect(self._add_custom_command)
        th.addWidget(btn_add_cmd)
        root.addWidget(top)

        # --- Corpo dividido: Esquerda (Linguagens + Frameworks) | Direita (Cola Comandos) ---
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Parte Superior: Linguagens com Ícones + Frameworks
        upper = QWidget()
        ul = QVBoxLayout(upper)
        ul.setContentsMargins(0, 0, 0, 0)
        ul.setSpacing(6)

        lang_hdr = QHBoxLayout()
        lbl_langs = QLabel("💻 1. Linguagens (clique para focar & alternar na Stack):")
        lbl_langs.setStyleSheet("font-weight: 800;")
        lang_hdr.addWidget(lbl_langs)
        lang_hdr.addStretch()
        self.stack_summary_lbl = QLabel("")
        self.stack_summary_lbl.setStyleSheet("font-weight: 700; color: #38bdf8;")
        lang_hdr.addWidget(self.stack_summary_lbl)
        ul.addLayout(lang_hdr)

        lang_grid = QGridLayout()
        lang_grid.setSpacing(6)
        cols = 6
        for idx, spec in enumerate(LANGUAGES):
            btn = QPushButton(f" {spec.name}")
            btn.setIcon(make_language_icon(spec.badge, spec.bg, spec.fg, 28))
            btn.setIconSize(QSize(28, 28))
            btn.setCheckable(True)
            btn.setChecked(spec.id in self._selected_langs)
            btn.setMinimumHeight(40)
            btn.clicked.connect(lambda checked, lid=spec.id: self._on_language_clicked(lid, checked))
            self._lang_buttons[spec.id] = btn
            lang_grid.addWidget(btn, idx // cols, idx % cols)
        ul.addLayout(lang_grid)

        # Frameworks da linguagem focada
        fw_hdr = QHBoxLayout()
        self.fw_title_lbl = QLabel("🧩 2. Frameworks & Ferramentas:")
        self.fw_title_lbl.setStyleSheet("font-weight: 800;")
        fw_hdr.addWidget(self.fw_title_lbl)
        fw_hdr.addStretch()

        btn_inject_stack = QPushButton("⚡ Injetar Stack no Prompt")
        btn_inject_stack.clicked.connect(self._inject_stack_into_seed)
        btn_copy_stack = QPushButton("📋 Copiar Stack")
        btn_copy_stack.clicked.connect(self._copy_stack_text)
        btn_clear_stack = QPushButton("✖ Limpar")
        btn_clear_stack.clicked.connect(self._clear_stack)
        fw_hdr.addWidget(btn_inject_stack)
        fw_hdr.addWidget(btn_copy_stack)
        fw_hdr.addWidget(btn_clear_stack)
        ul.addLayout(fw_hdr)

        self.fw_container = QWidget()
        self.fw_grid = QGridLayout(self.fw_container)
        self.fw_grid.setContentsMargins(2, 2, 2, 2)
        self.fw_grid.setSpacing(5)

        fw_scroll = QScrollArea()
        fw_scroll.setWidgetResizable(True)
        fw_scroll.setMaximumHeight(96)
        fw_scroll.setWidget(self.fw_container)
        ul.addWidget(fw_scroll)

        splitter.addWidget(upper)

        # Parte Inferior: Cola Comandos
        lower = QWidget()
        ll = QVBoxLayout(lower)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(4)

        cmd_hdr = QHBoxLayout()
        self.cmd_title_lbl = QLabel("📋 3. Cola Comandos:")
        self.cmd_title_lbl.setStyleSheet("font-weight: 800;")
        cmd_hdr.addWidget(self.cmd_title_lbl)
        cmd_hdr.addStretch()
        self.cmd_feedback_lbl = QLabel("Clique em 'Copiar' para enviar direto ao clipboard.")
        self.cmd_feedback_lbl.setObjectName("launcherMuted")
        cmd_hdr.addWidget(self.cmd_feedback_lbl)
        ll.addLayout(cmd_hdr)

        self.cmd_table = QTableWidget(0, 4)
        self.cmd_table.setHorizontalHeaderLabels(["Grupo", "Descrição", "Comando", "Ações"])
        self.cmd_table.verticalHeader().setVisible(False)
        self.cmd_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.cmd_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.cmd_table.setAlternatingRowColors(True)
        hdr = self.cmd_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.cmd_table.setColumnWidth(3, 210)
        ll.addWidget(self.cmd_table, 1)

        splitter.addWidget(lower)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    def _set_os(self, os_key: str) -> None:
        self._active_os = os_key
        self._refresh_commands_table()
        self._update_stack_summary()

    def _on_language_clicked(self, lang_id: str, checked: bool) -> None:
        self._focused_lang = lang_id
        if checked:
            self._selected_langs.add(lang_id)
        else:
            self._selected_langs.discard(lang_id)
        self._refresh_frameworks()
        self._refresh_commands_table()
        self._update_stack_summary()

    def _refresh_frameworks(self) -> None:
        while self.fw_grid.count():
            item = self.fw_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        spec = LANGUAGES_BY_ID[self._focused_lang]
        self.fw_title_lbl.setText(f"🧩 2. Frameworks & Ferramentas — {spec.name}:")
        active_set = self._selected_frameworks.setdefault(spec.id, set())

        cols = 6
        for idx, fw in enumerate(spec.frameworks):
            btn = QPushButton(fw)
            btn.setCheckable(True)
            btn.setChecked(fw in active_set)
            btn.clicked.connect(
                lambda checked, lid=spec.id, name=fw: self._on_framework_toggled(lid, name, checked)
            )
            self.fw_grid.addWidget(btn, idx // cols, idx % cols)

    def _on_framework_toggled(self, lang_id: str, fw_name: str, checked: bool) -> None:
        bucket = self._selected_frameworks.setdefault(lang_id, set())
        if checked:
            bucket.add(fw_name)
            self._selected_langs.add(lang_id)
            if lang_id in self._lang_buttons:
                self._lang_buttons[lang_id].setChecked(True)
        else:
            bucket.discard(fw_name)
        self._update_stack_summary()

    def _build_stack_string(self) -> str:
        os_name = {"linux": "Linux", "windows": "Windows", "macos": "macOS"}[self._active_os]
        parts: list[str] = []
        for spec in LANGUAGES:
            fws = sorted(self._selected_frameworks.get(spec.id, set()))
            if spec.id in self._selected_langs or fws:
                if fws:
                    parts.append(f"{spec.name} ({', '.join(fws)})")
                else:
                    parts.append(spec.name)
        stack_txt = " + ".join(parts) if parts else "Stack livre"
        return f"[STACK: {stack_txt} | SO: {os_name}]"

    def _update_stack_summary(self) -> None:
        self.stack_summary_lbl.setText(self._build_stack_string())

    def _inject_stack_into_seed(self) -> None:
        self._on_inject_seed(self._build_stack_string(), True)
        self.cmd_feedback_lbl.setText("✓ Stack injetada no campo de problema (Seed).")

    def _copy_stack_text(self) -> None:
        txt = self._build_stack_string()
        self._copy_to_clipboard(txt, "Stack copiada para o clipboard!")

    def _clear_stack(self) -> None:
        self._selected_langs.clear()
        self._selected_frameworks.clear()
        for btn in self._lang_buttons.values():
            btn.setChecked(False)
        self._refresh_frameworks()
        self._update_stack_summary()

    def _copy_to_clipboard(self, text: str, feedback: str) -> None:
        def _qt_fallback(s: str) -> None:
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setText(s)

        copy_text(text, qt_fallback=_qt_fallback)
        self.cmd_feedback_lbl.setText(f"✓ {feedback}")

    def _refresh_commands_table(self) -> None:
        os_label = {"linux": "🐧 Linux", "windows": "🪟 Windows", "macos": "🍎 macOS"}[self._active_os]
        lang_name = LANGUAGES_BY_ID[self._focused_lang].name
        scope_txt = f"{lang_name} + Geral" if self.chk_only_active_lang.isChecked() else "Todas Linguagens"
        self.cmd_title_lbl.setText(f"📋 3. Cola Comandos — {os_label} ({scope_txt}):")

        needle = self.search_input.text().strip().lower()
        only_lang = self.chk_only_active_lang.isChecked()

        all_cmds = list(self._custom_commands) + list(BUILTIN_COMMANDS)
        filtered: list[CommandSnippet] = []
        for sn in all_cmds:
            if only_lang and not needle:
                if sn.lang not in (self._focused_lang, "geral"):
                    continue
            cmd_str = sn.for_os(self._active_os)
            if needle:
                hay = f"{sn.lang} {sn.category} {sn.title} {cmd_str}".lower()
                if needle not in hay:
                    continue
            filtered.append(sn)

        self.cmd_table.setRowCount(len(filtered))
        mono = QFont("DejaVu Sans Mono", 11)

        for row, sn in enumerate(filtered):
            cmd_str = sn.for_os(self._active_os)
            grp_item = QTableWidgetItem(f"{sn.lang.upper()} · {sn.category}")
            title_item = QTableWidgetItem(sn.title)
            cmd_item = QTableWidgetItem(cmd_str)
            cmd_item.setFont(mono)
            cmd_item.setToolTip(cmd_str)

            self.cmd_table.setItem(row, 0, grp_item)
            self.cmd_table.setItem(row, 1, title_item)
            self.cmd_table.setItem(row, 2, cmd_item)

            act_w = QWidget()
            ah = QHBoxLayout(act_w)
            ah.setContentsMargins(3, 2, 3, 2)
            ah.setSpacing(4)

            btn_cp = QPushButton("📋 Copiar")
            btn_cp.clicked.connect(
                lambda _=False, c=cmd_str, b=btn_cp, t=sn.title: self._on_copy_cmd(c, b, t)
            )
            btn_seed = QPushButton("⚡ +Seed")
            btn_seed.setToolTip("Anexa este comando ao campo de problema (Seed)")
            btn_seed.clicked.connect(
                lambda _=False, c=cmd_str, t=sn.title: self._on_inject_seed(f"{t}: `{c}`", True)
            )
            ah.addWidget(btn_cp)
            ah.addWidget(btn_seed)
            self.cmd_table.setCellWidget(row, 3, act_w)
            self.cmd_table.setRowHeight(row, 44)

    def _on_copy_cmd(self, cmd_str: str, btn: QPushButton, title: str) -> None:
        self._copy_to_clipboard(cmd_str, f"Copiado ({self._active_os}): {title}")
        orig = btn.text()
        btn.setText("✓ OK")
        QTimer.singleShot(900, lambda: btn.setText(orig))

    def _add_custom_command(self) -> None:
        dlg = AddCommandDialog(self._focused_lang, parent=self)
        if dlg.exec():
            sn = dlg.build_snippet()
            if sn is not None:
                self._custom_commands.insert(0, sn)
                try:
                    _save_custom_commands(self._custom_commands)
                except OSError:
                    pass
                self._refresh_commands_table()
                self.cmd_feedback_lbl.setText(f"✓ Comando salvo: {sn.title}")


class GuidedFlowTab(QWidget):
    """Aba de organização de fluxo em 4 etapas clicáveis (zero fricção)."""

    def __init__(
        self,
        on_open_builder: Callable[[], None],
        on_open_stack: Callable[[], None],
        on_open_design: Callable[[], None],
        on_paste_image: Callable[[], None],
        on_copy_prompt: Callable[[], None],
        on_switch_roles: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("always_visible", True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        hdr = QLabel("🧭 FLUXO RÁPIDO DO STUDIO (Zero-Digitação em 4 Passos)")
        hdr.setStyleSheet("font-size: 15px; font-weight: 800;")
        root.addWidget(hdr)

        steps = (
            (
                "1. Eixo do Problema (0-Digitação)",
                "Monte o problema em 3 cliques (Ação + Alvo + Critério) ou escolha no autocomplete do campo Seed.",
                "🧩 Abrir Compositor (Ctrl+K)",
                on_open_builder,
            ),
            (
                "2. Linguagem, Frameworks & Cola Comandos",
                "Selecione ícones de linguagem, marque frameworks e copie comandos prontos para Linux, Windows ou macOS.",
                "💻 Ir para Stack & Comandos",
                on_open_stack,
            ),
            (
                "3. Lente Cognitiva & Diretrizes de Design >lista<",
                "Combine microseeds de pesquisa/crítica ou injete diretrizes reais (HIG, M3, WCAG, Nielsen, Refactoring UI).",
                "🎨 Escolher Diretrizes >lista<",
                on_open_design,
            ),
            (
                "4. Referência Visual & Envio",
                "Cole print ou arquivo de imagem com Ctrl+V, ajuste papéis na aba principal e copie o meta-prompt final.",
                "📥 Colar Imagem (Ctrl+V)",
                on_paste_image,
            ),
        )

        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, (title, desc, btn_txt, cb) in enumerate(steps):
            card = QFrame()
            card.setObjectName("skinBar")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(8)
            t = QLabel(title)
            t.setStyleSheet("font-size: 13px; font-weight: 800;")
            d = QLabel(desc)
            d.setWordWrap(True)
            d.setObjectName("launcherMuted")
            b = QPushButton(btn_txt)
            b.setMinimumHeight(34)
            b.clicked.connect(cb)
            cl.addWidget(t)
            cl.addWidget(d)
            cl.addStretch()
            cl.addWidget(b)
            grid.addWidget(card, idx // 2, idx % 2)
        root.addLayout(grid, 1)

        footer = QHBoxLayout()
        btn_roles = QPushButton("🎭 Voltar para Papéis & Prompt")
        btn_roles.setMinimumHeight(38)
        btn_roles.clicked.connect(on_switch_roles)
        btn_copy = QPushButton("⚡ Copiar Meta-Prompt Final")
        btn_copy.setMinimumHeight(38)
        btn_copy.clicked.connect(on_copy_prompt)
        footer.addWidget(btn_roles)
        footer.addStretch()
        footer.addWidget(btn_copy)
        root.addLayout(footer)
