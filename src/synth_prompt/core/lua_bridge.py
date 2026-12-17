"""Ponte fina Python ↔ Lua (via lupa) para dividir responsabilidades no MOTOR_HOME (v1.3.1)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

try:
    from lupa import LuaRuntime, lua_type as _lua_type
except Exception as _lupa_exc:  # pragma: no cover
    LuaRuntime = None  # type: ignore[assignment]
    _lua_type = None
    _LUPA_IMPORT_ERR = f"{type(_lupa_exc).__name__}: {_lupa_exc}"
else:
    _LUPA_IMPORT_ERR = ""


def _resolve_lua_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cand = Path(meipass) / "synth_prompt" / "lua"
        if cand.exists():
            return cand
    return Path(__file__).resolve().parent.parent / "lua"


def _py_to_lua(lua: Any, val: Any) -> Any:
    if isinstance(val, dict):
        return lua.table_from({k: _py_to_lua(lua, v) for k, v in val.items()})
    if isinstance(val, (list, tuple)):
        return lua.table_from([_py_to_lua(lua, v) for v in val])
    return val


def _lua_to_py(obj: Any) -> Any:
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if _lua_type is None or _lua_type(obj) != "table":
        return obj
    keys = list(obj.keys())
    if not keys:
        return []
    if all(isinstance(k, int) and k >= 1 for k in keys) and len(keys) == max(keys):
        return [_lua_to_py(obj[i]) for i in range(1, len(keys) + 1)]
    return {str(k): _lua_to_py(obj[k]) for k in keys}


class LuaMotorBridge:
    """Executa os módulos Lua (`skin_tokens`, `metrics_engine`, `attr_map_3d`, `ui_state`) com conversão limpa."""

    def __init__(self, lua_dir: Path | None = None) -> None:
        self.lua_dir = lua_dir or _resolve_lua_dir()
        self._lua: Any = None
        self._modules: dict[str, Any] = {}
        self.available: bool = False
        self.backend_label: str = "LUA OFF"
        self.error_msg: str = ""
        self._boot()

    def _boot(self) -> None:
        if LuaRuntime is None:
            self.error_msg = (
                f"Python ativo: {sys.executable}\n"
                f"Erro import 'lupa': {_LUPA_IMPORT_ERR}\n"
                "Dica: execute com .venv/bin/python -m synth_prompt"
            )
            return
        try:
            self._lua = LuaRuntime(unpack_returned_tuples=True)
            ver = str(self._lua.eval("_VERSION") or "Lua")
            for mod_name in ("skin_tokens", "metrics_engine", "attr_map_3d", "ui_state"):
                path = self.lua_dir / f"{mod_name}.lua"
                if not path.exists():
                    raise FileNotFoundError(f"Módulo Lua ausente: {path}")
                self._modules[mod_name] = self._lua.execute(path.read_text(encoding="utf-8"))
            self.available = True
            self.backend_label = f"🌙 {ver} ATIVA"
        except Exception as exc:
            self.available = False
            self.error_msg = f"Python ativo: {sys.executable}\n{type(exc).__name__}: {exc}"
            self.backend_label = "LUA ERRO"

    def call(self, module_name: str, func_name: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        if not self.available or module_name not in self._modules:
            return None
        fn = self._modules[module_name][func_name]
        if fn is None:
            return None
        res = fn(_py_to_lua(self._lua, payload))
        converted = _lua_to_py(res)
        return converted if isinstance(converted, dict) else None
