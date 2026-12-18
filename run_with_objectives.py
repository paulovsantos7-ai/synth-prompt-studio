#!/usr/bin/env python3
"""Launcher unificado: filtro de Objetivos (v1.9.0) + Modo Recepção/Logs (v1.8.0 opcional)."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from synth_prompt.system.runtime_diagnostics import install_capture, install_qt_capture
if __name__ == "__main__" and len(sys.argv) == 1:
    install_capture()
    install_qt_capture()

from robin_boot_client import RobinBoot
_robin = RobinBoot("PyQt6") if __name__ == "__main__" and len(sys.argv) == 1 else None

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtWidgets import QApplication, QMainWindow

from synth_prompt.ui.archetype_inventory import ArchetypeInventoryWidget
from synth_prompt.ui.objective_filter_bar import attach_objective_filter

try:
    from synth_prompt.ui.perf_monitor_panel import attach_perf_monitor
except ImportError:
    attach_perf_monitor = None  # type: ignore[assignment]


class _StudioAutoBinder(QObject):
    """Acopla recursos via QEvent.Type.Show (suporta widgets ansiosos e lazy sem polling)."""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Show:
            if isinstance(obj, ArchetypeInventoryWidget) and getattr(obj, "_sp_obj_ctrl", None) is None:
                attach_objective_filter(obj)
            elif (
                attach_perf_monitor is not None
                and isinstance(obj, QMainWindow)
                and obj.width() >= 600
                and getattr(obj, "_sp_reception_gov", None) is None
            ):
                ctrl = attach_perf_monitor(obj, auto_show_tab=False)
                ctrl.governor.log("SYS", "INFO", "Objetivos (v1.9.0) + Recepção/Logs acoplados.")
        return False


_binder: _StudioAutoBinder | None = None
_orig_exec = QApplication.exec


def _patched_exec():
    global _binder
    app = QApplication.instance()
    if app is not None and _binder is None:
        _binder = _StudioAutoBinder(app)
        app.installEventFilter(_binder)
        _ev_show = QEvent(QEvent.Type.Show)
        for _w in list(app.allWidgets()):
            if _w.isVisible():
                _binder.eventFilter(_w, _ev_show)
    try:
        from synth_prompt.ui.clade_explainer import install_global_clade_explainer
        install_global_clade_explainer()
    except Exception as _ce_exc:
        print(f'[AVISO] CladeExplainer: {_ce_exc}', file=sys.stderr)
    if _robin is not None:
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, _robin.close)
    return _orig_exec()


QApplication.exec = staticmethod(_patched_exec)  # type: ignore[method-assign]

if __name__ == "__main__":
    runpy.run_module("synth_prompt", run_name="__main__")
