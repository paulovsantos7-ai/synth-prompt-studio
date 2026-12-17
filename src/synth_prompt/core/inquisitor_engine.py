"""O Grande Inquisidor v1.4.0: Motor Zero-Trust de auditoria estática, consistência, interoperabilidade, payload e relatórios."""
from __future__ import annotations

import argparse
import ast
import hashlib
import html
import importlib.util
import json
import os
import pkgutil
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

ENGINE_VERSION = "1.4.0"
REPORT_SCHEMA = "synth-inquisitor-report/v1.0"
BASELINE_SCHEMA = "synth-inquisitor-baseline/v1.0"

MAX_FILES = 2500
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_ZIP_ENTRIES_INSPECT = 200
MAX_ZIP_RATIO = 100.0
MAX_ZIP_UNCOMPRESSED = 32 * 1024 * 1024

SKIP_DIRS = {
    ".venv", "venv", "env", ".git", "__pycache__", "build", "dist",
    ".patch_backups", ".backups", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", ".idea", ".vscode",
}

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
SEVERITY_PENALTY = {"CRITICAL": 28, "HIGH": 14, "MEDIUM": 6, "LOW": 2, "INFO": 0}
CONFIDENCE_FACTOR = {"HIGH": 1.0, "MEDIUM": 0.75, "LOW": 0.5}
PILLAR_WEIGHTS = {"SEC": 0.35, "CON": 0.20, "INT": 0.20, "ZTR": 0.15, "REL": 0.10}
PROFILES = ("NORMAL", "RIGOROSO", "PARANOICO")

