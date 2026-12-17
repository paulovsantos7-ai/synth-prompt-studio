from pathlib import Path

APP_NAME = "synth-prompt"
PACKAGE_ROOT = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_ROOT / "data"
UI_DIR = PACKAGE_ROOT / "ui"

USER_CONFIG_DIR = Path.home() / ".config" / APP_NAME
USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
LIBRARY_FILE = USER_CONFIG_DIR / "library.json"
REGISTRY_OVERRIDE_FILE = USER_CONFIG_DIR / "registry.json"
