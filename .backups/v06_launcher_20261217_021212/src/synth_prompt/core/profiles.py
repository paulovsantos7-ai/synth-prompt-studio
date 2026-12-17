from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

AppMode = Literal["lazy_boy", "ultra_paranoid"]
PerfProfile = Literal["ultra_leve", "alta_perf"]


@dataclass(frozen=True)
class ModeSpec:
    mode: AppMode
    eager_tabs: tuple[str, ...]
    lazy_tabs: tuple[str, ...]
    auto_copy_default: bool
    sqlite_sync: Literal["OFF", "NORMAL", "FULL"]
    conflict_block_mode: bool
    verify_hash_chain_on_boot: bool
    max_visible_chips: int


MODE_SPECS: dict[AppMode, ModeSpec] = {
    "lazy_boy": ModeSpec(
        mode="lazy_boy",
        eager_tabs=("roles",),
        lazy_tabs=("teams", "audit", "generator"),
        auto_copy_default=True,
        sqlite_sync="NORMAL",
        conflict_block_mode=False,
        verify_hash_chain_on_boot=False,
        max_visible_chips=12,
    ),
    "ultra_paranoid": ModeSpec(
        mode="ultra_paranoid",
        eager_tabs=("roles", "teams", "audit", "generator"),
        lazy_tabs=(),
        auto_copy_default=False,
        sqlite_sync="FULL",
        conflict_block_mode=True,
        verify_hash_chain_on_boot=True,
        max_visible_chips=999,
    ),
}

PERF_PROFILES: dict[PerfProfile, dict[str, int | bool | str]] = {
    "ultra_leve": {
        "timer_ms": 0,                  # self._timer.stop()
        "translucent_bg": False,        # WA_TranslucentBackground = False
        "bg_alpha": 255,                # opaco, sem alpha-blending no compositor
        "antialiasing": False,          # QPainter.RenderHint.Antialiasing off
        "compile_debounce_ms": 350,
        "sqlite_journal_mode": "WAL",
        "sqlite_cache_kib": -4000,      # ~4 MiB
        "sqlite_mmap_bytes": 0,
        "shadow_blur_px": 0,
    },
    "alta_perf": {
        "timer_ms": 16,                 # ~60 Hz (v0.3 atual: 36 ms / ~27.8 Hz)
        "translucent_bg": True,         # WA_TranslucentBackground = True
        "bg_alpha": 232,                # default atual de SynthPromptWindow
        "antialiasing": True,
        "compile_debounce_ms": 40,
        "sqlite_journal_mode": "WAL",
        "sqlite_cache_kib": -32000,     # ~32 MiB
        "sqlite_mmap_bytes": 67108864,  # 64 MiB
        "shadow_blur_px": 18,
    },
}
