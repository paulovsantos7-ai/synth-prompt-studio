"""Telemetria local persistente e gamificação por persona (SQLite WAL + Wilson 95%)."""
from __future__ import annotations

import math
import os
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

TAXON_ID_RE = re.compile(r"^[a-zA-Z0-9_.-]{1,96}$")
MAX_EVENTS_LOG = 5000
XP_ACTIVATION = 15
XP_SUCCESS = 40
XP_FAILURE = 10
XP_STREAK_STEP = 5
XP_STREAK_CAP = 50

TIERS: tuple[tuple[int, str], ...] = (
    (3600, "VI · CANÔNICO"),
    (1600, "V · MESTRE"),
    (900, "IV · ARQUITETO"),
    (400, "III · ADEPTO"),
    (100, "II · OPERACIONAL"),
    (0, "I · LATENTE"),
)


def validate_taxon_id(taxon_id: str) -> str:
    sid = str(taxon_id or "").strip()
    if not TAXON_ID_RE.match(sid):
        raise ValueError(f"taxon_id inválido para telemetria: {sid!r}")
    return sid


def wilson_lower_bound(successes: int, total: int, z: float = 1.959964) -> float:
    """Limite inferior de confiança de Wilson (95%) para evitar viés de amostra pequena."""
    if total <= 0:
        return 0.0
    s = max(0, min(successes, total))
    p = s / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = p + z2 / (2.0 * total)
    margin = z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)
    return max(0.0, min(1.0, (center - margin) / denom))


def compute_level_info(xp: int) -> tuple[int, int, int, float, str]:
    safe_xp = max(0, int(xp))
    level = int(math.floor(math.sqrt(safe_xp / 100.0))) + 1
    floor_xp = ((level - 1) ** 2) * 100
    ceil_xp = (level ** 2) * 100
    span = max(1, ceil_xp - floor_xp)
    progress = max(0.0, min(1.0, (safe_xp - floor_xp) / span))
    tier = "I · LATENTE"
    for min_xp, label in TIERS:
        if safe_xp >= min_xp:
            tier = label
            break
    return level, floor_xp, ceil_xp, progress, tier


@dataclass(frozen=True)
class PersonaStats:
    taxon_id: str
    activations: int = 0
    successes: int = 0
    failures: int = 0
    xp: int = 0
    current_streak: int = 0
    best_streak: int = 0
    last_active_date: str = ""
    last_used_utc: str = ""

    @property
    def total_runs(self) -> int:
        return self.successes + self.failures

    @property
    def raw_success_rate(self) -> float | None:
        if self.total_runs <= 0:
            return None
        return self.successes / self.total_runs

    @property
    def wilson_lower_95(self) -> float | None:
        if self.total_runs <= 0:
            return None
        return wilson_lower_bound(self.successes, self.total_runs)

    @property
    def bayesian_rate(self) -> float:
        """Prior simétrico Beta(2, 2) apenas como indicador secundário de suavização."""
        return (self.successes + 2.0) / (self.total_runs + 4.0)

    @property
    def level(self) -> int:
        return compute_level_info(self.xp)[0]

    @property
    def level_floor_xp(self) -> int:
        return compute_level_info(self.xp)[1]

    @property
    def level_ceil_xp(self) -> int:
        return compute_level_info(self.xp)[2]

    @property
    def level_progress(self) -> float:
        return compute_level_info(self.xp)[3]

    @property
    def tier(self) -> str:
        return compute_level_info(self.xp)[4]


def default_telemetry_db_path() -> Path:
    cfg = Path.home() / ".config" / "synth-prompt"
    cfg.mkdir(parents=True, exist_ok=True)
    return cfg / "persona_telemetry.db"


