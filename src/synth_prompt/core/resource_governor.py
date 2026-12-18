"""Governador de recursos com técnicas de Game Design (LOD, Frame Pacing, Histerese, Ring Buffer e Telemetria)."""
from __future__ import annotations

import ctypes
import gc
import json
import os
import resource
import sys
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterator

MAX_LOG_ENTRIES = 400
MAX_HISTORY_POINTS = 90
MAX_DT_SAMPLES = 120


class PowerMode(str, Enum):
    AUTO = "auto"
    ACTIVE = "active"
    ECO = "eco"
    RECEPTION = "reception"


class EffectiveTier(str, Enum):
    ACTIVE = "active"
    ECO = "eco"
    RECEPTION = "reception"


class LodLevel(int, Enum):
    FULL = 0
    BALANCED = 1
    MINIMAL = 2


TIER_SPECS: dict[EffectiveTier, dict[str, Any]] = {
    EffectiveTier.ACTIVE: {
        "label": "ATIVO",
        "target_fps": 60,
        "budget_ms": 16.67,
        "poll_ms": 250,
        "lod": LodLevel.FULL,
        "animations": True,
        "label_culling": False,
    },
    EffectiveTier.ECO: {
        "label": "ECO",
        "target_fps": 30,
        "budget_ms": 33.33,
        "poll_ms": 1000,
        "lod": LodLevel.BALANCED,
        "animations": True,
        "label_culling": True,
    },
    EffectiveTier.RECEPTION: {
        "label": "RECEPÇÃO",
        "target_fps": 4,
        "budget_ms": 250.0,
        "poll_ms": 2500,
        "lod": LodLevel.MINIMAL,
        "animations": False,
        "label_culling": True,
    },
}


@dataclass(frozen=True)
class GovernorConfig:
    idle_to_eco_sec: float = 15.0
    idle_to_reception_sec: float = 45.0
    min_tier_dwell_sec: float = 2.0
    cpu_pressure_eco_pct: float = 78.0
    cpu_recover_active_pct: float = 55.0
    ram_pressure_mb: float = 1024.0
    auto_trim_cooldown_sec: float = 30.0
    pause_when_minimized: bool = True
    hidden_tab_culling: bool = True
    force_label_culling: bool = False
    probe_gpu_sysfs: bool = True


@dataclass(frozen=True)
class PerfLogEntry:
    seq: int
    ts_hms: str
    level: str  # INFO | WARN | ERROR
    tag: str    # GFX | SYS | ECO | LOD | GC
    message: str

    def format_line(self) -> str:
        return f"[{self.ts_hms}] [{self.tag:<3}] {self.level:<5} {self.message}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "ts": self.ts_hms,
            "level": self.level,
            "tag": self.tag,
            "message": self.message,
        }


@dataclass(frozen=True)
class SystemMetrics:
    cpu_sys_pct: float
    cpu_proc_pct: float
    ram_sys_pct: float
    ram_used_mb: float
    ram_total_mb: float
    rss_mb: float
    hwm_mb: float
    vms_mb: float
    threads: int
    load_1m: float
    gpu_busy_pct: float | None
    gc_gen0: int
    gc_gen1: int
    gc_gen2: int


@dataclass(frozen=True)
class FrameMetrics:
    fps: float
    avg_dt_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    last_paint_ms: float
    budget_ms: float
    budget_pct: float
    jank_count: int
    redraws_total: int
    redraws_culled: int


