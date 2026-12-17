from __future__ import annotations
import hashlib
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class ClipSlot:
    slot: int           # 1 (v1 / Ctrl+V) | 2 (v2 / Ctrl+B)
    text: str
    sha256: str
    ts_mono: float
    size_bytes: int


class DualClipboardRing:
    MAX_BYTES = 1_048_576      # 1 MiB por slot
    MIN_CAPTURE_GAP_S = 0.080  # 80 ms debounce contra eventos duplicados X11

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._slots: deque[ClipSlot] = deque(maxlen=2)
        self._last_paste_hash: str | None = None
        self._last_paste_until: float = 0.0
        self._last_capture_ts: float = 0.0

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
            return new_v1

    def get(self, slot: int) -> str | None:
        with self._lock:
            idx = slot - 1
            if idx < 0 or idx >= len(self._slots):
                return None
            return self._slots[idx].text

    def swap(self) -> None:
        with self._lock:
            if len(self._slots) == 2:
                a, b = self._slots[0], self._slots[1]
                self._slots.clear()
                self._slots.append(ClipSlot(1, b.text, b.sha256, b.ts_mono, b.size_bytes))
                self._slots.append(ClipSlot(2, a.text, a.sha256, a.ts_mono, a.size_bytes))

    def clear(self) -> None:
        with self._lock:
            self._slots.clear()


def check_x11_secret_hint() -> bool:
    """Fail-closed: aborta captura se dono do CLIPBOARD expuser MIME de senha."""
    try:
        r = subprocess.run(
            ["xclip", "-o", "-selection", "clipboard", "-t", "TARGETS"],
            capture_output=True, text=True, timeout=0.25, check=False,
        )
    except Exception:
        return True
    targets = set(r.stdout.splitlines())
    blocked = {
        "x-kde-passwordManagerHint",
        "application/x-password-manager",
        "org.gnome.keyring.encrypted",
    }
    return bool(targets & blocked)


def paste_slot_x11(
    slot_text: str,
    restore_text: str | None,
    ring: DualClipboardRing,
    *,
    settle_delay_s: float = 0.035,
    restore_delay_s: float = 0.180,
) -> None:
    """Requer: xclip + xdotool (sessão X11). Em Wayland exige wtype/ydotool."""
    ring.suppress_next(slot_text, ttl_s=restore_delay_s + 0.250)
    subprocess.run(
        ["xclip", "-i", "-selection", "clipboard"],
        input=slot_text, text=True, timeout=0.5, check=True,
    )
    time.sleep(settle_delay_s)
    subprocess.run(
        ["xdotool", "key", "--clearmodifiers", "ctrl+v"],
        timeout=0.5, check=True,
    )
    if restore_text is not None and restore_text != slot_text:
        time.sleep(restore_delay_s)
        ring.suppress_next(restore_text, ttl_s=0.350)
        subprocess.run(
            ["xclip", "-i", "-selection", "clipboard"],
            input=restore_text, text=True, timeout=0.5, check=True,
        )
