"""Persistent per-operator preference, independent of persona and project."""
from PyQt6.QtCore import QSettings

def _settings():
    return QSettings("POLIA", "SYNTH Studio")

def xclip_enabled():
    return _settings().value("output/xclip_diagnostics", False, type=bool)

def set_xclip_enabled(enabled):
    settings = _settings()
    settings.setValue("output/xclip_diagnostics", bool(enabled))
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError("Não foi possível salvar a preferência xclip.")
