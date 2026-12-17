"""Perfis de modo operacional, performance de sistema e persistência runtime (v0.6)."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

AppMode = Literal["lazy_boy", "ultra_paranoid"]
PerfProfile = Literal["ultra_leve", "alta_perf"]

DEFAULT_APP_MODE: AppMode = "lazy_boy"
DEFAULT_PERF_PROFILE: PerfProfile = "ultra_leve"
DEFAULT_SKIN_ID = "paper_daylight"

RUNTIME_CONFIG_FILE = Path.home() / ".config" / "synth-prompt" / "runtime.json"

EXPERIMENTAL_RISK_PHRASE = "ACEITO-ALTO-RISCO-CLIPBOARD"
EXPERIMENTAL_RISK_SHA256 = hashlib.sha256(
    EXPERIMENTAL_RISK_PHRASE.encode("utf-8")
).hexdigest()


@dataclass(frozen=True)
class ModeSpec:
    mode: AppMode
    title: str
    tagline: str
    eager_tabs: tuple[str, ...]
    lazy_tabs: tuple[str, ...]
    auto_copy_default: bool
    sqlite_sync: Literal["OFF", "NORMAL", "FULL"]
    conflict_block_mode: bool
    verify_hash_chain_on_boot: bool
    max_visible_chips: int
    show_quick_chip_bar: bool


MODE_SPECS: dict[AppMode, ModeSpec] = {
    "lazy_boy": ModeSpec(
        mode="lazy_boy",
        title="LAZY_BOY",
        tagline="Ultra low writing • 1-clique • carregamento enxuto (padrão)",
        eager_tabs=("roles",),
        lazy_tabs=("teams", "audit", "generator"),
        auto_copy_default=True,
        sqlite_sync="NORMAL",
        conflict_block_mode=False,
        verify_hash_chain_on_boot=False,
        max_visible_chips=12,
        show_quick_chip_bar=True,
    ),
    "ultra_paranoid": ModeSpec(
        mode="ultra_paranoid",
        title="ULTRA_PARANOID",
        tagline="Tudo ao mesmo tempo • auditoria ativa • SQLite FULL • zero auto-copy",
        eager_tabs=("roles", "teams", "audit", "generator"),
        lazy_tabs=(),
        auto_copy_default=False,
        sqlite_sync="FULL",
        conflict_block_mode=True,
        verify_hash_chain_on_boot=True,
        max_visible_chips=999,
        show_quick_chip_bar=False,
    ),
}

PERF_PROFILES: dict[PerfProfile, dict[str, int | bool | str]] = {
    "ultra_leve": {
        "label": "Ultra Leve (0 Hz idle, opaco)",
        "timer_ms": 0,
        "translucent_bg": False,
        "bg_alpha": 255,
        "antialiasing": False,
        "compile_debounce_ms": 350,
        "sqlite_journal_mode": "WAL",
        "sqlite_cache_kib": -4000,
        "sqlite_mmap_bytes": 0,
        "shadow_blur_px": 0,
    },
    "alta_perf": {
        "label": "Alta Performance (60 Hz, vidro translúcido)",
        "timer_ms": 16,
        "translucent_bg": True,
        "bg_alpha": 232,
        "antialiasing": True,
        "compile_debounce_ms": 40,
        "sqlite_journal_mode": "WAL",
        "sqlite_cache_kib": -32000,
        "sqlite_mmap_bytes": 67108864,
        "shadow_blur_px": 18,
    },
}


@dataclass
class ExperimentalSettings:
    ultra_copy_cat: bool = False
    risk_ack_sha256: str = ""
    slot2_shortcut: str = "Ctrl+Alt+V"
    allow_ctrl_b_override: bool = False
    auto_wipe_idle_s: int = 300

    def is_armed(self) -> bool:
        return (
            bool(self.ultra_copy_cat)
            and self.risk_ack_sha256 == EXPERIMENTAL_RISK_SHA256
        )


@dataclass
class RuntimeSettings:
    mode: AppMode = DEFAULT_APP_MODE
    perf_profile: PerfProfile = DEFAULT_PERF_PROFILE
    skin: str = DEFAULT_SKIN_ID
    skip_launcher: bool = False
    experimental: ExperimentalSettings = field(default_factory=ExperimentalSettings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "perf_profile": self.perf_profile,
            "skin": self.skin,
            "skip_launcher": self.skip_launcher,
            "experimental": asdict(self.experimental),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuntimeSettings":
        mode = data.get("mode", DEFAULT_APP_MODE)
        if mode not in MODE_SPECS:
            mode = DEFAULT_APP_MODE
        perf = data.get("perf_profile", DEFAULT_PERF_PROFILE)
        if perf not in PERF_PROFILES:
            perf = DEFAULT_PERF_PROFILE
        skin = str(data.get("skin", DEFAULT_SKIN_ID) or DEFAULT_SKIN_ID)
        skip_launcher = bool(data.get("skip_launcher", False))

        raw_exp = data.get("experimental")
        exp_dict = raw_exp if isinstance(raw_exp, dict) else {}
        ack = str(exp_dict.get("risk_ack_sha256", "") or "")
        ultra = bool(exp_dict.get("ultra_copy_cat", False)) and (
            ack == EXPERIMENTAL_RISK_SHA256
        )
        try:
            wipe_s = max(0, int(exp_dict.get("auto_wipe_idle_s", 300)))
        except (TypeError, ValueError):
            wipe_s = 300
        exp = ExperimentalSettings(
            ultra_copy_cat=ultra,
            risk_ack_sha256=ack if ultra else "",
            slot2_shortcut=str(exp_dict.get("slot2_shortcut", "Ctrl+Alt+V") or "Ctrl+Alt+V"),
            allow_ctrl_b_override=bool(exp_dict.get("allow_ctrl_b_override", False)),
            auto_wipe_idle_s=wipe_s,
        )
        return cls(
            mode=mode,  # type: ignore[arg-type]
            perf_profile=perf,  # type: ignore[arg-type]
            skin=skin,
            skip_launcher=skip_launcher,
            experimental=exp,
        )


def compute_risk_ack_hash(phrase: str) -> str:
    return hashlib.sha256(phrase.strip().encode("utf-8")).hexdigest()


def verify_risk_ack(phrase: str) -> bool:
    return compute_risk_ack_hash(phrase) == EXPERIMENTAL_RISK_SHA256


def get_mode_spec(mode: str) -> ModeSpec:
    return MODE_SPECS.get(mode, MODE_SPECS[DEFAULT_APP_MODE])  # type: ignore[arg-type]


def get_perf_profile(profile: str) -> dict[str, int | bool | str]:
    return PERF_PROFILES.get(profile, PERF_PROFILES[DEFAULT_PERF_PROFILE])  # type: ignore[arg-type]


def load_runtime_settings(path: Path | None = None) -> RuntimeSettings:
    target = RUNTIME_CONFIG_FILE if path is None else path
    if not target.exists():
        return RuntimeSettings()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return RuntimeSettings()
        return RuntimeSettings.from_dict(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        return RuntimeSettings()


def save_runtime_settings(settings: RuntimeSettings, path: Path | None = None) -> Path:
    target = RUNTIME_CONFIG_FILE if path is None else path
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings.to_dict(), ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".runtime.tmp.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return target