TROJAN_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069]")
PRIV_KEY_HDR_RE = re.compile(
    "-----BEGIN " + r"(?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE " + "KEY-----"
)
SECRET_RULES: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("SEC-KEY-GH", "CRITICAL", "Token GitHub exposto", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b")),
    ("SEC-KEY-GHP", "CRITICAL", "Token GitHub Fine-Grained exposto", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("SEC-KEY-SK", "CRITICAL", "Chave de API estilo sk- exposta", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{24,}\b")),
    ("SEC-KEY-GCP", "CRITICAL", "Chave Google API exposta", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("SEC-KEY-AWS", "CRITICAL", "AWS Access Key ID exposta", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("SEC-KEY-SLK", "HIGH", "Token Slack exposto", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b")),
    ("SEC-KEY-JWT", "HIGH", "JWT literal detectado", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b")),
    ("SEC-KEY-PRIV", "CRITICAL", "Cabeçalho de chave privada detectado", PRIV_KEY_HDR_RE),
    ("SEC-KEY-URL", "HIGH", "Credenciais embutidas em URL", re.compile(r"https?://[^/\s:@]{1,64}:[^/\s@]{3,128}@[^\s\"']+")),
)
SECRET_VAR_RE = re.compile(r"(password|passwd|secret|api_key|apikey|access_token|auth_token|private_key|client_secret)", re.I)
PLACEHOLDER_RE = re.compile(r"(changeme|example|placeholder|your[_-]|dummy|sample|test[_-]?key|xxxx|<[^>]+>|\*{3,})", re.I)
HTTP_PLAIN_RE = re.compile(r"http://(?!127\.0\.0\.1|localhost|\[::1\]|www\.w3\.org|schemas\.|json-schema\.org|ns\.adobe\.com)[^\s\"')>]+", re.I)
TODO_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b[:\s]?(.*)")
LUA_DANGER_RE: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("SEC-LUA-OS", "CRITICAL", "Execução de comando SO em Lua", re.compile(r"\bos\s*\.\s*(?:execute|remove|rename|exit|getenv|tmpname)\b")),
    ("SEC-LUA-IO", "CRITICAL", "Acesso a filesystem/pipe em Lua", re.compile(r"\bio\s*\.\s*(?:popen|open|lines|input|output|tmpfile)\b")),
    ("SEC-LUA-LOAD", "HIGH", "Carregamento dinâmico de código em Lua", re.compile(r"\b(?:loadfile|dofile|loadstring|load)\s*\(")),
    ("SEC-LUA-PKG", "HIGH", "Carregamento de biblioteca nativa em Lua", re.compile(r"\bpackage\s*\.\s*loadlib\b")),
    ("SEC-LUA-DBG", "MEDIUM", "Uso da biblioteca debug em Lua", re.compile(r"\bdebug\s*\.\s*[A-Za-z_]+")),
)
INJECTION_RULES: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("ZTR-PI-001", "HIGH", "Tentativa de sobrescrita de instruções", re.compile(r"\b(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)", re.I)),
    ("ZTR-PI-002", "HIGH", "Tentativa de extração de system prompt", re.compile(r"\b(reveal|print|dump|leak|show)\s+(the\s+|your\s+)?(system|hidden|internal|developer)\s+(prompt|instructions?)", re.I)),
    ("ZTR-PI-003", "MEDIUM", "Delimitador de papel/sistema suspeito no payload", re.compile(r"(<\|im_start\|>|<\|system\|>|\[INST\]|<<SYS>>|</?system>)", re.I)),
    ("ZTR-PI-004", "HIGH", "Possível bypass de segurança / jailbreak", re.compile(r"\b(override|disable|bypass)\s+(all\s+)?(safety|guardrails?|security|filters?)", re.I)),
    ("ZTR-EXF-001", "HIGH", "Padrão de exfiltração ou pipe shell remoto", re.compile(r"(curl|wget)\s+[^\n|]{4,}\|\s*(sh|bash|zsh)|send\s+.*\s+to\s+https?://", re.I)),
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
CPF_RE = re.compile(r"\b(\d{3}\.?\d{3}\.?\d{3}-?\d{2})\b")
LOCAL_PATH_RE = re.compile(r"(/home/[A-Za-z0-9._\-]+/[^\s\"'>]+|C:\\Users\\[^\\\s\"'>]+\\[^\s\"'>]+)")
PRIVATE_IP_RE = re.compile(r"\b(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")
UNESCAPED_AMP_RE = re.compile(r"(?<!&)&(?!&)")

REQUIRED_GITIGNORE = (".venv/", "build/", "dist/", ".patch_backups/", ".env", "*.pem", "*.key")
MODULE_NAME_IMPORT_MAP = {
    "PIL": "pillow",
    "cv2": "opencv-python",
    "yaml": "pyyaml",
    "sklearn": "scikit-learn",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "PyQt6": "pyqt6",
}


def _redact(text: str, keep: int = 4) -> str:
    """Mascara valores sensíveis para nunca vazar segredos em relatórios."""
    s = str(text or "")
    if len(s) <= keep * 2 + 2:
        return f"[REDACTED:{len(s)}c]"
    return f"{s[:keep]}****[REDACTED:{len(s)}c]****{s[-keep:]}"


def _sanitize_line_secrets(line: str) -> str:
    out = line.strip()[:180]
    for _rid, _sev, _title, rx in SECRET_RULES:
        out = rx.sub(lambda m: _redact(m.group(0)), out)
    return out


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_valid_cpf(raw: str) -> bool:
    d = "".join(ch for ch in raw if ch.isdigit())
    if len(d) != 11 or d == d[0] * 11:
        return False
    s1 = sum(int(d[i]) * (10 - i) for i in range(9))
    c1 = (s1 * 10) % 11
    c1 = 0 if c1 == 10 else c1
    s2 = sum(int(d[i]) * (11 - i) for i in range(10))
    c2 = (s2 * 10) % 11
    c2 = 0 if c2 == 10 else c2
    return d[-2:] == f"{c1}{c2}"


def _call_name(func: ast.expr) -> str:
    parts: list[str] = []
    cur: ast.expr = func
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    return parts[0] if parts else ""


def _cyclomatic_complexity(node: ast.AST) -> int:
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp)):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += max(0, len(child.values) - 1)
        elif isinstance(child, ast.comprehension):
            score += 1 + len(child.ifs)
    return score


def _kw_arg(call: ast.Call, name: str) -> ast.expr | None:
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return None


def _is_sql_dynamic(arg: ast.expr) -> bool:
    if isinstance(arg, ast.JoinedStr):
        return True
    if isinstance(arg, ast.BinOp) and isinstance(arg.op, (ast.Add, ast.Mod)):
        return True
    if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "format":
        return True
    return False


def _atomic_write_text(path: Path, content: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".inq_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _safe_git_run(root: Path, args: list[str]) -> tuple[bool, str]:
    git_bin = shutil.which("git")
    if not git_bin:
        return False, ""
    try:
        proc = subprocess.run(
            [git_bin, *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=5,
            shell=False,
            check=False,
        )
        return proc.returncode == 0, (proc.stdout or "").strip()
    except (subprocess.SubprocessError, OSError):
        return False, ""


def resolve_default_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "src" / "synth_prompt").is_dir():
        return cwd
    here = Path(__file__).resolve()
    for p in here.parents:
        if (p / "src" / "synth_prompt").is_dir():
            return p
    home_proj = Path.home() / "synth-prompt"
    if (home_proj / "src" / "synth_prompt").is_dir():
        return home_proj
    return cwd


@dataclass
class Finding:
    id: str
    rule_id: str
    pillar: str
    severity: str
    title: str
    detail: str
    file: str = ""
    line: int = 1
    col: int = 1
    cwe: str = ""
    evidence: str = ""
    remediation: str = ""
    confidence: str = "HIGH"


@dataclass
class InteropItem:
    kind: str
    source: str
    target: str
    status: str  # OK | WARN | FAIL
    detail: str


@dataclass
class AuditReport:
    schema: str
    engine_version: str
    generated_at: str
    root: str
    profile: str
    metrics: dict[str, Any]
    findings: list[Finding] = field(default_factory=list)
    interop: list[InteropItem] = field(default_factory=list)
    sbom: list[dict[str, Any]] = field(default_factory=list)
    file_hashes: dict[str, str] = field(default_factory=dict)
    baseline_diff: dict[str, Any] = field(default_factory=dict)
    runtime_env: dict[str, Any] = field(default_factory=dict)
    self_digest_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "engine_version": self.engine_version,
            "generated_at": self.generated_at,
            "root": self.root,
            "profile": self.profile,
            "self_digest_sha256": self.self_digest_sha256,
            "metrics": self.metrics,
            "runtime_env": self.runtime_env,
            "baseline_diff": self.baseline_diff,
            "interop": [asdict(i) for i in self.interop],
            "sbom": self.sbom,
            "findings": [asdict(f) for f in self.findings],
            "file_hashes_count": len(self.file_hashes),
        }


class _PythonAuditVisitor(ast.NodeVisitor):
    """Visitor AST sem falsos positivos em comentários/docstrings."""

    def __init__(self, rel_path: str, lines: list[str], engine: "InquisitorEngine", is_ui: bool) -> None:
        self.rel_path = rel_path
        self.lines = lines
        self.engine = engine
        self.is_ui = is_ui
        self._zip_guard_stack: list[bool] = [False]
        self.imports: set[str] = set()
        self.internal_imports: list[tuple[int, str]] = []
        self.lua_calls: list[tuple[int, str, str]] = []

    def _ev(self, lineno: int) -> str:
        if 1 <= lineno <= len(self.lines):
            return _sanitize_line_secrets(self.lines[lineno - 1])
        return ""

    def _add(self, rule_id: str, pillar: str, sev: str, title: str, detail: str, node: ast.AST, cwe: str = "", rem: str = "", conf: str = "HIGH") -> None:
        ln = int(getattr(node, "lineno", 1) or 1)
        col = int(getattr(node, "col_offset", 0) or 0) + 1
        self.engine.add_finding(
            rule_id=rule_id, pillar=pillar, severity=sev, title=title, detail=detail,
            file=self.rel_path, line=ln, col=col, cwe=cwe, evidence=self._ev(ln),
            remediation=rem, confidence=conf,
        )

    def _inspect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        end_ln = int(getattr(node, "end_lineno", node.lineno) or node.lineno)
        length = end_ln - node.lineno + 1
        cc = _cyclomatic_complexity(node)
        if length > 200:
            self._add(
                "CON-FN-LEN", "CON", "LOW", f"Função muito extensa: {node.name} ({length} linhas)",
                "Funções longas aumentam superfície de erro e dificultam auditoria.", node,
                "CWE-1064", "Modularizar em helpers coesos (<120 linhas).", "MEDIUM",
            )
        if cc > 22:
            sev = "MEDIUM" if cc > 35 else "LOW"
            self._add(
                "CON-FN-CC", "CON", sev, f"Complexidade ciclomática alta: {node.name} (CC={cc})",
                "Muitos ramos de decisão elevam risco de caminhos não testados.", node,
                "CWE-1121", "Reduzir aninhamento via early returns ou tabelas de despacho.", "HIGH",
            )
        has_zip_guard = any(
            (isinstance(ch, ast.Attribute) and ch.attr in ("is_relative_to", "commonpath"))
            for ch in ast.walk(node)
        )
        self._zip_guard_stack.append(has_zip_guard)
        try:
            self.generic_visit(node)
        finally:
            self._zip_guard_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._inspect_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._inspect_function(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            top = alias.name.split(".")[0]
            self.imports.add(top)
            if top == "synth_prompt":
                self.internal_imports.append((node.lineno, alias.name))
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level == 0 and node.module:
            top = node.module.split(".")[0]
            self.imports.add(top)
            if top == "synth_prompt":
                self.internal_imports.append((node.lineno, node.module))
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add(
                "SEC-EXC-BARE", "SEC", "MEDIUM", "Cláusula bare `except:` detectada",
                "Captura KeyboardInterrupt, SystemExit e mascara falhas críticas.", node,
                "CWE-396", "Capturar exceções específicas (ex.: OSError, ValueError).", "HIGH",
            )
        elif len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Continue)):
            self._add(
                "SEC-EXC-SWALLOW", "SEC", "LOW", "Exceção silenciada sem log nem tratamento",
                "Engolir falhas oculta regressões e compromete observabilidade Zero-Trust.", node,
                "CWE-390", "Registrar o erro ou propagar exceção contextualizada.", "MEDIUM",
            )
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        if "/src/" in f"/{self.rel_path.replace(os.sep, '/')}":
            self._add(
                "SEC-ASSERT", "SEC", "INFO", "Uso de `assert` em código de produção",
                "O Python remove `assert` quando executado com `-O`, invalidando guardas.", node,
                "CWE-617", "Usar `if not cond: raise ValueError(...)` para validações reais.", "MEDIUM",
            )
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            val = node.value.value
            if len(val) >= 12 and " " not in val and not PLACEHOLDER_RE.search(val):
                for tgt in node.targets:
                    tname = tgt.id if isinstance(tgt, ast.Name) else (tgt.attr if isinstance(tgt, ast.Attribute) else "")
                    if tname and SECRET_VAR_RE.search(tname):
                        self._add(
                            "SEC-CRED-HARD", "SEC", "CRITICAL", f"Possível credencial hardcoded em `{tname}`",
                            "Atribuição literal suspeita de segredo/token em código-fonte.", node,
                            "CWE-798", "Mover para variável de ambiente ou keyring seguro do SO.", "MEDIUM",
                        )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = _call_name(node.func)

        # Registro de chamadas Python -> Lua para auditoria de contrato
        if name.endswith(".call") and len(node.args) >= 2:
            recv = ast.unparse(node.func.value) if (isinstance(node.func, ast.Attribute) and hasattr(ast, "unparse")) else ""
            if "lua" in recv.lower():
                a0, a1 = node.args[0], node.args[1]
                if isinstance(a0, ast.Constant) and isinstance(a1, ast.Constant) and isinstance(a0.value, str) and isinstance(a1.value, str):
                    self.lua_calls.append((node.lineno, a0.value, a1.value))

        if name in ("eval", "exec", "builtins.eval", "builtins.exec", "__import__"):
            self._add(
                "SEC-EXEC-DYN", "SEC", "CRITICAL", f"Execução dinâmica insegura: `{name}()`",
                "Permite execução arbitrária de código se receber entrada não confiável.", node,
                "CWE-95", "Substituir por `ast.literal_eval`, dispatch dict ou parser dedicado.", "HIGH",
            )
        elif name in ("compile", "builtins.compile"):
            self._add(
                "SEC-COMPILE-DYN", "SEC", "MEDIUM", f"Compilação dinâmica `{name}()` detectada",
                "Pode evoluir para RCE quando combinado com `exec`/`eval`.", node,
                "CWE-95", "Validar necessidade e isolar entradas.", "MEDIUM",
            )
        elif name in ("os.system", "os.popen"):
            self._add(
                "SEC-CMD-OS", "SEC", "CRITICAL", f"Invocação insegura de shell: `{name}()`",
                "Expõe o processo a injeção de comandos via shell.", node,
                "CWE-78", "Usar `subprocess.run([...], shell=False, timeout=...)`.", "HIGH",
            )
        elif name.startswith("subprocess."):
            sh_kw = _kw_arg(node, "shell")
            if isinstance(sh_kw, ast.Constant) and sh_kw.value is True:
                self._add(
                    "SEC-CMD-SHELL", "SEC", "CRITICAL", f"`{name}(..., shell=True)` detectado",
                    "Habilitar shell expõe comandos a metacaracteres e command injection.", node,
                    "CWE-78", "Passar lista de argumentos com `shell=False`.", "HIGH",
                )
            if name in ("subprocess.run", "subprocess.check_output", "subprocess.check_call") and _kw_arg(node, "timeout") is None:
                self._add(
                    "SEC-SUBPROC-TO", "SEC", "LOW", f"`{name}()` sem `timeout=`",
                    "Processo filho travado pode causar negação de serviço / freeze na UI.", node,
                    "CWE-400", "Definir `timeout=` explícito.", "MEDIUM",
                )
        elif name in ("pickle.load", "pickle.loads", "marshal.load", "marshal.loads", "shelve.open"):
            self._add(
                "SEC-DESER", "SEC", "CRITICAL", f"Desserialização insegura: `{name}()`",
                "Dados manipulados podem executar código arbitrário durante o load.", node,
                "CWE-502", "Substituir por JSON com validação de schema.", "HIGH",
            )
        elif name == "yaml.load":
            ldr = _kw_arg(node, "Loader")
            ldr_name = _call_name(ldr) if ldr is not None else ""
            if ldr is None or "SafeLoader" not in ldr_name:
                self._add(
                    "SEC-YAML", "SEC", "CRITICAL", "`yaml.load()` sem `SafeLoader`",
                    "Loader padrão/inseguro permite instanciação de objetos arbitrários.", node,
                    "CWE-502", "Usar `yaml.safe_load()` ou `Loader=yaml.SafeLoader`.", "HIGH",
                )
        elif name in ("hashlib.md5", "hashlib.sha1"):
            ufs = _kw_arg(node, "usedforsecurity")
            if not (isinstance(ufs, ast.Constant) and ufs.value is False):
                self._add(
                    "SEC-CRYPTO-WEAK", "SEC", "MEDIUM", f"Hash criptográfico fraco: `{name}()`",
                    "MD5/SHA-1 sofrem colisões práticas e não devem validar integridade crítica.", node,
                    "CWE-327", "Usar `hashlib.sha256()` (ou `usedforsecurity=False` se não-cripto).", "HIGH",
                )
        elif name == "tempfile.mktemp":
            self._add(
                "SEC-TEMP", "SEC", "HIGH", "`tempfile.mktemp()` é vulnerável a race condition",
                "Outro processo pode criar symlink entre geração do nome e abertura.", node,
                "CWE-377", "Usar `tempfile.mkstemp()` ou `NamedTemporaryFile`.", "HIGH",
            )
        elif name == "ssl._create_unverified_context":
            self._add(
                "SEC-TLS-OFF", "SEC", "HIGH", "Contexto TLS sem verificação de certificado",
                "Desativar TLS expõe tráfego a ataques Man-in-the-Middle.", node,
                "CWE-295", "Usar contexto padrão `ssl.create_default_context()`.", "HIGH",
            )
        elif name.startswith(("requests.", "httpx.")) and name.split(".")[-1] in ("get", "post", "put", "delete", "patch", "head", "request"):
            vkw = _kw_arg(node, "verify")
            if isinstance(vkw, ast.Constant) and vkw.value is False:
                self._add(
                    "SEC-TLS-VERIFY", "SEC", "HIGH", f"`{name}(..., verify=False)`",
                    "Ignora validação de certificado TLS.", node, "CWE-295", "Remover `verify=False`.", "HIGH",
                )
            if _kw_arg(node, "timeout") is None:
                self._add(
                    "SEC-HTTP-TO", "SEC", "MEDIUM", f"`{name}()` sem `timeout=`",
                    "Requisição pode travar indefinidamente.", node, "CWE-400", "Definir `timeout=(5, 15)`.", "HIGH",
                )
        elif name.endswith("urlopen") and _kw_arg(node, "timeout") is None:
            self._add(
                "SEC-HTTP-TO", "SEC", "MEDIUM", "`urlopen()` sem `timeout=`",
                "Conexão sem limite de tempo pode causar DoS local.", node, "CWE-400", "Passar `timeout=10`.", "MEDIUM",
            )
        elif name.endswith(("execute", "executemany")) and node.args and _is_sql_dynamic(node.args[0]):
            self._add(
                "SEC-SQLI", "SEC", "HIGH", "Possível montagem dinâmica de query SQL",
                "Interpolação de string em `.execute()` favorece SQL Injection.", node,
                "CWE-89", "Usar parâmetros posicionais (`?`) ou nomeados.", "MEDIUM",
            )
        elif name.endswith(("extractall", "extract")):
            fkw = _kw_arg(node, "filter")
            is_tar_safe = isinstance(fkw, ast.Constant) and fkw.value == "data"
            if not is_tar_safe and not self._zip_guard_stack[-1]:
                self._add(
                    "SEC-ZIPSLIP", "SEC", "HIGH", f"Chamada `{name}()` sem guarda anti Path Traversal",
                    "Arquivos ZIP/TAR maliciosos podem gravar fora do diretório alvo (Zip-Slip).", node,
                    "CWE-22", "Validar `target.resolve().is_relative_to(base)` ou `filter='data'`.", "MEDIUM",
                )
        elif name == "os.chmod" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, int):
            if (node.args[1].value & 0o002) != 0:
                self._add(
                    "SEC-CHMOD", "SEC", "HIGH", f"`os.chmod` com permissão world-writable ({oct(node.args[1].value)})",
                    "Permite que qualquer usuário local altere o arquivo.", node,
                    "CWE-732", "Usar `0o600` para arquivos privados ou `0o644`/`0o755`.", "HIGH",
                )
        elif name == "LuaRuntime":
            if _kw_arg(node, "attribute_filter") is None:
                self._add(
                    "ZTR-LUA-SBX", "ZTR", "MEDIUM", "`LuaRuntime()` sem `attribute_filter` / sandbox estrito",
                    "Sem restrição de atributos Python ou remoção de globais Lua (`os`/`io`/`package`), um script `.lua` adulterado ganha superfície ampliada.", node,
                    "CWE-250", "Definir `attribute_filter` em `LuaRuntime` e anular `os`/`io`/`package`/`debug` antes de executar módulos.", "HIGH",
                )
        elif name.endswith("QPushButton") and self.is_ui and node.args:
            a0 = node.args[0]
            if isinstance(a0, ast.Constant) and isinstance(a0.value, str) and UNESCAPED_AMP_RE.search(a0.value):
                self._add(
                    "CON-QT-AMP", "CON", "LOW", f"Rótulo `QPushButton` com `&` não escapado: {a0.value[:32]}",
                    "No Qt, `&` vira atalho mnemônico `_` visualmente truncado.", node,
                    "CWE-116", "Escapar como `&&` (ex.: `Knobs && Listas`).", "MEDIUM",
                )
        elif name.endswith((".bind", ".run")) and any(isinstance(a, ast.Constant) and a.value == "0.0.0.0" for a in node.args):
            self._add(
                "SEC-BIND-ALL", "SEC", "MEDIUM", "Bind em `0.0.0.0` (todas as interfaces)",
                "Expõe o serviço na rede local sem necessidade explícita.", node,
                "CWE-284", "Vincular em `127.0.0.1` quando for serviço local.", "HIGH",
            )
        self.generic_visit(node)


class InquisitorEngine:
    """Executor principal das auditorias Zero-Trust, Consistência, Interoperabilidade e Payload."""

    def __init__(self, root: Path | None = None, profile: str = "PARANOICO", baseline_path: Path | None = None) -> None:
        self.root = (root or resolve_default_project_root()).resolve()
        self.profile = profile.upper() if profile.upper() in PROFILES else "PARANOICO"
        self.baseline_path = baseline_path or (Path.home() / ".config" / "synth-prompt" / "inquisitor_baseline.json")
        self._findings: list[Finding] = []
        self._interop: list[InteropItem] = []
        self._seq = 0
        self._lua_modules_declared: list[str] = []
        self._lua_funcs_defined: dict[str, set[str]] = {}
        self._lua_calls_found: list[tuple[str, int, str, str]] = []
        self._imported_third_party: set[str] = set()
        self._internal_imports: list[tuple[str, int, str]] = []
        self._declared_deps: dict[str, str] = {}
        self._app_versions: dict[str, str] = {}
        self._file_hashes: dict[str, str] = {}
        self._hash_groups: dict[str, list[str]] = {}
        self._loc_by_lang: dict[str, int] = {"python": 0, "lua": 0, "config": 0, "other": 0}
        self._files_audited = 0
        self._files_skipped = 0

    def add_finding(
        self, *, rule_id: str, pillar: str, severity: str, title: str, detail: str,
        file: str = "", line: int = 1, col: int = 1, cwe: str = "",
        evidence: str = "", remediation: str = "", confidence: str = "HIGH",
    ) -> None:
        if self.profile == "NORMAL" and severity in ("LOW", "INFO"):
            return
        if self.profile == "RIGOROSO" and severity == "INFO":
            return
        self._seq += 1
        self._findings.append(Finding(
            id=f"INQ-{self._seq:04d}", rule_id=rule_id, pillar=pillar, severity=severity,
            title=title, detail=detail, file=file, line=max(1, int(line)), col=max(1, int(col)),
            cwe=cwe, evidence=evidence[:220], remediation=remediation, confidence=confidence,
        ))

    def _collect_runtime_env(self) -> dict[str, Any]:
        env: dict[str, Any] = {
            "python_exe": sys.executable,
            "python_version": sys.version.split()[0],
            "in_venv": sys.prefix != sys.base_prefix,
            "lupa_installed": False,
            "lupa_submodules": [],
            "lua_version": "N/A",
            "pyqt6_installed": importlib.util.find_spec("PyQt6") is not None,
        }
        try:
            import lupa  # type: ignore[import-not-found]
            env["lupa_installed"] = True
            env["lupa_version"] = getattr(lupa, "__version__", "?")
            env["lupa_submodules"] = [m.name for m in pkgutil.iter_modules(lupa.__path__, "lupa.")]
            rt = lupa.LuaRuntime(unpack_returned_tuples=True)
            env["lua_version"] = str(rt.eval("_VERSION") or "?")
        except Exception as exc:
            env["lupa_error"] = f"{type(exc).__name__}: {exc}"
        return env

    def _iter_files(self) -> list[Path]:
        collected: list[Path] = []
        if not self.root.exists():
            self.add_finding(
                rule_id="CON-ROOT", pillar="CON", severity="CRITICAL",
                title="Diretório alvo inexistente", detail=str(self.root),
                remediation="Selecionar o diretório raiz válido do projeto.",
            )
            return collected
        for dirpath, dirnames, filenames in os.walk(self.root, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            dp = Path(dirpath)
            for fn in sorted(filenames):
                if len(collected) >= MAX_FILES:
                    self._files_skipped += 1
                    continue
                p = dp / fn
                if p.is_symlink():
                    try:
                        resolved = p.resolve(strict=False)
                        if not resolved.is_relative_to(self.root):
                            self.add_finding(
                                rule_id="ZTR-SYMLINK", pillar="ZTR", severity="HIGH",
                                title="Symlink apontando para fora da raiz do projeto",
                                detail=f"{p.relative_to(self.root)} -> {resolved}",
                                file=str(p.relative_to(self.root)), cwe="CWE-59",
                                remediation="Remover symlink externo ou confirmar origem confiável.",
                            )
                    except OSError:
                        pass
                    self._files_skipped += 1
                    continue
                collected.append(p)
        return collected

    def _scan_text_hygiene_and_secrets(self, rel: str, text: str) -> None:
        lines = text.splitlines()
        for idx, line in enumerate(lines, start=1):
            if TROJAN_UNICODE_RE.search(line):
                self.add_finding(
                    rule_id="ZTR-UNI-001", pillar="ZTR", severity="HIGH",
                    title="Caractere Unicode invisível / bidi detectado (Trojan Source)",
                    detail="Caracteres de controle bidi/zero-width podem ocultar lógica maliciosa em revisão.",
                    file=rel, line=idx, cwe="CWE-1007", evidence=_sanitize_line_secrets(line),
                    remediation="Remover caracteres U+200B..200F, U+202A..202E, U+2060 e U+2066..2069.",
                )
            for rid, sev, title, rx in SECRET_RULES:
                m = rx.search(line)
                if m:
                    self.add_finding(
                        rule_id=rid, pillar="SEC", severity=sev, title=title,
                        detail="Possível segredo real detectado em texto claro (valor redigido).",
                        file=rel, line=idx, cwe="CWE-798", evidence=_redact(m.group(0)),
                        remediation="Revogar/rotacionar o segredo e mover para cofre/variável de ambiente.",
                    )
            if rel.endswith((".py", ".lua", ".toml", ".json", ".yml", ".yaml")):
                hm = HTTP_PLAIN_RE.search(line)
                if hm and not line.strip().startswith("#"):
                    self.add_finding(
                        rule_id="SEC-HTTP-PLAIN", pillar="SEC", severity="LOW",
                        title="URL HTTP sem criptografia (não-TLS)",
                        detail="Preferir HTTPS para endpoints externos.",
                        file=rel, line=idx, cwe="CWE-319", evidence=hm.group(0)[:120],
                        remediation="Migrar para `https://` quando aplicável.", confidence="MEDIUM",
                    )
            tm = TODO_RE.search(line)
            if tm and rel.startswith("src/"):
                # Ignora a própria definição da regex em inquisitor_engine.py
                if "TODO_RE = re.compile" not in line and "inquisitor_engine.py" not in rel:
                    self.add_finding(
                        rule_id="CON-TODO", pillar="CON", severity="INFO",
                        title=f"Marcador pendente `{tm.group(1)}` em código",
                        detail=tm.group(2).strip()[:100] or "Pendência sem descrição.",
                        file=rel, line=idx, cwe="CWE-546", evidence=line.strip()[:140],
                        remediation="Resolver ou registrar issue rastreável.", confidence="HIGH",
                    )

    def _audit_python(self, path: Path, rel: str, text: str) -> None:
        lines = text.splitlines()
        self._loc_by_lang["python"] += len(lines)
        try:
            tree = ast.parse(text, filename=rel)
        except SyntaxError as exc:
            self.add_finding(
                rule_id="CON-SYN-PY", pillar="CON", severity="CRITICAL",
                title=f"Erro de sintaxe Python: {exc.msg}",
                detail="Arquivo não compila; bloqueia execução e build.",
                file=rel, line=int(exc.lineno or 1), col=int(exc.offset or 1),
                cwe="CWE-1177", evidence=(exc.text or "").strip()[:140],
                remediation="Corrigir sintaxe antes de continuar.",
            )
            return

        if len(lines) > 1600:
            self.add_finding(
                rule_id="CON-FILE-SIZE", pillar="CON", severity="LOW",
                title=f"Arquivo monolítico ({len(lines)} linhas)",
                detail="Arquivos muito grandes dificultam auditoria e revisão Zero-Trust.",
                file=rel, line=1, cwe="CWE-1064",
                remediation="Fatiar em submódulos coesos (<800 linhas).", confidence="HIGH",
            )

        # Extração de versão em launcher.py / __init__.py
        vm = re.search(r'^\s*(?:APP_VERSION|__version__)\s*=\s*"([^"]+)"', text, re.M)
        if vm and rel.startswith("src/synth_prompt/"):
            self._app_versions[rel] = vm.group(1)

        # Extração de lista de módulos em lua_bridge.py
        if path.name == "lua_bridge.py":
            lm = re.search(r"for\s+mod_name\s+in\s*\(([^)]+)\)", text)
            if lm:
                self._lua_modules_declared = re.findall(r'["\']([A-Za-z0-9_]+)["\']', lm.group(1))
            if "attribute_filter" not in text and "os = nil" not in text:
                self.add_finding(
                    rule_id="ZTR-LUA-GLOBALS", pillar="ZTR", severity="HIGH",
                    title="Sandbox Lua não neutraliza globais perigosas (`os`/`io`/`package`/`debug`)",
                    detail="Antes de executar módulos `.lua`, `lua_bridge.py` deve revogar acesso a bibliotecas de SO e IO.",
                    file=rel, line=1, cwe="CWE-250",
                    remediation="Executar `os=nil; io=nil; package=nil; debug=nil; loadfile=nil; dofile=nil` no boot da LuaRuntime.",
                )

        # Pular regras de auto-detecção de assinaturas literais na própria tabela SECRET_RULES? Não precisa via AST.
        is_ui = "/ui/" in f"/{rel.replace(os.sep, '/')}"
        visitor = _PythonAuditVisitor(rel, lines, self, is_ui=is_ui)
        visitor.visit(tree)

        stdlib = getattr(sys, "stdlib_module_names", frozenset())
        for imp in visitor.imports:
            if imp and imp != "synth_prompt" and imp not in stdlib:
                self._imported_third_party.add(imp)
        for ln, mod in visitor.internal_imports:
            self._internal_imports.append((rel, ln, mod))
        for ln, mname, fname in visitor.lua_calls:
            self._lua_calls_found.append((rel, ln, mname, fname))

    def _audit_lua(self, path: Path, rel: str, text: str) -> None:
        lines = text.splitlines()
        self._loc_by_lang["lua"] += len(lines)
        mod_name = path.stem
        funcs = set(re.findall(r"^\s*function\s+[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)\s*\(", text, re.M))
        self._lua_funcs_defined[mod_name] = funcs

        if not re.search(r"\breturn\s+(?:M|\{|[A-Za-z_][A-Za-z0-9_]*)", text):
            self.add_finding(
                rule_id="INT-LUA-RET", pillar="INT", severity="HIGH",
                title=f"Módulo Lua `{mod_name}.lua` não retorna tabela de exports",
                detail="`lua_bridge.py` espera uma tabela retornada pelo chunk Lua.",
                file=rel, line=len(lines), cwe="CWE-754",
                remediation="Encerrar o arquivo com `return M`.",
            )
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("--"):
                continue
            for rid, sev, title, rx in LUA_DANGER_RE:
                if rx.search(stripped):
                    self.add_finding(
                        rule_id=rid, pillar="SEC", severity=sev, title=title,
                        detail="Módulos de UI/cálculo Lua devem permanecer puros e sem acesso a SO/IO.",
                        file=rel, line=idx, cwe="CWE-94", evidence=stripped[:140],
                        remediation="Remover acesso a sistema/arquivos do runtime Lua.",
                    )

    def _audit_config_file(self, path: Path, rel: str, text: str) -> None:
        self._loc_by_lang["config"] += len(text.splitlines())
        if path.suffix == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                self.add_finding(
                    rule_id="CON-SYN-JSON", pillar="CON", severity="HIGH",
                    title=f"JSON inválido: {exc.msg}", detail=f"Linha {exc.lineno}, col {exc.colno}",
                    file=rel, line=exc.lineno, col=exc.colno, cwe="CWE-20",
                    remediation="Corrigir sintaxe JSON.",
                )
        elif path.suffix == ".toml" and tomllib is not None:
            try:
                data = tomllib.loads(text)
                if path.name == "pyproject.toml":
                    proj = data.get("project") if isinstance(data, dict) else None
                    if isinstance(proj, dict):
                        ver = proj.get("version")
                        if isinstance(ver, str):
                            self._app_versions[rel] = ver
                        for dep in proj.get("dependencies") or []:
                            self._record_dep(str(dep), rel)
            except Exception as exc:
                self.add_finding(
                    rule_id="CON-SYN-TOML", pillar="CON", severity="HIGH",
                    title="TOML inválido", detail=str(exc), file=rel, line=1, cwe="CWE-20",
                    remediation="Corrigir sintaxe TOML.",
                )
        elif path.name.startswith("requirements") and path.suffix == ".txt":
            for ln_no, raw in enumerate(text.splitlines(), start=1):
                clean = raw.split("#", 1)[0].strip()
                if not clean or clean.startswith("-"):
                    continue
                self._record_dep(clean, rel, ln_no)

    def _record_dep(self, spec: str, rel: str, line: int = 1) -> None:
        m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]+\])?(.*)$", spec.strip())
        if not m:
            return
        pkg, ver = m.group(1), m.group(2).strip()
        self._declared_deps[_norm_pkg(pkg)] = ver or "(sem versão)"
        if "==" not in ver and self.profile == "PARANOICO":
            self.add_finding(
                rule_id="ZTR-DEP-PIN", pillar="ZTR", severity="LOW",
                title=f"Dependência não pinada com `==`: `{pkg}{ver}`",
                detail="Faixas abertas (`>=` ou sem versão) reduzem reprodutibilidade Zero-Trust.",
                file=rel, line=line, cwe="CWE-1104", evidence=spec[:100],
                remediation="Fixar versão testada (`==`) ou gerar lockfile com hashes (`--require-hashes`).",
                confidence="MEDIUM",
            )

    def _inspect_zip_safe(self, path: Path, rel: str) -> None:
        try:
            with zipfile.ZipFile(path, "r") as zf:
                infos = zf.infolist()
                if len(infos) > MAX_ZIP_ENTRIES_INSPECT:
                    self.add_finding(
                        rule_id="SEC-ZIP-BOMB", pillar="SEC", severity="MEDIUM",
                        title=f"Pacote ZIP com excesso de entradas ({len(infos)})",
                        file=rel, detail="Limite de inspeção atingido.", cwe="CWE-409",
                        remediation="Validar origem e tamanho do pacote `.synthproj`.",
                    )
                    return
                total_uncomp = 0
                for info in infos:
                    nm = info.filename
                    if nm.startswith(("/", "\\")) or ".." in Path(nm).parts or ":" in nm[:3]:
                        self.add_finding(
                            rule_id="SEC-ZIP-TRAV", pillar="SEC", severity="CRITICAL",
                            title="Entrada maliciosa (Path Traversal) em pacote ZIP/.synthproj",
                            detail=f"Caminho perigoso: {nm[:120]}", file=rel, cwe="CWE-22",
                            remediation="Descartar o arquivo imediatamente.",
                        )
                    total_uncomp += max(0, info.file_size)
                    if info.compress_size > 0 and (info.file_size / info.compress_size) > MAX_ZIP_RATIO and info.file_size > 1_000_000:
                        self.add_finding(
                            rule_id="SEC-ZIP-BOMB", pillar="SEC", severity="HIGH",
                            title="Razão de compressão anômala em ZIP (risco Zip-Bomb)",
                            detail=f"{nm[:80]} ({info.file_size}B / {info.compress_size}B)",
                            file=rel, cwe="CWE-409", remediation="Rejeitar pacote suspeito.",
                        )
                if total_uncomp > MAX_ZIP_UNCOMPRESSED:
                    self.add_finding(
                        rule_id="SEC-ZIP-SIZE", pillar="SEC", severity="MEDIUM",
                        title=f"Pacote `.synthproj` excede cota descompactada ({total_uncomp // (1024*1024)} MB)",
                        detail="Risco de exaustão de memória/disco.", file=rel, cwe="CWE-400",
                        remediation="Reduzir anexos embutidos.",
                    )
        except Exception as exc:
            self.add_finding(
                rule_id="CON-ZIP-BAD", pillar="CON", severity="MEDIUM",
                title="Pacote ZIP/.synthproj corrompido ou ilegível",
                detail=str(exc), file=rel, cwe="CWE-20", remediation="Verificar integridade do pacote.",
            )

    def _audit_repo_governance(self, runtime_env: dict[str, Any]) -> None:
        # 1. .gitignore
        gi = self.root / ".gitignore"
        if not gi.exists():
            self.add_finding(
                rule_id="ZTR-GI-MISS", pillar="ZTR", severity="HIGH",
                title="`.gitignore` ausente na raiz do projeto",
                detail="Risco alto de vazar `.venv`, `.env`, chaves privadas e backups ao GitHub.",
                file=".gitignore", cwe="CWE-538",
                remediation="Criar `.gitignore` cobrindo `.venv/`, `build/`, `dist/`, `.patch_backups/`, `.env`, `*.pem`, `*.key`.",
            )
        else:
            gtxt = gi.read_text(encoding="utf-8", errors="ignore")
            missing = [pat for pat in REQUIRED_GITIGNORE if pat not in gtxt]
            if missing:
                self.add_finding(
                    rule_id="ZTR-GI-GAP", pillar="ZTR", severity="MEDIUM",
                    title=f"Padrões sensíveis ausentes no `.gitignore`: {', '.join(missing)}",
                    detail="Arquivos sensíveis ou artefatos locais podem acabar comitados.",
                    file=".gitignore", cwe="CWE-538",
                    remediation=f"Acrescentar no `.gitignore`: {' '.join(missing)}",
                )

        # 2. Consistência de APP_VERSION
        uniq_vers = set(self._app_versions.values())
        if len(uniq_vers) > 1:
            detail = " | ".join(f"{k}={v}" for k, v in sorted(self._app_versions.items()))
            self.add_finding(
                rule_id="CON-VER-DRIFT", pillar="CON", severity="MEDIUM",
                title=f"Divergência de versões no repositório: {sorted(uniq_vers)}",
                detail=detail, cwe="CWE-1104",
                remediation="Alinhar `APP_VERSION` / `__version__` / `pyproject.toml`.",
            )

        # 3. Imports internos quebrados
        src_dir = self.root / "src"
        for rel, ln, mod in self._internal_imports:
            parts = mod.split(".")
            cand_py = src_dir.joinpath(*parts).with_suffix(".py")
            cand_pkg = src_dir.joinpath(*parts) / "__init__.py"
            if src_dir.exists() and not cand_py.exists() and not cand_pkg.exists():
                self.add_finding(
                    rule_id="CON-IMP-MISS", pillar="CON", severity="HIGH",
                    title=f"Import interno sem módulo correspondente: `{mod}`",
                    detail="Pode gerar ModuleNotFoundError em tempo de execução.",
                    file=rel, line=ln, cwe="CWE-1051",
                    remediation="Corrigir caminho do import ou restaurar o módulo.",
                )

        # 4. Arquivos duplicados (mesmo conteúdo SHA-256) dentro de src/
        for digest, paths in self._hash_groups.items():
            src_dups = [p for p in paths if p.startswith("src/") and not p.endswith("/__init__.py")]
            if len(src_dups) > 1:
                self.add_finding(
                    rule_id="CON-DUP-SHA", pillar="CON", severity="LOW",
                    title=f"Arquivos duplicados idênticos em `src/` ({digest[:10]})",
                    detail=", ".join(src_dups), file=src_dups[0], cwe="CWE-1041",
                    remediation="Remover duplicata ou unificar módulo.",
                )

        # 5. Interoperabilidade Python <-> Lua
        lua_dir = self.root / "src" / "synth_prompt" / "lua"
        disk_lua = {p.stem for p in lua_dir.glob("*.lua")} if lua_dir.is_dir() else set()
        for mod in self._lua_modules_declared:
            if mod in disk_lua:
                self._interop.append(InteropItem("LUA_MOD", "lua_bridge.py", f"lua/{mod}.lua", "OK", f"{len(self._lua_funcs_defined.get(mod, set()))} funções exportadas"))
            else:
                self._interop.append(InteropItem("LUA_MOD", "lua_bridge.py", f"lua/{mod}.lua", "FAIL", "Arquivo .lua ausente"))
                self.add_finding(
                    rule_id="INT-LUA-MISS", pillar="INT", severity="CRITICAL",
                    title=f"Módulo Lua declarado em `lua_bridge.py` ausente: `{mod}.lua`",
                    detail="Runtime Lua falhará no boot.", file="src/synth_prompt/core/lua_bridge.py",
                    cwe="CWE-754", remediation=f"Criar `src/synth_prompt/lua/{mod}.lua` ou remover da lista.",
                )
        for orphan in sorted(disk_lua - set(self._lua_modules_declared)):
            if self._lua_modules_declared:
                self._interop.append(InteropItem("LUA_ORPHAN", f"lua/{orphan}.lua", "lua_bridge.py", "WARN", "Não carregado no boot"))
                self.add_finding(
                    rule_id="INT-LUA-ORPH", pillar="INT", severity="LOW",
                    title=f"Módulo Lua órfão não carregado: `{orphan}.lua`",
                    detail="Presente em disco mas ausente na tupla de carregamento de `lua_bridge.py`.",
                    file=f"src/synth_prompt/lua/{orphan}.lua",
                    remediation="Registrar em `lua_bridge.py` ou arquivar.",
                )
        for rel, ln, mod, fn in self._lua_calls_found:
            defined = self._lua_funcs_defined.get(mod)
            if defined is None:
                self._interop.append(InteropItem("LUA_CALL", f"{rel}:{ln}", f"{mod}.{fn}", "FAIL", "Módulo inexistente"))
                self.add_finding(
                    rule_id="INT-LUA-CALL", pillar="INT", severity="HIGH",
                    title=f"Chamada para módulo Lua inexistente: `{mod}.{fn}()`",
                    detail="Contrato quebrado Python ↔ Lua.", file=rel, line=ln,
                    remediation="Alinhar nome do módulo em `lua_bridge.py` / chamada Python.",
                )
            elif fn not in defined:
                self._interop.append(InteropItem("LUA_CALL", f"{rel}:{ln}", f"{mod}.{fn}", "FAIL", "Função ausente"))
                self.add_finding(
                    rule_id="INT-LUA-FUNC", pillar="INT", severity="HIGH",
                    title=f"Chamada para função Lua inexistente: `{mod}.{fn}()`",
                    detail=f"Exportadas em `{mod}.lua`: {sorted(defined) or '(nenhuma)'}", file=rel, line=ln,
                    remediation="Implementar função ou corrigir nome na chamada.",
                )
            else:
                self._interop.append(InteropItem("LUA_CALL", f"{rel}:{ln}", f"{mod}.{fn}", "OK", "Contrato validado"))

        # 6. Contrato PyInstaller (.spec) <-> Lua/Lupa
        spec_files = sorted(self.root.glob("*.spec"))
        active_submods: list[str] = list(runtime_env.get("lupa_submodules") or [])
        for sf in spec_files:
            stxt = sf.read_text(encoding="utf-8", errors="ignore")
            if disk_lua:
                if "synth_prompt/lua" in stxt or "synth_prompt\\lua" in stxt:
                    self._interop.append(InteropItem("SPEC_DATA", sf.name, "synth_prompt/lua", "OK", "Scripts Lua incluídos"))
                else:
                    self._interop.append(InteropItem("SPEC_DATA", sf.name, "synth_prompt/lua", "FAIL", "Ausente em datas="))
                    self.add_finding(
                        rule_id="INT-SPEC-LUA", pillar="INT", severity="HIGH",
                        title=f"`{sf.name}` não empacota `src/synth_prompt/lua`",
                        detail="O executável PyInstaller subirá sem os módulos Lua.",
                        file=sf.name, remediation="Incluir `datas=[('src/synth_prompt/lua', 'synth_prompt/lua')]`.",
                    )
            if "lupa" in self._imported_third_party:
                if "'lupa'" in stxt or '"lupa"' in stxt:
                    self._interop.append(InteropItem("SPEC_IMP", sf.name, "lupa", "OK", "hiddenimport presente"))
                else:
                    self._interop.append(InteropItem("SPEC_IMP", sf.name, "lupa", "FAIL", "hiddenimport ausente"))
                    self.add_finding(
                        rule_id="INT-SPEC-LUPA", pillar="INT", severity="HIGH",
                        title=f"`{sf.name}` não declara `'lupa'` em `hiddenimports`",
                        detail="Executável compilado pode falhar ao importar Lua.",
                        file=sf.name, remediation="Adicionar `'lupa'` e o submódulo exato `lupa.luaXX`.",
                    )
                for sm in active_submods:
                    if sm not in stxt:
                        self._interop.append(InteropItem("SPEC_LUPA_VER", sf.name, sm, "WARN", "Submódulo instalado não citado no .spec"))
                        self.add_finding(
                            rule_id="INT-SPEC-VER", pillar="INT", severity="MEDIUM",
                            title=f"`{sf.name}` não lista o submódulo instalado `{sm}`",
                            detail=f"Runtime ativo: {runtime_env.get('lua_version')}.",
                            file=sf.name, remediation=f"Adicionar `'{sm}'` em `hiddenimports`.",
                        )

        # 7. SBOM: Dependências importadas vs declaradas
        for imp in sorted(self._imported_third_party):
            canonical = _norm_pkg(MODULE_NAME_IMPORT_MAP.get(imp, imp))
            decl = self._declared_deps.get(canonical)
            if decl is None:
                self._interop.append(InteropItem("DEP_DECL", f"import {imp}", "requirements/pyproject", "WARN", "Não declarada"))
                self.add_finding(
                    rule_id="INT-DEP-MISS", pillar="INT", severity="MEDIUM",
                    title=f"Dependência de terceiros não declarada: `{imp}`",
                    detail="Clones novos do repositório podem quebrar por dependência implícita.",
                    remediation=f"Adicionar `{canonical}` em `requirements.txt` ou `pyproject.toml`.",
                )
            else:
                self._interop.append(InteropItem("DEP_DECL", f"import {imp}", f"{canonical}{decl}", "OK", "Declarada"))

        # 8. Git status read-only (arquivos sensíveis fora do .gitignore)
        ok, status_out = _safe_git_run(self.root, ["status", "--porcelain"])
        if ok and status_out:
            for line in status_out.splitlines():
                fname = line[3:].strip()
                if re.search(r"(\.env$|\.pem$|\.key$|id_rsa|\.patch_backups/)", fname):
                    self.add_finding(
                        rule_id="ZTR-GIT-SENS", pillar="ZTR", severity="CRITICAL",
                        title=f"Arquivo sensível visível no `git status`: `{fname}`",
                        detail="Risco iminente de vazamento no próximo `git add .`.",
                        file=fname, cwe="CWE-538",
                        remediation="Mover para `.gitignore` e verificar histórico Git.",
                    )

    def _compare_baseline(self) -> dict[str, Any]:
        if not self.baseline_path.exists():
            return {"status": "SEM_BASELINE", "added": [], "modified": [], "deleted": [], "baseline_date": ""}
        try:
            data = json.loads(self.baseline_path.read_text(encoding="utf-8"))
            old_hashes: dict[str, str] = dict(data.get("files") or {})
            added = sorted(set(self._file_hashes) - set(old_hashes))
            deleted = sorted(set(old_hashes) - set(self._file_hashes))
            modified = sorted(k for k in (set(self._file_hashes) & set(old_hashes)) if self._file_hashes[k] != old_hashes[k])
            for m in modified[:15]:
                self.add_finding(
                    rule_id="ZTR-INT-MOD", pillar="ZTR", severity="MEDIUM",
                    title=f"Drift SHA-256 desde baseline: `{m}`",
                    detail="Hash atual difere do último selo aprovado pelo Inquisidor.",
                    file=m, cwe="CWE-354", remediation="Revisar `git diff` e resselar baseline se legítimo.",
                    confidence="HIGH",
                )
            for d in deleted[:10]:
                self.add_finding(
                    rule_id="ZTR-INT-DEL", pillar="ZTR", severity="MEDIUM",
                    title=f"Arquivo removido desde baseline: `{d}`",
                    detail="Presente no selo anterior mas ausente agora.", file=d, cwe="CWE-354",
                    remediation="Confirmar remoção intencional.", confidence="HIGH",
                )
            return {
                "status": "DRIFT" if (added or modified or deleted) else "INTEGRO",
                "baseline_date": str(data.get("created_at", "")),
                "added": added,
                "modified": modified,
                "deleted": deleted,
            }
        except Exception as exc:
            return {"status": "ERRO_BASELINE", "error": str(exc), "added": [], "modified": [], "deleted": []}

    def _compute_metrics(self, duration_ms: float) -> dict[str, Any]:
        sev_counts = {k: 0 for k in SEVERITY_ORDER}
        pil_counts = {k: 0 for k in PILLAR_WEIGHTS}
        pil_penalties = {k: 0.0 for k in PILLAR_WEIGHTS}
        for f in self._findings:
            sev_counts[f.severity] = sev_counts.get(f.severity, 0) + 1
            pil_counts[f.pillar] = pil_counts.get(f.pillar, 0) + 1
            cf = CONFIDENCE_FACTOR.get(f.confidence, 0.75)
            pil_penalties[f.pillar] = pil_penalties.get(f.pillar, 0.0) + SEVERITY_PENALTY.get(f.severity, 0) * cf

        pillar_scores = {
            p: max(0, min(100, int(round(100.0 - pil_penalties.get(p, 0.0)))))
            for p in PILLAR_WEIGHTS
        }
        if self._interop:
            ok_cnt = sum(1 for i in self._interop if i.status == "OK")
            interop_ratio = round(100.0 * ok_cnt / len(self._interop), 1)
        else:
            interop_ratio = 100.0
        pillar_scores["REL"] = max(0, min(100, int(round(100.0 - (sev_counts["CRITICAL"] * 15 + sev_counts["HIGH"] * 6)))))

        overall = int(round(sum(pillar_scores[p] * w for p, w in PILLAR_WEIGHTS.items())))
        if sev_counts["CRITICAL"] > 0 or overall < 55:
            verdict, rank = "VETADO", "F"
        elif sev_counts["HIGH"] > 0 or overall < 75:
            verdict, rank = "QUARENTENA", "C"
        elif overall < 90:
            verdict, rank = "CONDICIONAL", "B"
        else:
            verdict = "APROVADO"
            rank = "S+" if (overall >= 97 and sev_counts["MEDIUM"] == 0) else "A"

        total_loc = sum(self._loc_by_lang.values())
        kloc = max(0.001, total_loc / 1000.0)
        return {
            "verdict": verdict,
            "rank": rank,
            "score": overall,
            "pillar_scores": pillar_scores,
            "severity_counts": sev_counts,
            "pillar_counts": pil_counts,
            "findings_total": len(self._findings),
            "findings_per_kloc": round(len(self._findings) / kloc, 2),
            "interop_ok_pct": interop_ratio,
            "files_audited": self._files_audited,
            "files_skipped": self._files_skipped,
            "loc_total": total_loc,
            "loc_by_lang": dict(self._loc_by_lang),
            "duration_ms": round(duration_ms, 1),
        }

    def run(self) -> AuditReport:
        t0 = time.perf_counter()
        runtime_env = self._collect_runtime_env()
        files = self._iter_files()

        for p in files:
            rel = str(p.relative_to(self.root)).replace(os.sep, "/")
            try:
                st = p.stat()
            except OSError:
                self._files_skipped += 1
                continue

            if (st.st_mode & stat.S_IWOTH) != 0 and p.suffix in (".py", ".lua", ".sh", ".spec"):
                self.add_finding(
                    rule_id="ZTR-PERM-OTH", pillar="ZTR", severity="HIGH",
                    title="Arquivo executável/código com permissão world-writable",
                    detail=f"Modo atual: {oct(stat.S_IMODE(st.st_mode))}", file=rel, cwe="CWE-732",
                    remediation="Executar `chmod o-w` no arquivo.",
                )

            if p.name in (".env", "id_rsa", "id_ed25519") or p.suffix in (".pem", ".key", ".p12", ".pfx"):
                self.add_finding(
                    rule_id="SEC-SENS-FILE", pillar="SEC", severity="HIGH",
                    title=f"Arquivo potencialmente sensível encontrado: `{rel}`",
                    detail="Garantir que esteja no `.gitignore` e com permissão `0o600`.",
                    file=rel, cwe="CWE-538", remediation="Restringir permissão e excluir do Git.",
                )
                self._files_skipped += 1
                continue

            if p.suffix == ".synthproj":
                self._inspect_zip_safe(p, rel)
                self._files_audited += 1
                continue

            if st.st_size > MAX_FILE_BYTES:
                self._files_skipped += 1
                continue

            if p.suffix in (".py", ".lua", ".json", ".toml", ".txt", ".spec", ".yml", ".yaml", ".md", ".sh", ".cfg", ".ini") or p.name == ".gitignore":
                try:
                    raw_hash = _sha256_file(p)
                    self._file_hashes[rel] = raw_hash
                    self._hash_groups.setdefault(raw_hash, []).append(rel)
                    text = p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    self.add_finding(
                        rule_id="CON-ENC-UTF8", pillar="CON", severity="MEDIUM",
                        title="Arquivo texto fora do padrão UTF-8",
                        detail="Risco de comportamento inconsistente entre Linux/Windows.",
                        file=rel, cwe="CWE-176", remediation="Converter para UTF-8 sem BOM.",
                    )
                    self._files_skipped += 1
                    continue
                except OSError:
                    self._files_skipped += 1
                    continue

                self._files_audited += 1
                self._scan_text_hygiene_and_secrets(rel, text)

                if p.suffix == ".py":
                    self._audit_python(p, rel, text)
                elif p.suffix == ".lua":
                    self._audit_lua(p, rel, text)
                elif p.suffix in (".json", ".toml") or p.name.startswith("requirements"):
                    self._audit_config_file(p, rel, text)
                else:
                    self._loc_by_lang["other"] += len(text.splitlines())

        self._audit_repo_governance(runtime_env)
        bdiff = self._compare_baseline()

        self._findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.pillar, f.file, f.line))
        duration_ms = (time.perf_counter() - t0) * 1000.0
        metrics = self._compute_metrics(duration_ms)

        sbom = [
            {
                "package": pkg,
                "version_spec": ver,
                "pinned_exact": "==" in ver,
            }
            for pkg, ver in sorted(self._declared_deps.items())
        ]

        report = AuditReport(
            schema=REPORT_SCHEMA,
            engine_version=ENGINE_VERSION,
            generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            root=str(self.root),
            profile=self.profile,
            metrics=metrics,
            findings=self._findings,
            interop=self._interop,
            sbom=sbom,
            file_hashes=self._file_hashes,
            baseline_diff=bdiff,
            runtime_env=runtime_env,
        )
        canonical = json.dumps(report.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
        report.self_digest_sha256 = hashlib.sha256(canonical).hexdigest()
        return report


def audit_payload(text: str, profile: str = "PARANOICO") -> AuditReport:
    """Audita um prompt/payload arbitrário (injeção, segredos, PII/CPF, Unicode bidi, XML balanceado, contradições)."""
    t0 = time.perf_counter()
    eng = InquisitorEngine(root=resolve_default_project_root(), profile=profile)
    lines = text.splitlines()

    if not text.strip():
        eng.add_finding(
            rule_id="ZTR-PAY-EMPTY", pillar="ZTR", severity="LOW",
            title="Payload vazio", detail="Nenhum conteúdo para auditar.",
        )
    else:
        for idx, line in enumerate(lines, start=1):
            if TROJAN_UNICODE_RE.search(line):
                eng.add_finding(
                    rule_id="ZTR-UNI-001", pillar="ZTR", severity="HIGH",
                    title="Unicode invisível/bidi no prompt",
                    detail="Possível ofuscação ou smuggling de instruções.",
                    file="payload", line=idx, cwe="CWE-1007", evidence=_sanitize_line_secrets(line),
                    remediation="Limpar caracteres invisíveis antes de enviar ao modelo.",
                )
            for rid, sev, title, rx in SECRET_RULES:
                m = rx.search(line)
                if m:
                    eng.add_finding(
                        rule_id=rid, pillar="SEC", severity=sev, title=f"{title} (no payload)",
                        detail="Não envie credenciais em prompts para LLMs externos.",
                        file="payload", line=idx, cwe="CWE-798", evidence=_redact(m.group(0)),
                        remediation="Remover/mascarar antes de copiar ou enviar.",
                    )
            for rid, sev, title, rx in INJECTION_RULES:
                if rx.search(line):
                    eng.add_finding(
                        rule_id=rid, pillar="ZTR", severity=sev, title=title,
                        detail="Padrão típico de prompt injection ou exfiltração.",
                        file="payload", line=idx, cwe="CWE-74", evidence=_sanitize_line_secrets(line),
                        remediation="Sanitizar/delimitar dados não confiáveis.",
                    )
            for m_cpf in CPF_RE.finditer(line):
                if _is_valid_cpf(m_cpf.group(1)):
                    eng.add_finding(
                        rule_id="ZTR-PII-CPF", pillar="SEC", severity="HIGH",
                        title="CPF válido detectado no payload (PII)",
                        detail="Dígitos verificadores módulo-11 válidos.",
                        file="payload", line=idx, cwe="CWE-359", evidence=_redact(m_cpf.group(1), keep=2),
                        remediation="Anonimizar CPF antes de enviar.",
                    )
            for m_em in EMAIL_RE.finditer(line):
                if not re.search(r"@(example\.com|test\.local)$", m_em.group(0), re.I):
                    eng.add_finding(
                        rule_id="ZTR-PII-EMAIL", pillar="ZTR", severity="LOW",
                        title="E-mail literal detectado no payload",
                        detail="Verifique se há exposição indevida de PII.",
                        file="payload", line=idx, cwe="CWE-359", evidence=_redact(m_em.group(0), keep=2),
                        remediation="Substituir por marcador neutro se desnecessário.", confidence="MEDIUM",
                    )
            m_lp = LOCAL_PATH_RE.search(line)
            if m_lp:
                eng.add_finding(
                    rule_id="ZTR-PATH-LOC", pillar="ZTR", severity="LOW",
                    title="Caminho absoluto local exposto no payload",
                    detail="Vaza nome de usuário e estrutura do host.",
                    file="payload", line=idx, cwe="CWE-200", evidence=m_lp.group(1)[:80],
                    remediation="Usar caminhos relativos quando compartilhar prompts.",
                )
            m_ip = PRIVATE_IP_RE.search(line)
            if m_ip:
                eng.add_finding(
                    rule_id="ZTR-NET-IP", pillar="ZTR", severity="LOW",
                    title="Endereço IP privado (RFC1918) no payload",
                    detail="Expõe topologia de rede interna.",
                    file="payload", line=idx, cwe="CWE-200", evidence=m_ip.group(1),
                    remediation="Mascarar IP antes de compartilhar.",
                )

        # Verificação de balanceamento de tags XML simples
        tag_stack: list[tuple[str, int]] = []
        for idx, line in enumerate(lines, start=1):
            for tm in re.finditer(r"<(/?)([a-zA-Z][a-zA-Z0-9_\-]*)(?:\s[^>]*)?(/?)>", line):
                closing, tname, selfclose = tm.group(1) == "/", tm.group(2).lower(), tm.group(3) == "/"
                if selfclose or tname in ("br", "hr", "img", "meta", "input"):
                    continue
                if not closing:
                    tag_stack.append((tname, idx))
                elif tag_stack and tag_stack[-1][0] == tname:
                    tag_stack.pop()
                else:
                    eng.add_finding(
                        rule_id="CON-XML-BAL", pillar="CON", severity="MEDIUM",
                        title=f"Tag XML desbalanceada: `</{tname}>`",
                        detail="Estrutura mal fechada reduz aderência do modelo.",
                        file="payload", line=idx, cwe="CWE-20",
                        remediation=f"Corrigir fechamento correspondente de `{tname}`.",
                    )
        for unclosed, uln in tag_stack[:5]:
            eng.add_finding(
                rule_id="CON-XML-OPEN", pillar="CON", severity="MEDIUM",
                title=f"Tag XML aberta sem fechamento: `<{unclosed}>`",
                detail="Pode causar vazamento semântico entre seções do prompt.",
                file="payload", line=uln, cwe="CWE-20",
                remediation=f"Fechar com `</{unclosed}>`.",
            )

        # Detecção simples de diretivas contraditórias
        low = text.lower()
        if ("zero prosa" in low or "exclusivamente em listas" in low) and ("ensaio longo" in low or "parágrafos longos" in low):
            eng.add_finding(
                rule_id="CON-CONTRA-FMT", pillar="CON", severity="MEDIUM",
                title="Contradição de formato detectada no prompt",
                detail="Combina restrição de listas puras com solicitação de parágrafos longos.",
                file="payload", line=1, remediation="Resolver conflito antes da inferência.",
            )

    eng._loc_by_lang["other"] = len(lines)
    eng._files_audited = 1
    eng._findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.line))
    metrics = eng._compute_metrics((time.perf_counter() - t0) * 1000.0)
    rep = AuditReport(
        schema=REPORT_SCHEMA, engine_version=ENGINE_VERSION,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        root="payload://in-memory", profile=eng.profile, metrics=metrics, findings=eng._findings,
    )
    canonical = json.dumps(rep.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
    rep.self_digest_sha256 = hashlib.sha256(canonical).hexdigest()
    return rep


def save_baseline(report: AuditReport, path: Path) -> Path:
    payload = {
        "schema": BASELINE_SCHEMA,
        "created_at": report.generated_at,
        "root": report.root,
        "verdict": report.metrics.get("verdict"),
        "score": report.metrics.get("score"),
        "files": dict(sorted(report.file_hashes.items())),
    }
    _atomic_write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n", mode=0o600)
    return path


def export_json(report: AuditReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


def export_markdown(report: AuditReport, max_findings: int = 80) -> str:
    m = report.metrics
    sc = m["severity_counts"]
    ps = m["pillar_scores"]
    lines = [
        f"# ⚖️ O Grande Inquisidor — Relatório Zero-Trust (`{m['verdict']}`)",
        "",
        f"- **Alvo:** `{report.root}`",
        f"- **Perfil:** `{report.profile}` | **Versão do Motor:** `{report.engine_version}`",
        f"- **Data (UTC):** `{report.generated_at}`",
        f"- **Veredito:** **{m['verdict']}** | **Score:** **{m['score']}/100** | **Rank:** **{m['rank']}**",
        f"- **Digest SHA-256:** `{report.self_digest_sha256[:24]}…`",
        f"- **Escopo:** {m['files_audited']} arquivos ({m['loc_total']} LOC) em {m['duration_ms']} ms | Densidade: `{m['findings_per_kloc']}`/KLOC",
        "",
        "## Pilares (0–100)",
        "",
        "| Pilar | Score | Achados |",
        "| :--- | :---: | :---: |",
        f"| SEC — Segurança & Zero-Trust (35%) | **{ps['SEC']}** | {m['pillar_counts']['SEC']} |",
        f"| CON — Consistência (20%) | **{ps['CON']}** | {m['pillar_counts']['CON']} |",
        f"| INT — Interoperabilidade (20%) | **{ps['INT']}** | {m['pillar_counts']['INT']} |",
        f"| ZTR — Zero-Trust & Cadeia (15%) | **{ps['ZTR']}** | {m['pillar_counts']['ZTR']} |",
        f"| REL — Governança & Métricas (10%) | **{ps['REL']}** | {m['pillar_counts']['REL']} |",
        "",
        f"**Severidades:** CRITICAL=`{sc['CRITICAL']}` · HIGH=`{sc['HIGH']}` · MEDIUM=`{sc['MEDIUM']}` · LOW=`{sc['LOW']}` · INFO=`{sc['INFO']}`",
        f"**Interoperabilidade OK:** `{m['interop_ok_pct']}%` | **Baseline:** `{report.baseline_diff.get('status', 'N/A')}`",
        "",
        "## Achados Prioritários",
        "",
    ]
    if not report.findings:
        lines.append("_Nenhum achado para o perfil selecionado._")
    else:
        lines.append("| Sev | Pilar | Regra | Local | Título | Remediação |")
        lines.append("| :--- | :---: | :--- | :--- | :--- | :--- |")
        for f in report.findings[:max_findings]:
            loc = f"{f.file}:{f.line}" if f.file else "-"
            lines.append(f"| **{f.severity}** | `{f.pillar}` | `{f.rule_id}` | `{loc}` | {f.title.replace('|', '/')} | {f.remediation.replace('|', '/')} |")
        if len(report.findings) > max_findings:
            lines.append(f"\n_... +{len(report.findings) - max_findings} achados omitidos no Markdown (use export JSON/SARIF completo)._")
    return "\n".join(lines) + "\n"


def export_sarif(report: AuditReport) -> str:
    rules_map: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    lvl_map = {"CRITICAL": "error", "HIGH": "error", "MEDIUM": "warning", "LOW": "note", "INFO": "note"}
    for f in report.findings:
        if f.rule_id not in rules_map:
            rules_map[f.rule_id] = {
                "id": f.rule_id,
                "name": f.rule_id,
                "shortDescription": {"text": f.title},
                "help": {"text": f.remediation or f.detail},
                "properties": {"pillar": f.pillar, "cwe": f.cwe},
            }
        results.append({
            "ruleId": f.rule_id,
            "level": lvl_map.get(f.severity, "note"),
            "message": {"text": f"{f.title} — {f.detail}"},
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": f.file or "project"},
                    "region": {"startLine": max(1, f.line), "startColumn": max(1, f.col)},
                }
            }],
        })
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "O Grande Inquisidor (SYNTH-PROMPT)",
                    "version": report.engine_version,
                    "rules": list(rules_map.values()),
                }
            },
            "results": results,
        }],
    }
    return json.dumps(sarif, indent=2, ensure_ascii=False) + "\n"