@dataclass(frozen=True)
class GovernorSnapshot:
    mode: PowerMode
    tier: EffectiveTier
    tier_label: str
    lod: LodLevel
    target_fps: int
    poll_ms: int
    animations_enabled: bool
    label_culling: bool
    hidden_tab_culled: bool
    window_inactive: bool
    idle_sec: float
    reason: str
    system: SystemMetrics
    frame: FrameMetrics
    gc_runs: int
    trims_run: int
    last_trim_freed_mb: float
    history_fps: tuple[float, ...]
    history_cpu: tuple[float, ...]
    history_rss: tuple[float, ...]
    history_frame_ms: tuple[float, ...]
    recent_logs: tuple[PerfLogEntry, ...]

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "tier": self.tier.value,
            "lod": int(self.lod),
            "target_fps": self.target_fps,
            "poll_ms": self.poll_ms,
            "animations_enabled": self.animations_enabled,
            "label_culling": self.label_culling,
            "hidden_tab_culled": self.hidden_tab_culled,
            "idle_sec": round(self.idle_sec, 2),
            "reason": self.reason,
            "fps": round(self.frame.fps, 2),
            "dt_p95_ms": round(self.frame.p95_ms, 2),
            "last_paint_ms": round(self.frame.last_paint_ms, 2),
            "budget_pct": round(self.frame.budget_pct, 1),
            "jank_count": self.frame.jank_count,
            "redraws_total": self.frame.redraws_total,
            "redraws_culled": self.frame.redraws_culled,
            "cpu_sys_pct": round(self.system.cpu_sys_pct, 1),
            "cpu_proc_pct": round(self.system.cpu_proc_pct, 1),
            "ram_sys_pct": round(self.system.ram_sys_pct, 1),
            "rss_mb": round(self.system.rss_mb, 1),
            "hwm_mb": round(self.system.hwm_mb, 1),
            "threads": self.system.threads,
            "gpu_busy_pct": None if self.system.gpu_busy_pct is None else round(self.system.gpu_busy_pct, 1),
        }


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = max(0.0, min(1.0, pct)) * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


