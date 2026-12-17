#!/usr/bin/env python3
"""Inicia o synth-prompt com Modo Recepção + Aba opcional 'Desempenho & Logs' + HUD Mini-Log ativos."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMainWindow

from synth_prompt.ui.perf_monitor_panel import attach_perf_monitor

_orig_exec = QApplication.exec
_poll_timer: QTimer | None = None


def _try_attach() -> None:
    app = QApplication.instance()
    if app is None:
        return
    for w in app.topLevelWidgets():
        if isinstance(w, QMainWindow) and w.isVisible() and w.width() >= 600:
            ctrl = attach_perf_monitor(w, auto_show_tab=False)
            ctrl.governor.log("SYS", "INFO", "Acoplado ao estúdio. Use Ctrl+Shift+M (Aba), Ctrl+Shift+L (HUD), Ctrl+Shift+R (Recepção).")
            if _poll_timer is not None:
                _poll_timer.stop()
            break


def _patched_exec():
    global _poll_timer
    _poll_timer = QTimer()
    _poll_timer.timeout.connect(_try_attach)
    _poll_timer.start(350)
    try:
        return _orig_exec()
    finally:
        if _poll_timer is not None:
            _poll_timer.stop()


QApplication.exec = staticmethod(_patched_exec)  # type: ignore[method-assign]

if __name__ == "__main__":
    runpy.run_module("synth_prompt", run_name="__main__")
