"""Persistência e ciclo de vida de Personas customizadas criadas pelo usuário."""
from __future__ import annotations

import dataclasses
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Any

from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA, TaxonSpec

PERSONA_EXTS: tuple[str, ...] = (".png", ".webp", ".jpg", ".jpeg", ".svg")


def resolve_personas_dir() -> Path:
    """Resolve assets/personas em dev ou ~/.config/synth-prompt/personas quando empacotado."""
    if not getattr(sys, "frozen", False):
        here = Path(__file__).resolve()
        for parent in here.parents:
            cand = parent / "assets" / "personas"
            if cand.parent.is_dir():
                cand.mkdir(parents=True, exist_ok=True)
                return cand
    fallback = Path.home() / ".config" / "synth-prompt" / "personas"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def resolve_store_path() -> Path:
    return resolve_personas_dir() / "custom_personas.json"


def slugify_persona_id(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(name or ""))
    ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_only).strip("_")
    return slug or "persona_custom"


def builtin_ids() -> set[str]:
    return {str(getattr(t, "id", "")) for t in BUILTIN_TAXA}


def custom_ids() -> set[str]:
    return {str(getattr(t, "id", "")) for t in load_custom_personas()}


def _sample_field_types() -> dict[str, type]:
    sample = BUILTIN_TAXA[0] if BUILTIN_TAXA else None
    types: dict[str, type] = {}
    if sample is not None:
        for f in dataclasses.fields(TaxonSpec):
            val = getattr(sample, f.name, None)
            if val is not None:
                types[f.name] = type(val)
    return types


def spec_to_dict(spec: TaxonSpec) -> dict[str, Any]:
    raw = dataclasses.asdict(spec)
    out: dict[str, Any] = {}
    for k, v in raw.items():
        if isinstance(v, tuple):
            out[k] = list(v)
        else:
            out[k] = v
    return out


def dict_to_spec(data: dict[str, Any]) -> TaxonSpec:
    field_types = _sample_field_types()
    sample = BUILTIN_TAXA[0] if BUILTIN_TAXA else None
    kwargs: dict[str, Any] = {}

    for f in dataclasses.fields(TaxonSpec):
        name = f.name
        if name in data and data[name] is not None:
            val = data[name]
            expected = field_types.get(name)
            if expected is tuple and isinstance(val, list):
                val = tuple(str(x) for x in val)
            elif expected is list and isinstance(val, tuple):
                val = list(val)
            elif expected is dict and isinstance(val, dict):
                val = dict(val)
            elif expected is str:
                val = str(val)
            kwargs[name] = val
        elif f.default is not dataclasses.MISSING:
            kwargs[name] = f.default
        elif f.default_factory is not dataclasses.MISSING:
            kwargs[name] = f.default_factory()
        elif sample is not None:
            fallback_val = getattr(sample, name)
            if isinstance(fallback_val, tuple):
                kwargs[name] = ()
            elif isinstance(fallback_val, dict):
                kwargs[name] = {}
            elif isinstance(fallback_val, str):
                kwargs[name] = ""
            else:
                kwargs[name] = fallback_val
    return TaxonSpec(**kwargs)


def _read_raw_store() -> list[dict[str, Any]]:
    path = resolve_store_path()
    if not path.is_file() and getattr(sys, "frozen", False):
        path = Path(getattr(sys, "_MEIPASS", "")) / "assets" / "personas" / "custom_personas.json"
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(payload, dict) and isinstance(payload.get("personas"), list):
        return [item for item in payload["personas"] if isinstance(item, dict)]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def _write_raw_store(items: list[dict[str, Any]]) -> Path:
    path = resolve_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    payload = {"schema_version": 1, "personas": items}
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def load_custom_personas() -> list[TaxonSpec]:
    out: list[TaxonSpec] = []
    for item in _read_raw_store():
        try:
            spec = dict_to_spec(item)
            if getattr(spec, "id", ""):
                out.append(spec)
        except Exception:
            continue
    return out


def get_all_taxa(base_records: tuple[Any, ...] | list[Any] | None = None) -> list[Any]:
    """Combina táxons base (ou BUILTIN_TAXA) com personas customizadas sem duplicar IDs."""
    base = list(BUILTIN_TAXA if base_records is None else base_records)
    by_id: dict[str, Any] = {}
    order: list[str] = []
    for spec in base:
        sid = str(getattr(spec, "id", ""))
        if sid and sid not in by_id:
            order.append(sid)
        by_id[sid] = spec

    for custom in load_custom_personas():
        sid = str(getattr(custom, "id", ""))
        if not sid:
            continue
        if sid not in by_id:
            order.append(sid)
        by_id[sid] = custom
    return [by_id[sid] for sid in order]


def install_persona_portrait(taxon_id: str, source_image: Path) -> Path:
    pdir = resolve_personas_dir()
    pdir.mkdir(parents=True, exist_ok=True)
    ext = source_image.suffix.lower()
    if ext not in PERSONA_EXTS:
        ext = ".png"
    for old_ext in PERSONA_EXTS:
        old = pdir / f"{taxon_id}{old_ext}"
        if old.is_file() and old.resolve() != source_image.resolve():
            old.unlink()
    dst = pdir / f"{taxon_id}{ext}"
    if source_image.resolve() != dst.resolve():
        shutil.copy2(source_image, dst)
    return dst


def save_custom_persona(
    data: dict[str, Any] | TaxonSpec,
    *,
    portrait_source: Path | None = None,
    clear_portrait: bool = False,
) -> TaxonSpec:
    spec = data if isinstance(data, TaxonSpec) else dict_to_spec(data)
    sid = slugify_persona_id(str(getattr(spec, "id", "") or getattr(spec, "archetype", "")))
    if sid != spec.id:
        spec = dataclasses.replace(spec, id=sid)
    # SYNTH_PERSONA_PLUGINS_V1
    from synth_prompt.core.persona_plugins import installed_ids
    if sid in installed_ids():
        raise ValueError("ID reservado por plugin instalado: " + sid)

    items = _read_raw_store()
    serialized = spec_to_dict(spec)
    replaced = False
    for idx, existing in enumerate(items):
        if str(existing.get("id", "")) == sid:
            items[idx] = serialized
            replaced = True
            break
    if not replaced:
        items.append(serialized)
    _write_raw_store(items)

    if clear_portrait:
        pdir = resolve_personas_dir()
        for ext in PERSONA_EXTS:
            cand = pdir / f"{sid}{ext}"
            if cand.is_file():
                cand.unlink()
    elif portrait_source is not None and Path(portrait_source).is_file():
        install_persona_portrait(sid, Path(portrait_source))

    return spec


def delete_custom_persona(taxon_id: str, *, remove_portrait: bool = False) -> bool:
    items = _read_raw_store()
    kept = [it for it in items if str(it.get("id", "")) != taxon_id]
    if len(kept) == len(items):
        return False
    _write_raw_store(kept)
    if remove_portrait:
        pdir = resolve_personas_dir()
        for ext in PERSONA_EXTS:
            cand = pdir / f"{taxon_id}{ext}"
            if cand.is_file():
                cand.unlink()
    return True