class PersonaTelemetryStore:
    """Persistência transacional em SQLite WAL com fallback seguro em memória."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = Path(db_path) if db_path is not None else default_telemetry_db_path()
        self._lock = threading.RLock()
        self._fallback_mem: dict[str, PersonaStats] = {}
        self._degraded = False
        self._init_db()

    @property
    def db_path(self) -> Path:
        return self._db_path

    @property
    def degraded(self) -> bool:
        return self._degraded

    def _connect(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        existed = self._db_path.exists()
        conn = sqlite3.connect(str(self._db_path), timeout=3.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=3000;")
        if not existed:
            try:
                os.chmod(self._db_path, 0o600)
            except OSError:
                pass
        return conn

    def _init_db(self) -> None:
        with self._lock:
            try:
                with self._connect() as conn:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS persona_stats (
                            taxon_id TEXT PRIMARY KEY,
                            activations INTEGER NOT NULL DEFAULT 0,
                            successes INTEGER NOT NULL DEFAULT 0,
                            failures INTEGER NOT NULL DEFAULT 0,
                            xp INTEGER NOT NULL DEFAULT 0,
                            current_streak INTEGER NOT NULL DEFAULT 0,
                            best_streak INTEGER NOT NULL DEFAULT 0,
                            last_active_date TEXT NOT NULL DEFAULT '',
                            last_used_utc TEXT NOT NULL DEFAULT ''
                        );
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS persona_events (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            taxon_id TEXT NOT NULL,
                            event_type TEXT NOT NULL,
                            xp_delta INTEGER NOT NULL,
                            ts_utc TEXT NOT NULL
                        );
                        """
                    )
                    conn.execute(
                        "CREATE INDEX IF NOT EXISTS idx_persona_events_taxon ON persona_events(taxon_id);"
                    )
                self._degraded = False
            except (sqlite3.Error, OSError):
                self._degraded = True

    def _next_streak(self, prev_date: str, prev_streak: int, prev_best: int, today: date) -> tuple[int, int, str]:
        today_s = today.isoformat()
        if prev_date == today_s:
            cur = max(1, prev_streak)
        elif prev_date == (today - timedelta(days=1)).isoformat():
            cur = max(1, prev_streak + 1)
        else:
            cur = 1
        return cur, max(prev_best, cur), today_s

    def get_stats(self, taxon_id: str) -> PersonaStats:
        sid = validate_taxon_id(taxon_id)
        with self._lock:
            if self._degraded:
                return self._fallback_mem.get(sid, PersonaStats(taxon_id=sid))
            try:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT * FROM persona_stats WHERE taxon_id = ?",
                        (sid,),
                    ).fetchone()
                if row is None:
                    return PersonaStats(taxon_id=sid)
                return PersonaStats(
                    taxon_id=str(row["taxon_id"]),
                    activations=int(row["activations"]),
                    successes=int(row["successes"]),
                    failures=int(row["failures"]),
                    xp=int(row["xp"]),
                    current_streak=int(row["current_streak"]),
                    best_streak=int(row["best_streak"]),
                    last_active_date=str(row["last_active_date"]),
                    last_used_utc=str(row["last_used_utc"]),
                )
            except (sqlite3.Error, OSError):
                self._degraded = True
                return self._fallback_mem.get(sid, PersonaStats(taxon_id=sid))

    def _apply_event(
        self,
        taxon_id: str,
        *,
        event_type: str,
        act_delta: int,
        succ_delta: int,
        fail_delta: int,
        base_xp: int,
    ) -> PersonaStats:
        sid = validate_taxon_id(taxon_id)
        now_utc = datetime.now(timezone.utc)
        ts_iso = now_utc.isoformat()
        today = now_utc.date()

        with self._lock:
            cur_stats = self.get_stats(sid)
            new_streak, new_best, today_s = self._next_streak(
                cur_stats.last_active_date,
                cur_stats.current_streak,
                cur_stats.best_streak,
                today,
            )
            streak_bonus = min(XP_STREAK_CAP, max(0, new_streak - 1) * XP_STREAK_STEP)
            xp_delta = base_xp + streak_bonus
            updated = PersonaStats(
                taxon_id=sid,
                activations=cur_stats.activations + act_delta,
                successes=cur_stats.successes + succ_delta,
                failures=cur_stats.failures + fail_delta,
                xp=cur_stats.xp + xp_delta,
                current_streak=new_streak,
                best_streak=new_best,
                last_active_date=today_s,
                last_used_utc=ts_iso,
            )
            self._fallback_mem[sid] = updated
            if self._degraded:
                return updated
            try:
                with self._connect() as conn:
                    conn.execute(
                        """
                        INSERT INTO persona_stats (
                            taxon_id, activations, successes, failures, xp,
                            current_streak, best_streak, last_active_date, last_used_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(taxon_id) DO UPDATE SET
                            activations = excluded.activations,
                            successes = excluded.successes,
                            failures = excluded.failures,
                            xp = excluded.xp,
                            current_streak = excluded.current_streak,
                            best_streak = excluded.best_streak,
                            last_active_date = excluded.last_active_date,
                            last_used_utc = excluded.last_used_utc;
                        """,
                        (
                            updated.taxon_id,
                            updated.activations,
                            updated.successes,
                            updated.failures,
                            updated.xp,
                            updated.current_streak,
                            updated.best_streak,
                            updated.last_active_date,
                            updated.last_used_utc,
                        ),
                    )
                    conn.execute(
                        "INSERT INTO persona_events (taxon_id, event_type, xp_delta, ts_utc) VALUES (?, ?, ?, ?)",
                        (sid, event_type, xp_delta, ts_iso),
                    )
                    conn.execute(
                        """
                        DELETE FROM persona_events
                        WHERE id NOT IN (
                            SELECT id FROM persona_events ORDER BY id DESC LIMIT ?
                        );
                        """,
                        (MAX_EVENTS_LOG,),
                    )
                return updated
            except (sqlite3.Error, OSError):
                self._degraded = True
                return updated

    def record_activation(self, taxon_id: str) -> PersonaStats:
        return self._apply_event(
            taxon_id,
            event_type="activation",
            act_delta=1,
            succ_delta=0,
            fail_delta=0,
            base_xp=XP_ACTIVATION,
        )

    def record_outcome(self, taxon_id: str, *, success: bool) -> PersonaStats:
        if success:
            return self._apply_event(
                taxon_id,
                event_type="outcome_success",
                act_delta=0,
                succ_delta=1,
                fail_delta=0,
                base_xp=XP_SUCCESS,
            )
        return self._apply_event(
            taxon_id,
            event_type="outcome_failure",
            act_delta=0,
            succ_delta=0,
            fail_delta=1,
            base_xp=XP_FAILURE,
        )

    def reset_persona(self, taxon_id: str) -> None:
        sid = validate_taxon_id(taxon_id)
        with self._lock:
            self._fallback_mem.pop(sid, None)
            if self._degraded:
                return
            try:
                with self._connect() as conn:
                    conn.execute("DELETE FROM persona_stats WHERE taxon_id = ?", (sid,))
                    conn.execute("DELETE FROM persona_events WHERE taxon_id = ?", (sid,))
            except (sqlite3.Error, OSError):
                self._degraded = True

    def close(self) -> None:
        """Mantido para simetria de ciclo de vida; conexões usam context manager curto."""
        return


_GLOBAL_STORE: PersonaTelemetryStore | None = None
_GLOBAL_LOCK = threading.Lock()


def get_telemetry_store() -> PersonaTelemetryStore:
    global _GLOBAL_STORE
    with _GLOBAL_LOCK:
        if _GLOBAL_STORE is None:
            _GLOBAL_STORE = PersonaTelemetryStore()
        return _GLOBAL_STORE