class SystemProbe:
    """Coleta leve de métricas do sistema sem dependências obrigatórias externas (pure /proc + fallback)."""

    def __init__(self) -> None:
        self._prev_sys_total: int = 0
        self._prev_sys_idle: int = 0
        self._prev_cpu_sys: float = 0.0
        self._prev_proc_ticks: int = 0
        self._prev_wall: float = 0.0
        self._prev_cpu_proc: float = 0.0
        self._clk_tck: float = float(os.sysconf("SC_CLK_TCK")) if hasattr(os, "sysconf") else 100.0
        self._gpu_paths: list[Path] = self._discover_gpu_sysfs()
        self._last_gpu_read: float = 0.0
        self._cached_gpu: float | None = None

    @staticmethod
    def _discover_gpu_sysfs() -> list[Path]:
        drm = Path("/sys/class/drm")
        if not drm.is_dir():
            return []
        found: list[Path] = []
        try:
            for candidate in sorted(drm.glob("card*/device/gpu_busy_percent")):
                if candidate.is_file():
                    found.append(candidate)
        except OSError:
            return []
        return found

    def _read_cpu_sys_pct(self) -> float:
        stat_p = Path("/proc/stat")
        if not stat_p.is_file():
            return self._prev_cpu_sys
        try:
            first = stat_p.read_text(encoding="ascii", errors="ignore").splitlines()[0]
            if not first.startswith("cpu "):
                return self._prev_cpu_sys
            nums = [int(x) for x in first.split()[1:9]]
            if len(nums) < 4:
                return self._prev_cpu_sys
            total = sum(nums)
            idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
            if self._prev_sys_total > 0 and total > self._prev_sys_total:
                d_tot = total - self._prev_sys_total
                d_idl = max(0, idle - self._prev_sys_idle)
                self._prev_cpu_sys = max(0.0, min(100.0, (1.0 - d_idl / d_tot) * 100.0))
            self._prev_sys_total = total
            self._prev_sys_idle = idle
        except (OSError, ValueError, IndexError):
            pass
        return self._prev_cpu_sys

    def _read_cpu_proc_pct(self, now: float) -> float:
        p = Path("/proc/self/stat")
        if not p.is_file():
            return self._prev_cpu_proc
        try:
            raw = p.read_text(encoding="ascii", errors="ignore")
            rparen = raw.rfind(")")
            if rparen <= 0:
                return self._prev_cpu_proc
            fields = raw[rparen + 2 :].split()
            if len(fields) <= 12:
                return self._prev_cpu_proc
            ticks = int(fields[11]) + int(fields[12])
            if self._prev_wall > 0.0 and now > self._prev_wall and ticks >= self._prev_proc_ticks:
                d_cpu = (ticks - self._prev_proc_ticks) / max(1.0, self._clk_tck)
                d_wall = now - self._prev_wall
                cores = max(1, os.cpu_count() or 1)
                self._prev_cpu_proc = max(0.0, min(100.0, (d_cpu / d_wall) * 100.0 / cores))
            self._prev_proc_ticks = ticks
            self._prev_wall = now
        except (OSError, ValueError, IndexError):
            pass
        return self._prev_cpu_proc

    def _read_proc_mem(self) -> tuple[float, float, float, int]:
        rss_mb = hwm_mb = vms_mb = 0.0
        threads = 1
        st = Path("/proc/self/status")
        if st.is_file():
            try:
                for line in st.read_text(encoding="ascii", errors="ignore").splitlines():
                    if line.startswith("VmRSS:"):
                        rss_mb = float(line.split()[1]) / 1024.0
                    elif line.startswith("VmHWM:"):
                        hwm_mb = float(line.split()[1]) / 1024.0
                    elif line.startswith("VmSize:"):
                        vms_mb = float(line.split()[1]) / 1024.0
                    elif line.startswith("Threads:"):
                        threads = max(1, int(line.split()[1]))
            except (OSError, ValueError, IndexError):
                pass
        if rss_mb <= 0.0:
            try:
                ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                scale = 1024.0 * 1024.0 if sys.platform == "darwin" else 1024.0
                rss_mb = max(0.1, float(ru) / scale)
                hwm_mb = max(hwm_mb, rss_mb)
            except Exception:
                rss_mb = 0.0
        return rss_mb, max(hwm_mb, rss_mb), vms_mb, threads

    def _read_sys_mem(self) -> tuple[float, float, float]:
        mi = Path("/proc/meminfo")
        if not mi.is_file():
            return 0.0, 0.0, 0.0
        total_kb = avail_kb = free_kb = buf_kb = cache_kb = 0.0
        try:
            for line in mi.read_text(encoding="ascii", errors="ignore").splitlines():
                if line.startswith("MemTotal:"):
                    total_kb = float(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = float(line.split()[1])
                elif line.startswith("MemFree:"):
                    free_kb = float(line.split()[1])
                elif line.startswith("Buffers:"):
                    buf_kb = float(line.split()[1])
                elif line.startswith("Cached:"):
                    cache_kb = float(line.split()[1])
        except (OSError, ValueError, IndexError):
            return 0.0, 0.0, 0.0
        if total_kb <= 0.0:
            return 0.0, 0.0, 0.0
        if avail_kb <= 0.0:
            avail_kb = free_kb + buf_kb + cache_kb
        used_kb = max(0.0, total_kb - avail_kb)
        pct = max(0.0, min(100.0, (used_kb / total_kb) * 100.0))
        return pct, used_kb / 1024.0, total_kb / 1024.0

    def _read_gpu_sysfs(self, now: float, *, enabled: bool) -> float | None:
        if not enabled or not self._gpu_paths:
            return None
        if now - self._last_gpu_read < 1.5:
            return self._cached_gpu
        self._last_gpu_read = now
        vals: list[float] = []
        for gp in self._gpu_paths:
            try:
                vals.append(max(0.0, min(100.0, float(gp.read_text(encoding="ascii").strip()))))
            except (OSError, ValueError):
                continue
        self._cached_gpu = max(vals) if vals else None
        return self._cached_gpu

    def sample(self, *, probe_gpu: bool = True) -> SystemMetrics:
        now = time.monotonic()
        cpu_sys = self._read_cpu_sys_pct()
        cpu_proc = self._read_cpu_proc_pct(now)
        ram_pct, ram_used, ram_total = self._read_sys_mem()
        rss_mb, hwm_mb, vms_mb, threads = self._read_proc_mem()
        try:
            load_1m = float(os.getloadavg()[0]) if hasattr(os, "getloadavg") else 0.0
        except OSError:
            load_1m = 0.0
        gpu_pct = self._read_gpu_sysfs(now, enabled=probe_gpu)
        g0, g1, g2 = gc.get_count()
        return SystemMetrics(
            cpu_sys_pct=cpu_sys,
            cpu_proc_pct=cpu_proc,
            ram_sys_pct=ram_pct,
            ram_used_mb=ram_used,
            ram_total_mb=ram_total,
            rss_mb=rss_mb,
            hwm_mb=hwm_mb,
            vms_mb=vms_mb,
            threads=threads,
            load_1m=load_1m,
            gpu_busy_pct=gpu_pct,
            gc_gen0=g0,
            gc_gen1=g1,
            gc_gen2=g2,
        )


class ResourceGovernor:
    """Núcleo de otimização e logs: modo Recepção, frame pacing, LOD, histerese e backpressure de memória."""

    def __init__(self, config: GovernorConfig | None = None) -> None:
        self._config = config or GovernorConfig()
        self._probe = SystemProbe()
        self._lock = threading.RLock()

        now = time.monotonic()
        self._mode: PowerMode = PowerMode.AUTO
        self._tier: EffectiveTier = EffectiveTier.ACTIVE
        self._tier_changed_ts: float = now
        self._last_input_ts: float = now
        self._last_reason: str = "Inicialização"

        self._last_paint_ts: float = 0.0
        self._last_paint_ms: float = 0.0
        self._dt_samples: deque[float] = deque(maxlen=MAX_DT_SAMPLES)
        self._redraws_total: int = 0
        self._redraws_culled: int = 0
        self._jank_count: int = 0

        self._logs: deque[PerfLogEntry] = deque(maxlen=MAX_LOG_ENTRIES)
        self._seq: int = 0

        self._hist_fps: deque[float] = deque(maxlen=MAX_HISTORY_POINTS)
        self._hist_cpu: deque[float] = deque(maxlen=MAX_HISTORY_POINTS)
        self._hist_rss: deque[float] = deque(maxlen=MAX_HISTORY_POINTS)
        self._hist_frame_ms: deque[float] = deque(maxlen=MAX_HISTORY_POINTS)

        self._gc_runs: int = 0
        self._trims_run: int = 0
        self._last_trim_freed_mb: float = 0.0
        self._last_auto_trim_ts: float = 0.0
        self._trim_callbacks: list[Callable[[], Any]] = []
        self._tier_callbacks: list[Callable[[EffectiveTier, LodLevel], Any]] = []

        self._last_system: SystemMetrics = self._probe.sample(probe_gpu=self._config.probe_gpu_sysfs)
        self._log_unlocked("ECO", "INFO", "Governador iniciado em AUTO (ATIVO 60 / ECO 30 / RECEPÇÃO 0-4 FPS).")

    @property
    def config(self) -> GovernorConfig:
        with self._lock:
            return self._config

    def update_config(self, **changes: Any) -> GovernorConfig:
        with self._lock:
            valid = {k: v for k, v in changes.items() if hasattr(self._config, k)}
            if not valid:
                return self._config
            data = self._config.__dict__.copy()
            data.update(valid)
            eco_s = max(2.0, float(data["idle_to_eco_sec"]))
            rec_s = max(eco_s + 2.0, float(data["idle_to_reception_sec"]))
            data["idle_to_eco_sec"] = eco_s
            data["idle_to_reception_sec"] = rec_s
            self._config = GovernorConfig(**data)
            self._log_unlocked("ECO", "INFO", f"Config atualizada: eco={eco_s:.0f}s rec={rec_s:.0f}s culling={self._config.force_label_culling}")
            return self._config

    def register_cache_trimmer(self, fn: Callable[[], Any]) -> None:
        with self._lock:
            if fn not in self._trim_callbacks:
                self._trim_callbacks.append(fn)

    def register_tier_listener(self, fn: Callable[[EffectiveTier, LodLevel], Any]) -> None:
        with self._lock:
            if fn not in self._tier_callbacks:
                self._tier_callbacks.append(fn)

    def _log_unlocked(self, tag: str, level: str, message: str) -> PerfLogEntry:
        self._seq += 1
        entry = PerfLogEntry(
            seq=self._seq,
            ts_hms=datetime.now().strftime("%H:%M:%S"),
            level=level,
            tag=tag,
            message=message,
        )
        self._logs.append(entry)
        from synth_prompt.system.runtime_diagnostics import record
        record(tag, level, message)
        return entry

    def log(self, tag: str, level: str, message: str) -> PerfLogEntry:
        with self._lock:
            return self._log_unlocked(tag, level, message)

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()
            self._log_unlocked("SYS", "INFO", "Buffer de logs reiniciado pelo usuário.")

    def logs_since(self, last_seq: int) -> list[PerfLogEntry]:
        with self._lock:
            return [e for e in self._logs if e.seq > last_seq]

    def set_mode(self, mode: PowerMode | str, *, reason: str = "Seleção manual") -> EffectiveTier:
        parsed = mode if isinstance(mode, PowerMode) else PowerMode(str(mode))
        with self._lock:
            self._mode = parsed
            now = time.monotonic()
            if parsed == PowerMode.ACTIVE:
                self._transition_unlocked(EffectiveTier.ACTIVE, reason, now)
            elif parsed == PowerMode.ECO:
                self._transition_unlocked(EffectiveTier.ECO, reason, now)
            elif parsed == PowerMode.RECEPTION:
                self._transition_unlocked(EffectiveTier.RECEPTION, reason, now)
                self._run_trimmers_unlocked(reason="Entrada em Modo Recepção")
            else:
                self._log_unlocked("ECO", "INFO", f"Modo alterado para AUTO ({reason}).")
            return self._tier

    def toggle_reception(self) -> PowerMode:
        with self._lock:
            if self._mode == PowerMode.RECEPTION:
                self.set_mode(PowerMode.AUTO, reason="Saída manual do Modo Recepção")
                self.mark_user_input()
            else:
                self.set_mode(PowerMode.RECEPTION, reason="Atalho Modo Recepção")
            return self._mode

    def _transition_unlocked(self, target: EffectiveTier, reason: str, now: float) -> None:
        if target == self._tier:
            self._last_reason = reason
            return
        prev = self._tier
        self._tier = target
        self._tier_changed_ts = now
        self._last_reason = reason
        spec = TIER_SPECS[target]
        self._log_unlocked(
            "LOD" if target != EffectiveTier.ACTIVE else "ECO",
            "INFO",
            f"{TIER_SPECS[prev]['label']} → {spec['label']} | LOD={int(spec['lod'])} ({spec['target_fps']} FPS) | {reason}",
        )
        listeners = list(self._tier_callbacks)
        for fn in listeners:
            try:
                fn(target, spec["lod"])
            except Exception:
                pass

    def mark_user_input(self, now: float | None = None) -> bool:
        """Registra atividade humana e executa Wake-on-Input instantâneo em modo AUTO."""
        ts = time.monotonic() if now is None else float(now)
        with self._lock:
            self._last_input_ts = ts
            if self._mode == PowerMode.AUTO and self._tier != EffectiveTier.ACTIVE:
                self._transition_unlocked(EffectiveTier.ACTIVE, "Wake-on-Input", ts)
                return True
            return False

    def record_paint_timestamp(self, now: float | None = None) -> None:
        """O(1) seguro para eventFilter(Paint): apenas calcula intervalo entre quadros."""
        ts = time.monotonic() if now is None else float(now)
        with self._lock:
            self._redraws_total += 1
            if self._last_paint_ts > 0.0:
                dt_ms = (ts - self._last_paint_ts) * 1000.0
                if 0.2 <= dt_ms <= 5000.0:
                    self._dt_samples.append(dt_ms)
                    budget = float(TIER_SPECS[self._tier]["budget_ms"])
                    if dt_ms > budget * 1.5 and self._tier == EffectiveTier.ACTIVE and dt_ms < 250.0:
                        self._jank_count += 1
            self._last_paint_ts = ts

    def record_frame_ms(self, paint_ms: float) -> None:
        val = max(0.0, float(paint_ms))
        with self._lock:
            self._last_paint_ms = val
            budget = float(TIER_SPECS[self._tier]["budget_ms"])
            if val > budget:
                self._jank_count += 1
                self._log_unlocked("GFX", "WARN", f"Frame acima do budget: {val:.1f} ms > {budget:.1f} ms ({TIER_SPECS[self._tier]['label']})")

    def should_paint_now(self, now: float | None = None) -> bool:
        """Frame Pacing gate para renderizadores contínuos/animados."""
        ts = time.monotonic() if now is None else float(now)
        with self._lock:
            min_interval_s = float(TIER_SPECS[self._tier]["budget_ms"]) / 1000.0
            if self._last_paint_ts > 0.0 and (ts - self._last_paint_ts) < min_interval_s * 0.92:
                self._redraws_culled += 1
                return False
            return True

    @contextmanager
    def frame_scope(self) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.record_paint_timestamp()
            self.record_frame_ms(elapsed_ms)

    def _run_trimmers_unlocked(self, *, reason: str) -> tuple[int, bool, float]:
        before_rss = self._probe._read_proc_mem()[0]
        for cb in list(self._trim_callbacks):
            try:
                cb()
            except Exception:
                pass
        collected = gc.collect()
        self._gc_runs += 1
        trimmed = False
        if sys.platform.startswith("linux"):
            try:
                libc = ctypes.CDLL("libc.so.6")
                fn = getattr(libc, "malloc_trim", None)
                if fn is not None:
                    trimmed = bool(fn(0))
            except Exception:
                trimmed = False
        after_rss = self._probe._read_proc_mem()[0]
        freed_mb = max(0.0, before_rss - after_rss)
        self._trims_run += 1
        self._last_trim_freed_mb = freed_mb
        self._log_unlocked(
            "GC",
            "INFO",
            f"Trim [{reason}]: gc={collected} obj · malloc_trim={trimmed} · ΔRSS=-{freed_mb:.1f} MB (agora {after_rss:.1f} MB)",
        )
        return collected, trimmed, freed_mb

    def trim_memory(self, *, reason: str = "Manual") -> dict[str, Any]:
        with self._lock:
            collected, trimmed, freed_mb = self._run_trimmers_unlocked(reason=reason)
            return {"gc_collected": collected, "malloc_trimmed": trimmed, "freed_mb": freed_mb}

    def _compute_frame_metrics_unlocked(self) -> FrameMetrics:
        spec = TIER_SPECS[self._tier]
        budget_ms = float(spec["budget_ms"])
        if not self._dt_samples:
            return FrameMetrics(
                fps=0.0,
                avg_dt_ms=0.0,
                p50_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                last_paint_ms=self._last_paint_ms,
                budget_ms=budget_ms,
                budget_pct=min(999.0, (self._last_paint_ms / budget_ms) * 100.0) if budget_ms > 0 else 0.0,
                jank_count=self._jank_count,
                redraws_total=self._redraws_total,
                redraws_culled=self._redraws_culled,
            )
        # Se nenhum quadro chegou nos últimos 1.2s, FPS instantâneo real = 0 (idle econômico)
        stale_s = (time.monotonic() - self._last_paint_ts) if self._last_paint_ts > 0.0 else 999.0
        sorted_dt = sorted(self._dt_samples)
        avg_dt = sum(sorted_dt) / len(sorted_dt)
        p50 = _percentile(sorted_dt, 0.50)
        p95 = _percentile(sorted_dt, 0.95)
        p99 = _percentile(sorted_dt, 0.99)
        fps = 0.0 if stale_s > 1.5 else min(240.0, 1000.0 / max(1.0, avg_dt))
        ref_ms = self._last_paint_ms if self._last_paint_ms > 0.0 else p95
        budget_pct = min(999.0, (ref_ms / max(0.1, budget_ms)) * 100.0)
        return FrameMetrics(
            fps=fps,
            avg_dt_ms=avg_dt,
            p50_ms=p50,
            p95_ms=p95,
            p99_ms=p99,
            last_paint_ms=self._last_paint_ms,
            budget_ms=budget_ms,
            budget_pct=budget_pct,
            jank_count=self._jank_count,
            redraws_total=self._redraws_total,
            redraws_culled=self._redraws_culled,
        )

    def tick(
        self,
        *,
        window_active: bool = True,
        minimized: bool = False,
        tab_visible: bool = True,
        hud_visible: bool = False,
        now: float | None = None,
        sample_system: bool = True,
    ) -> GovernorSnapshot:
        ts = time.monotonic() if now is None else float(now)
        with self._lock:
            idle_sec = max(0.0, ts - self._last_input_ts)
            probe_gpu = self._config.probe_gpu_sysfs and self._tier != EffectiveTier.RECEPTION
            if sample_system:
                self._last_system = self._probe.sample(probe_gpu=probe_gpu)
            sys_m = self._last_system

            # Política automática com histerese Schmitt Trigger
            if self._mode == PowerMode.AUTO:
                dwell = ts - self._tier_changed_ts
                if self._config.pause_when_minimized and minimized:
                    self._transition_unlocked(EffectiveTier.RECEPTION, "Janela minimizada", ts)
                elif idle_sec >= self._config.idle_to_reception_sec:
                    self._transition_unlocked(EffectiveTier.RECEPTION, f"Ocioso {idle_sec:.0f}s (Modo Recepção)", ts)
                elif (not window_active) and idle_sec >= 8.0 and dwell >= self._config.min_tier_dwell_sec:
                    self._transition_unlocked(EffectiveTier.ECO, "Janela sem foco", ts)
                elif idle_sec >= self._config.idle_to_eco_sec and dwell >= self._config.min_tier_dwell_sec:
                    self._transition_unlocked(EffectiveTier.ECO, f"Ocioso {idle_sec:.0f}s", ts)
                elif sys_m.cpu_sys_pct >= self._config.cpu_pressure_eco_pct and dwell >= self._config.min_tier_dwell_sec:
                    self._transition_unlocked(EffectiveTier.ECO, f"Pressão CPU {sys_m.cpu_sys_pct:.0f}%", ts)
                elif (
                    self._tier == EffectiveTier.ECO
                    and idle_sec < self._config.idle_to_eco_sec
                    and window_active
                    and sys_m.cpu_sys_pct <= self._config.cpu_recover_active_pct
                    and dwell >= self._config.min_tier_dwell_sec
                ):
                    self._transition_unlocked(EffectiveTier.ACTIVE, "CPU estabilizada / atividade", ts)

            # Backpressure de RAM (auto-trim com cooldown)
            if (
                sys_m.rss_mb >= self._config.ram_pressure_mb
                and (ts - self._last_auto_trim_ts) >= self._config.auto_trim_cooldown_sec
            ):
                self._last_auto_trim_ts = ts
                self._run_trimmers_unlocked(reason=f"Pressão RAM ({sys_m.rss_mb:.0f} MB)")

            fm = self._compute_frame_metrics_unlocked()
            self._hist_fps.append(round(fm.fps, 1))
            self._hist_cpu.append(round(sys_m.cpu_proc_pct if sys_m.cpu_proc_pct > 0.05 else sys_m.cpu_sys_pct, 1))
            self._hist_rss.append(round(sys_m.rss_mb, 1))
            self._hist_frame_ms.append(round(fm.last_paint_ms if fm.last_paint_ms > 0.0 else fm.p95_ms, 2))

            spec = TIER_SPECS[self._tier]
            hidden_culled = bool(self._config.hidden_tab_culling and not tab_visible and not hud_visible)
            if hidden_culled:
                poll_ms = 5000 if self._tier == EffectiveTier.RECEPTION else 2000
            else:
                poll_ms = int(spec["poll_ms"])

            label_culling = bool(spec["label_culling"] or self._config.force_label_culling)
            return GovernorSnapshot(
                mode=self._mode,
                tier=self._tier,
                tier_label=str(spec["label"]),
                lod=spec["lod"],
                target_fps=int(spec["target_fps"]),
                poll_ms=poll_ms,
                animations_enabled=bool(spec["animations"]),
                label_culling=label_culling,
                hidden_tab_culled=hidden_culled,
                window_inactive=not window_active,
                idle_sec=idle_sec,
                reason=self._last_reason,
                system=sys_m,
                frame=fm,
                gc_runs=self._gc_runs,
                trims_run=self._trims_run,
                last_trim_freed_mb=self._last_trim_freed_mb,
                history_fps=tuple(self._hist_fps),
                history_cpu=tuple(self._hist_cpu),
                history_rss=tuple(self._hist_rss),
                history_frame_ms=tuple(self._hist_frame_ms),
                recent_logs=tuple(list(self._logs)[-8:]),
            )

    def log_benchmark_snapshot(self, snap: GovernorSnapshot) -> PerfLogEntry:
        gpu_txt = "n/d" if snap.system.gpu_busy_pct is None else f"{snap.system.gpu_busy_pct:.0f}%"
        msg = (
            f"SNAP [{snap.tier_label}·LOD{int(snap.lod)}] FPS={snap.frame.fps:.1f} "
            f"p95={snap.frame.p95_ms:.1f}ms jank={snap.frame.jank_count} "
            f"CPU={snap.system.cpu_sys_pct:.1f}%/{snap.system.cpu_proc_pct:.1f}% "
            f"RSS={snap.system.rss_mb:.1f}MB RAM={snap.system.ram_sys_pct:.0f}% GPU={gpu_txt}"
        )
        return self.log("SYS", "INFO", msg)

    def export_jsonl(self, destino: Path) -> Path:
        snap = self.tick(sample_system=False)
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            lines = [json.dumps({"type": "snapshot", **snap.to_summary_dict()}, ensure_ascii=False)]
            for entry in self._logs:
                lines.append(json.dumps({"type": "log", **entry.to_dict()}, ensure_ascii=False))
        destino.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.log("SYS", "INFO", f"Logs exportados: {destino}")
        return destino


_GLOBAL_GOV: ResourceGovernor | None = None
_GLOBAL_GOV_LOCK = threading.Lock()


def get_resource_governor() -> ResourceGovernor:
    global _GLOBAL_GOV
    with _GLOBAL_GOV_LOCK:
        if _GLOBAL_GOV is None:
            _GLOBAL_GOV = ResourceGovernor()
        return _GLOBAL_GOV
