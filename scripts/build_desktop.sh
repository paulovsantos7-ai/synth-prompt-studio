#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
PYINSTALLER_BIN="$PROJECT_ROOT/.venv/bin/pyinstaller"

[[ -x "$PYTHON_BIN" ]] || { echo "Erro: .venv ausente." >&2; exit 1; }
[[ -x "$PYINSTALLER_BIN" ]] || { echo "Erro: pyinstaller ausente na .venv." >&2; exit 1; }

echo ">>> 1/3 Gerando ícones PNG/ICO/SVG (stdlib, zero PIL)..."
"$PYTHON_BIN" src/synth_prompt/system/icon_gen.py assets/icons

echo ">>> 2/3 Empacotando --onedir com PyInstaller..."
"$PYINSTALLER_BIN" \
  --noconfirm --clean --windowed --onedir \
  --name synth-prompt \
  --icon assets/icons/synth-prompt.ico \
  --add-data "src/synth_prompt/data:synth_prompt/data" \
  --add-data "src/synth_prompt/ui/styles.qss:synth_prompt/ui" \
  --add-data "src/synth_prompt/ui/skins:synth_prompt/ui/skins" \
  --add-data "assets/icons:assets/icons" \
  --hidden-import PyQt6.sip \
  --hidden-import synth_prompt.ui.launcher \
  src/synth_prompt/__main__.py

echo ">>> 3/3 Registrando .desktop limpo no Linux Mint / Cinnamon..."
mkdir -p "$HOME/.local/share/applications"
DESKTOP_FILE="$HOME/.local/share/applications/synth-prompt.desktop"
cat << EOF > "$DESKTOP_FILE"
[Desktop Entry]
Type=Application
Name=SYNTH-PROMPT
Comment=Meta-Prompt Engineering Studio (LAZY_BOY / ULTRA_PARANOID)
Exec=$PROJECT_ROOT/dist/synth-prompt/synth-prompt
Icon=$PROJECT_ROOT/assets/icons/synth_256.png
Terminal=false
Categories=Development;Utility;
StartupWMClass=synth-prompt
EOF
chmod 644 "$DESKTOP_FILE"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" || true

echo "[OK] Executável: $PROJECT_ROOT/dist/synth-prompt/synth-prompt"
echo "[OK] Lançador:   $DESKTOP_FILE"
