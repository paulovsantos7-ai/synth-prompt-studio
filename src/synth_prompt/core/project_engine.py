"""Persistência de Projetos (.synthproj / .json), SavePoints (Checkpoints) e Recentes (v1.1.0)."""
from __future__ import annotations

import json
import time
import zipfile
from pathlib import Path
from typing import Any

PROJECT_SCHEMA = "synth-prompt-project/v1.1"
CONFIG_DIR = Path.home() / ".config" / "synth-prompt"
RECENT_PROJECTS_FILE = CONFIG_DIR / "recent_projects.json"
DEFAULT_PROJECTS_DIR = Path.home() / "synth-prompt-projects"
MAX_PROJECT_JSON_BYTES = 8 * 1024 * 1024
MAX_RECENT_PROJECTS = 10


def _sanitize_project_name(name: str) -> str:
    cleaned = "".join(ch if (ch.isalnum() or ch in "-_ ") else "_" for ch in name.strip())
    return cleaned.strip().replace(" ", "_") or "Projeto_Synth"


def build_project_markdown(payload: dict[str, Any], prompt_text: str) -> str:
    meta = payload.get("meta", {})
    name = meta.get("project_name", "Projeto_Synth")
    taxon_id = payload.get("active_taxon_id", "desconhecido")
    updated = meta.get("updated_at", "")
    notes = str(payload.get("project_notes", "")).strip()
    checkpoints = payload.get("checkpoints", [])
    ep = payload.get("epistemic_state", {})
    active_axes = [
        k.upper() for k, v in dict(ep.get("axes", {})).items()
        if isinstance(v, dict) and v.get("enabled")
    ]
    unloaded = payload.get("unloaded_families", [])

    lines = [
        f"# Projeto SYNTH-PROMPT: {name}",
        "",
        f"- **Schema:** `{payload.get('schema', PROJECT_SCHEMA)}`",
        f"- **Atualizado em:** {updated}",
        f"- **Agente / Táxon ativo:** `{taxon_id}`",
        f"- **Modo de UI / HUD:** `{payload.get('ui_mode', 'visual')}` / `{payload.get('hud_size', 'padrao')}`",
        f"- **Lentes Epistêmicas ativas:** {', '.join(active_axes) if active_axes else 'Nenhuma'}",
        f"- **Bibliotecas descarregadas:** {', '.join(unloaded) if unloaded else 'Todas montadas'}",
        f"- **Checkpoints salvos:** {len(checkpoints)}",
        "",
    ]
    if notes:
        lines.extend(["## Notas & Objetivo do Projeto", "", notes, ""])
    if checkpoints:
        lines.append("## Checkpoints (SavePoints)")
        for idx, cp in enumerate(checkpoints, 1):
            lines.append(f"{idx}. **{cp.get('label', f'SavePoint {idx}')}** — {cp.get('timestamp', '')}")
        lines.append("")
    if prompt_text.strip():
        lines.extend(["## Último Build (Prompt Compilado)", "", "```text", prompt_text.strip(), "```", ""])
    return "\n".join(lines)


def make_checkpoint(label: str, state_snapshot: dict[str, Any], prompt_text: str) -> dict[str, Any]:
    return {
        "label": label.strip() or f"SavePoint_{time.strftime('%H%M%S')}",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "prompt_words": len(prompt_text.split()) if prompt_text.strip() else 0,
        "snapshot": state_snapshot,
    }


def save_project_bundle(dest_path: Path, payload: dict[str, Any], prompt_text: str = "") -> Path:
    """Salva o projeto como pacote .synthproj (ZIP com JSON + build + resumo MD) ou .json puro."""
    path = Path(dest_path)
    if path.suffix.lower() not in (".synthproj", ".json"):
        path = path.with_suffix(".synthproj")

    now = time.strftime("%Y-%m-%d %H:%M:%S")
    full_payload = dict(payload)
    full_payload["schema"] = PROJECT_SCHEMA
    meta = dict(full_payload.get("meta", {}))
    meta.setdefault("created_at", now)
    meta["updated_at"] = now
    meta["project_name"] = _sanitize_project_name(str(meta.get("project_name", path.stem)))
    full_payload["meta"] = meta
    full_payload["last_prompt_build"] = prompt_text

    json_bytes = json.dumps(full_payload, indent=2, ensure_ascii=False).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.suffix.lower() == ".json":
        path.write_bytes(json_bytes)
    else:
        readme_md = build_project_markdown(full_payload, prompt_text)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("project.json", json_bytes)
            zf.writestr("prompt_build.txt", prompt_text)
            zf.writestr("ATLAS_PROJETO.md", readme_md)
        tmp_path.replace(path)

    add_recent_project(path, meta["project_name"])
    return path


def load_project_bundle(src_path: Path) -> dict[str, Any]:
    """Carrega um projeto .synthproj (ZIP validado) ou .json puro."""
    path = Path(src_path)
    if not path.exists():
        raise FileNotFoundError(f"Projeto não encontrado: {path}")

    if path.suffix.lower() == ".json":
        if path.stat().st_size > MAX_PROJECT_JSON_BYTES:
            raise ValueError("Arquivo de projeto excede o limite seguro de 8 MiB.")
        raw = json.loads(path.read_text(encoding="utf-8"))
    else:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            for n in names:
                if n.startswith("/") or ".." in Path(n).parts:
                    raise ValueError(f"Caminho inseguro detectado no pacote: {n}")
            if "project.json" not in names:
                raise ValueError("Arquivo .synthproj inválido: 'project.json' ausente.")
            info = zf.getinfo("project.json")
            if info.file_size > MAX_PROJECT_JSON_BYTES:
                raise ValueError("project.json excede o limite seguro de 8 MiB.")
            raw = json.loads(zf.read("project.json").decode("utf-8"))

    if not isinstance(raw, dict):
        raise ValueError("Estrutura JSON inválida no projeto.")
    schema = str(raw.get("schema", ""))
    if not schema.startswith("synth-prompt-project/"):
        raise ValueError(f"Schema incompatível: '{schema or 'ausente'}'.")
    add_recent_project(path, str(raw.get("meta", {}).get("project_name", path.stem)))
    return raw


def load_recent_projects() -> list[dict[str, str]]:
    try:
        if RECENT_PROJECTS_FILE.exists():
            data = json.loads(RECENT_PROJECTS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                out = []
                for item in data:
                    if isinstance(item, dict) and item.get("path"):
                        out.append({
                            "path": str(item["path"]),
                            "name": str(item.get("name", Path(str(item["path"])).stem)),
                            "opened_at": str(item.get("opened_at", "")),
                        })
                return out[:MAX_RECENT_PROJECTS]
    except Exception:
        pass
    return []


def add_recent_project(path: Path, name: str) -> None:
    try:
        resolved = str(Path(path).resolve())
        items = [x for x in load_recent_projects() if x["path"] != resolved]
        items.insert(0, {
            "path": resolved,
            "name": name,
            "opened_at": time.strftime("%Y-%m-%d %H:%M"),
        })
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        RECENT_PROJECTS_FILE.write_text(
            json.dumps(items[:MAX_RECENT_PROJECTS], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass
