import json
import os
import tempfile
from pathlib import Path
from typing import Any

from synth_prompt.config import LIBRARY_FILE


def _read_preset_list(path: Path) -> list[dict[str, Any]] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(data, list) and all(isinstance(item, dict) for item in data):
        return data
    return None


def load_presets(
    path: Path = LIBRARY_FILE,
    defaults: list[dict[str, Any]] | None = None,
    legacy_path: Path | None = None,
) -> list[dict[str, Any]]:
    if path.exists():
        loaded = _read_preset_list(path)
        if loaded is not None:
            return loaded
        return list(defaults) if defaults else []

    if legacy_path is not None and legacy_path.exists():
        migrated = _read_preset_list(legacy_path)
        if migrated is not None:
            save_presets(migrated, path)
            return migrated

    initial = list(defaults) if defaults else []
    if initial:
        save_presets(initial, path)
    return initial


def save_presets(items: list[dict[str, Any]], path: Path = LIBRARY_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(items, indent=2, ensure_ascii=False)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".library.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
