#!/usr/bin/env bash
set -euo pipefail
BIN_PATH="$(command -v synth-prompt)"
DESKTOP_FILE="$HOME/.local/share/applications/synth-prompt.desktop"
mkdir -p "$(dirname "$DESKTOP_FILE")"

cat << DESKTOP > "$DESKTOP_FILE"
[Desktop Entry]
Name=Synth-Prompt Studio
Comment=Meta-Prompt Synthesizer with XCLIP Automation
Exec=$BIN_PATH
Terminal=false
Type=Application
Categories=Development;Utility;
DESKTOP

echo "Instalado em: $DESKTOP_FILE"
