"""Ultra Copy Cat [ALTO RISCO]: ring buffer dual-slot (v1/v2) + X11 paste seguro."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

SLOTS_CACHE_FILE = Path.home() / ".cache" / "synth-prompt" / "dual_clip_slots.json"

SECRET_MIME_TARGETS = frozenset({
    "x-kde-passwordManagerHint",
    "application/x-password-manager",
    "org.gnome.keyring.encrypted",
})


@dataclass(frozen=True)
class ClipSlot:
    slot: int
    text: str
    sha256: str
    ts_mono: float
    size_bytes: int


class DualClipboardRing:
    """Buffer LIFO thread-safe de 2 slots com dedupe, cap 1 MiB, debounce e suppress."""

    MAX_BYTES = 1_048_576
    MIN_CAPTURE_GAP_S = 0.080

    def __init__(self, cache_file: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._slots: deque[ClipSlot] = deque(maxlen=2)
        self._last_paste_hash: str | None = None
        self._last_paste_until: float = 0.0
        self._last_capture_ts: float = 0.0
        self._cache_file = cache_file

    def suppress_next(self, text: str, ttl_s: float = 0.350) -> None:
        h = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()
        with self._lock:
            self._last_paste_hash = h
            self._last_paste_until = time.monotonic() + ttl_s

    def ingest(self, text: str, *, is_secret: bool = False) -> ClipSlot | None:
        if is_secret or not text:
            return None
        raw = text.encode("utf-8", "replace")
        if len(raw) > self.MAX_BYTES:
            return None
        now = time.monotonic()
        h = hashlib.sha256(raw).hexdigest()
        with self._lock:
            if self._last_paste_hash == h and now <= self._last_paste_until:
                return None
            if self._slots and self._slots[0].sha256 == h:
                return None
            if (now - self._last_capture_ts) < self.MIN_CAPTURE_GAP_S:
                return None
            old_v1 = self._slots[0] if self._slots else None
            new_v1 = ClipSlot(1, text, h, now, len(raw))
            self._slots.clear()
            self._slots.append(new_v1)
            if old_v1 is not None:
                self._slots.append(
                    ClipSlot(2, old_v1.text, old_v1.sha256, old_v1.ts_mono, old_v1.size_bytes)
                )
            self._last_capture_ts = now
            self._persist_locked()
            return new_v1

    def get(self, slot: int) -> str | None:
        with self._lock:
            idx = slot - 1
            if idx < 0 or idx >= len(self._slots):
                return None
            return self._slots[idx].text

    def snapshot(self) -> tuple[ClipSlot | None, ClipSlot | None]:
        with self._lock:
            v1 = self._slots[0] if len(self._slots) >= 1 else None
            v2 = self._slots[1] if len(self._slots) >= 2 else None
            return v1, v2

    def swap(self) -> None:
        with self._lock:
            if len(self._slots) == 2:
                a, b = self._slots[0], self._slots[1]
                self._slots.clear()
                self._slots.append(ClipSlot(1, b.text, b.sha256, b.ts_mono, b.size_bytes))
                self._slots.append(ClipSlot(2, a.text, a.sha256, a.ts_mono, a.size_bytes))
                self._persist_locked()

    def clear(self) -> None:
        with self._lock:
            self._slots.clear()
            self._last_paste_hash = None
            self._last_paste_until = 0.0
            self._persist_locked()

    def _persist_locked(self) -> None:
        if self._cache_file is None:
            return
        try:
            self._cache_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "v1": self._slots[0].text if len(self._slots) >= 1 else None,
                "v2": self._slots[1].text if len(self._slots) >= 2 else None,
            }
            fd, tmp = tempfile.mkstemp(prefix=".dclip.", dir=str(self._cache_file.parent))
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.chmod(tmp, 0o600)
                os.replace(tmp, self._cache_file)
            except Exception:
                if os.path.exists(tmp):
                    os.unlink(tmp)
                raise
        except OSError:
            pass

    @classmethod
    def load_cached_slot(cls, slot: int, cache_file: Path = SLOTS_CACHE_FILE) -> str | None:
        if slot not in (1, 2) or not cache_file.exists():
            return None
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        val = data.get(f"v{slot}")
        return val if isinstance(val, str) and val else None


def check_x11_secret_hint() -> bool:
    """Fail-closed: retorna True se dono do CLIPBOARD anunciar MIME de senha ou xclip falhar."""
    try:
        r = subprocess.run(
            ["xclip", "-o", "-selection", "clipboard", "-t", "TARGETS"],
            capture_output=True,
            text=True,
            timeout=0.25,
            check=False,
        )
    except Exception:
        return True
    if r.returncode != 0:
        return True
    targets = {line.strip() for line in r.stdout.splitlines() if line.strip()}
    return bool(targets & SECRET_MIME_TARGETS)


def paste_slot_x11(
    slot_text: str,
    restore_text: str | None,
    ring: DualClipboardRing | None = None,
    *,
    settle_delay_s: float = 0.035,
    restore_delay_s: float = 0.180,
) -> None:
    """Escreve slot no X11 CLIPBOARD, sintetiza Ctrl+V via xdotool e restaura v1."""
    if ring is not None:
        ring.suppress_next(slot_text, ttl_s=restore_delay_s + 0.250)
    subprocess.run(
        ["xclip", "-i", "-selection", "clipboard"],
        input=slot_text,
        text=True,
        timeout=0.5,
        check=True,
    )
    time.sleep(settle_delay_s)
    subprocess.run(
        ["xdotool", "key", "--clearmodifiers", "ctrl+v"],
        timeout=0.5,
        check=True,
    )
    if restore_text is not None and restore_text != slot_text:
        time.sleep(restore_delay_s)
        if ring is not None:
            ring.suppress_next(restore_text, ttl_s=0.350)
        subprocess.run(
            ["xclip", "-i", "-selection", "clipboard"],
            input=restore_text,
            text=True,
            timeout=0.5,
            check=True,
        )