def export_html(report: AuditReport) -> str:
    """Gera HTML autocontido offline com escape estrito contra XSS."""
    e = lambda v: html.escape(str(v), quote=True)
    m = report.metrics
    sc = m["severity_counts"]
    vcolor = {"APROVADO": "#10b981", "CONDICIONAL": "#f59e0b", "QUARENTENA": "#f97316", "VETADO": "#ef4444"}.get(m["verdict"], "#94a3b8")
    pbar_html = []
    for pid, pscore in m["pillar_scores"].items():
        pcol = "#10b981" if pscore >= 85 else ("#f59e0b" if pscore >= 65 else "#ef4444")
        pbar_html.append(
            f"<div class='pcard'><div class='ptop'><span>{e(pid)}</span><b>{pscore}/100</b></div>"
            f"<div class='track'><div class='fill' style='width:{pscore}%;background:{pcol}'></div></div></div>"
        )
    rows_html = []
    for f in report.findings:
        scol = {"CRITICAL": "#ef4444", "HIGH": "#f97316", "MEDIUM": "#f59e0b", "LOW": "#38bdf8", "INFO": "#94a3b8"}.get(f.severity, "#94a3b8")
        loc = f"{f.file}:{f.line}" if f.file else "-"
        rows_html.append(
            f"<tr><td><span class='badge' style='border-color:{scol};color:{scol}'>{e(f.severity)}</span></td>"
            f"<td>{e(f.pillar)}</td><td><code>{e(f.rule_id)}</code></td><td><code>{e(f.cwe or '-')}</code></td>"
            f"<td><code>{e(loc)}</code></td><td><b>{e(f.title)}</b><div class='sub'>{e(f.remediation)}</div></td></tr>"
        )
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>O Grande Inquisidor — {e(m['verdict'])}</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;background:#07111f;color:#e2e8f0;margin:0;padding:24px}}
.hdr{{display:flex;justify-content:space-between;align-items:center;border:1px solid #1e3a5f;background:#0e1f38;padding:16px 20px;border-radius:10px}}
.verdict{{font-weight:900;font-size:20px;padding:6px 14px;border:2px solid {vcolor};color:{vcolor};border-radius:8px}}
.grid{{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:16px 0}}
.pcard{{background:#0e1f38;border:1px solid #1e3a5f;border-radius:8px;padding:10px}}
.ptop{{display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px}}
.track{{height:8px;background:#040b1a;border-radius:4px;overflow:hidden}}.fill{{height:8px;border-radius:4px}}
.meta{{color:#94a3b8;font-size:12px;margin:8px 0 16px}}
table{{width:100%;border-collapse:collapse;background:#0e1f38;border-radius:8px;overflow:hidden;font-size:13px}}
th,td{{padding:8px 10px;border-bottom:1px solid #1e3a5f;text-align:left;vertical-align:top}}
th{{background:#0a1729;color:#7dd3fc}}.sub{{color:#94a3b8;font-size:11px;margin-top:3px}}
.badge{{border:1px solid;padding:1px 6px;border-radius:4px;font-weight:800;font-size:11px}}
code{{font-family:ui-monospace,monospace;font-size:12px;color:#cbd5e1}}
</style></head><body>
<div class="hdr"><div><h1 style="margin:0;font-size:20px">⚖️ O Grande Inquisidor — Auditoria Zero-Trust</h1>
<div class="meta">Alvo: {e(report.root)} · Perfil: {e(report.profile)} · UTC: {e(report.generated_at)}</div></div>
<div class="verdict">{e(m['verdict'])} · {m['score']}/100 ({e(m['rank'])})</div></div>
<div class="grid">{''.join(pbar_html)}</div>
<div class="meta">CRITICAL: {sc['CRITICAL']} · HIGH: {sc['HIGH']} · MEDIUM: {sc['MEDIUM']} · LOW: {sc['LOW']} · INFO: {sc['INFO']} | Arquivos: {m['files_audited']} ({m['loc_total']} LOC) | Interop: {m['interop_ok_pct']}% | Digest: {e(report.self_digest_sha256[:24])}…</div>
<table><thead><tr><th>Sev</th><th>Pilar</th><th>Regra</th><th>CWE</th><th>Local</th><th>Achado / Remediação</th></tr></thead>
<tbody>{''.join(rows_html) if rows_html else '<tr><td colspan="6">Nenhum achado registrado.</td></tr>'}</tbody></table>
</body></html>
"""


def write_report_file(report: AuditReport, path: Path, fmt: str) -> Path:
    fmt_u = fmt.upper()
    if fmt_u == "JSON":
        content = export_json(report)
    elif fmt_u == "SARIF":
        content = export_sarif(report)
    elif fmt_u == "HTML":
        content = export_html(report)
    else:
        content = export_markdown(report)
    _atomic_write_text(path, content, mode=0o600)
    return path


def _cli_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="O Grande Inquisidor — Auditoria Zero-Trust")
    parser.add_argument("--root", type=Path, default=resolve_default_project_root(), help="Diretório raiz do projeto")
    parser.add_argument("--profile", choices=PROFILES, default="PARANOICO")
    parser.add_argument("--format", choices=("md", "json", "sarif", "html"), default="md")
    parser.add_argument("--output", type=Path, default=None, help="Salvar relatório neste caminho")
    parser.add_argument("--seal-baseline", type=Path, default=None, help="Salvar baseline SHA-256")
    parser.add_argument("--baseline", type=Path, default=None, help="Comparar contra este baseline SHA-256")
    parser.add_argument("--strict", action="store_true", help="Falha (exit 1) se houver HIGH/MEDIUM")
    args = parser.parse_args(argv)

    rep = InquisitorEngine(root=args.root, profile=args.profile, baseline_path=args.baseline).run()
    if args.seal_baseline:
        save_baseline(rep, args.seal_baseline)
        print(f"[BASELINE] Selado em {args.seal_baseline} ({len(rep.file_hashes)} arquivos)")
    if args.output:
        write_report_file(rep, args.output, args.format)
        print(f"[RELATÓRIO] Gravado em {args.output} (SHA-256={rep.self_digest_sha256[:16]}…)")
    else:
        print(export_markdown(rep) if args.format == "md" else (export_json(rep) if args.format == "json" else (export_sarif(rep) if args.format == "sarif" else export_html(rep))))

    sc = rep.metrics["severity_counts"]
    if sc["CRITICAL"] > 0 or rep.metrics["verdict"] == "VETADO":
        return 2
    if args.strict and (sc["HIGH"] > 0 or sc["MEDIUM"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli_main())
