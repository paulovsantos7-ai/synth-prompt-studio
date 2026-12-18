#!/usr/bin/env python3
"""
commit.py — Automatiza git add, commit e push para o projeto synth-prompt.
Uso:
    python commit.py [mensagem]
    python commit.py -m "msg" [--all] [--dry-run] [--no-push] [--push-only] [-y] [--branch NOME]
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------

GIT_TIMEOUT = 120  # segundos (M2)

# Nomes exatos (na raiz) que NÃO devem ser commitados por engano.
SUSPICIOUS_BASENAMES = {
    "argparse", "dataclasses", "hashlib", "json",
    "os", "sys", "re", "time", "typing", "pathlib",
}
SUSPICIOUS_REPORTS = {"inquisitor_report.md"}
IGNORE_PATTERNS = ("*.pyc", "__pycache__/*", "*.log", ".DS_Store")

# M1: valida nome de branch (regra do git check-ref-format simplificada)
_BRANCH_RE = re.compile(r"^(?!-)(?!.*\.\.)(?!.*[/.]$)[A-Za-z0-9._/-]+$")

# M5: remove sequências ANSI/OSC antes de imprimir
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")


def _safe(text: str) -> str:
    return _ANSI_RE.sub("", text)


def run(cmd, *, check=True, capture=False, timeout=GIT_TIMEOUT):
    print(f"$ {_safe(' '.join(cmd))}")
    return subprocess.run(
        cmd, cwd=REPO_ROOT, check=check, text=True,
        capture_output=capture, timeout=timeout, shell=False,
    )


def _repo_root() -> Path:
    # B1: usa git para achar o root real do repo
    res = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        text=True, capture_output=True, shell=False, timeout=GIT_TIMEOUT,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "não é um repositório git")
    return Path(res.stdout.strip()).resolve()


REPO_ROOT = _repo_root()


def git_status_porcelain() -> list[tuple[str, str]]:
    res = run(["git", "status", "--porcelain"], capture=True)
    out = []
    for line in res.stdout.splitlines():
        if len(line) < 4:
            continue
        status = line[:2].strip() or "?"
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        out.append((status, path))
    return out


def is_suspicious(path: str) -> bool:
    p = Path(path)
    # M1: filtra por basename exato (arquivos bogus estão na raiz) e por padrão
    if p.name in SUSPICIOUS_BASENAMES and p.parent == Path("."):
        return True
    if p.name in SUSPICIOUS_REPORTS:
        return True
    if any(p.match(pat) for pat in IGNORE_PATTERNS):
        return True
    return False


def git_branch() -> str:
    res = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture=True)
    return res.stdout.strip()


def has_upstream() -> bool:
    res = run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        check=False, capture=True,
    )
    if res.returncode not in (0, 128):
        # B4: 128 = sem upstream; outros códigos = erro real
        raise RuntimeError(f"git rev-parse falhou: {res.stderr.strip()}")
    return res.returncode == 0


def has_staged() -> bool:
    return run(["git", "diff", "--cached", "--quiet"], check=False).returncode != 0


def validate_branch(name: str) -> str:
    # A1: impede "--force", "--delete", etc.
    if not _BRANCH_RE.match(name) or name.startswith("-"):
        raise SystemExit(f"❌ Nome de branch inválido: {name!r}")
    return name


def push_branch(branch: str, *, dry_run: bool) -> None:
    branch = validate_branch(branch)
    # A1: refspec qualificado — impossível virar flag do git
    refspec = f"refs/heads/{branch}:refs/heads/{branch}"
    if has_upstream():
        cmd = ["git", "push", "origin", refspec]
    else:
        cmd = ["git", "push", "--set-upstream", "origin", refspec]
    if dry_run:
        print("DRY-RUN:", _safe(" ".join(cmd)))
        return
    run(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Automatiza add/commit/push")
    parser.add_argument("message", nargs="?", help="Mensagem de commit")
    parser.add_argument("-m", "--message", dest="message_opt")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--push-only", action="store_true")
    parser.add_argument("--branch", default=None)
    parser.add_argument("--yes", "-y", action="store_true")
    args = parser.parse_args()

    if not shutil.which("git"):  # M4
        print("❌ git não encontrado no PATH.")
        return 2

    if args.push_only:
        branch = validate_branch(args.branch or git_branch())  # A1
        push_branch(branch, dry_run=args.dry_run)
        return 0

    entries = git_status_porcelain()
    if not entries:
        print("Nada para commitar. Working tree limpo.")
        return 0

    suspicious, to_add = [], []
    for status, path in entries:
        (suspicious if is_suspicious(path) else to_add).append((status, path))

    if suspicious and not args.all:
        print("\n⚠️  Arquivos suspeitos IGNORADOS (use --all para incluí-los):")
        for status, path in suspicious:
            print(f"    {status}  {_safe(path)}")
        print()

    # A2: --all exige confirmação mesmo com -y
    if args.all and suspicious:
        print("⚠️  --all ativado: arquivos suspeitos SERÃO commitados:")
        for status, path in suspicious:
            print(f"    {status}  {_safe(path)}")
        resp = input("Confirma mesmo assim? [s/N] ").strip().lower()
        if resp not in ("s", "sim", "y", "yes"):
            print("Cancelado.")
            return 1

    if not to_add:
        print("Nenhum arquivo válido para commitar.")
        return 1

    print(f"📦 Arquivos que serão adicionados ({len(to_add)}):")
    for status, path in to_add:
        print(f"    {status}  {_safe(path)}")
    print()

    if not args.yes:
        if input("Confirma o 'git add'? [s/N] ").strip().lower() not in (
            "s", "sim", "y", "yes"
        ):
            print("Cancelado.")
            return 1

    # M3: add atômico + rollback em falha
    paths = [path for _, path in to_add]
    add_cmd = ["git", "add", "--", *paths]
    if args.dry_run:
        print("DRY-RUN:", _safe(" ".join(add_cmd)))
        return 0
    try:
        run(add_cmd)
    except subprocess.CalledProcessError:
        print("❌ git add falhou; limpando staging...")
        run(["git", "reset", "--", *paths], check=False)
        return 1

    message = args.message or args.message_opt
    if not message:
        message = input("\n💬 Mensagem de commit: ").strip()
    if not message:
        print("❌ Mensagem vazia.")
        return 1

    commit_cmd = ["git", "commit", "-m", message]
    if args.dry_run:
        print("DRY-RUN:", _safe(" ".join(commit_cmd)))
        return 0

    if not has_staged():
        print("Nada staged para commitar.")
        return 1

    try:
        run(commit_cmd)
    except subprocess.CalledProcessError:
        print("❌ Commit falhou.")
        return 1

    print("\n✅ Commit realizado com sucesso.")

    if args.no_push:
        print("⏭️  Push pulado (--no-push).")
        return 0

    branch = validate_branch(args.branch or git_branch())
    if branch in ("HEAD", "(detached)"):
        print("⚠️  HEAD destacado; pulando push.")
        return 0

    try:
        push_branch(branch, dry_run=False)
        print(f"\n🚀 Push para origin/{branch} concluído.")
    except subprocess.CalledProcessError:
        print(f"❌ Push para origin/{branch} falhou.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
