"""Motor de Skins real (v1.2.0): extrai cores da skin QSS, resolve via Lua e aplica em todo o QApplication."""
from __future__ import annotations

import re
from typing import Any, Callable

from synth_prompt.core.lua_bridge import LuaMotorBridge

_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\([^)]+\)")


def _extract_colors_from_qss(qss: str) -> tuple[dict[str, str], list[str]]:
    hints: dict[str, str] = {}
    if not qss:
        return hints, []
    raw_colors = _COLOR_RE.findall(qss)[:60]

    def _grab(block_pat: str, prop_pat: str) -> str | None:
        for m in re.finditer(block_pat, qss, flags=re.IGNORECASE | re.DOTALL):
            pm = re.search(prop_pat, m.group(1), flags=re.IGNORECASE)
            if pm:
                cm = _COLOR_RE.search(pm.group(1))
                if cm:
                    return cm.group(0)
        return None

    bg = _grab(r"(?:QMainWindow|QWidget)\s*\{([^}]*)\}", r"background(?:-color)?\s*:\s*([^;]+)")
    surf = _grab(r"(?:QFrame|QTabWidget::pane|QListWidget|QPlainTextEdit)\s*\{([^}]*)\}", r"background(?:-color)?\s*:\s*([^;]+)")
    accent = _grab(r"(?:selected|QPushButton:hover|QSlider::handle|QTabBar::tab:selected)[^{]*\{([^}]*)\}", r"(?:background(?:-color)?|border(?:-color)?)\s*:\s*([^;]+)")
    accent2 = _grab(r"QPushButton[^{]*\{([^}]*)\}", r"border(?:-color)?\s*:\s*([^;]+)")
    if bg:
        hints["bg"] = bg
    if surf:
        hints["surface"] = surf
    if accent:
        hints["accent"] = accent
    if accent2:
        hints["accent2"] = accent2
    return hints, raw_colors


def _fallback_tokens(skin_id: str, skin_name: str, scale_pct: int, high_contrast: bool) -> dict[str, Any]:
    font_px = max(10, min(18, round(12 * scale_pct / 100)))
    return {
        "skin_id": skin_id, "skin_name": skin_name, "is_light": False,
        "bg": "#061329", "bg_alt": "#0C2142", "bg_deep": "#040B1A",
        "surface": "#0E254C", "surface_alt": "#163569",
        "surface_glass": "rgba(14, 37, 76, 205)", "card_glass": "rgba(8, 25, 58, 220)",
        "accent": "#38BDF8", "accent2": "#818CF8",
        "text": "#FFFFFF" if high_contrast else "#F1F5F9", "muted": "#94A3B8",
        "border": "#38BDF8", "border_w": 2 if high_contrast else 1,
        "btn_bg": "#15325F", "btn_hover": "#1E4480", "btn_text": "#FFFFFF",
        "sel_bg": "#0284C7", "sel_text": "#FFFFFF",
        "good": "#34D399", "warn": "#FBBF24", "danger": "#FB7185",
        "font_px": font_px, "title_px": font_px + 4, "pad_v": 5, "pad_h": 10,
    }


def _build_tokenized_qss(t: dict[str, Any]) -> str:
    bw = int(t.get("border_w", 1))
    fp = int(t.get("font_px", 12))
    tp = int(t.get("title_px", 16))
    pv = int(t.get("pad_v", 5))
    ph = int(t.get("pad_h", 10))
    return f"""
/* === MOTOR_HOME v1.2.0 — SKIN TOKENIZADA VIA LUA ({t['skin_name']}) === */
QWidget {{
    background-color: {t['bg']};
    color: {t['text']};
    font-size: {fp}px;
}}
QDialog, QMessageBox {{
    background-color: {t['bg']};
    color: {t['text']};
}}
QLabel {{
    background-color: transparent;
    color: {t['text']};
}}
QLabel#launcherTitle {{
    font-size: {tp + 1}px;
    font-weight: 900;
    color: {t['text']};
}}
QLabel#launcherAccent {{
    font-weight: 800;
    color: {t['accent']};
}}
QLabel#launcherMuted {{
    color: {t['muted']};
}}
QWidget#launcherPage {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {t['bg_deep']}, stop:0.5 {t['bg_alt']}, stop:1 {t['bg']});
}}
QFrame#blueGlassPanel {{
    background-color: {t['surface_glass']};
    border: {bw}px solid {t['border']};
    border-radius: 12px;
}}
QFrame#blueGlassCard {{
    background-color: {t['card_glass']};
    border: {bw}px solid {t['accent']};
    border-radius: 10px;
}}
QFrame#skinBar, QFrame#motorCard {{
    background-color: {t['surface']};
    border: {bw}px solid {t['border']};
    border-radius: 8px;
}}
QTabWidget::pane {{
    border: {bw}px solid {t['border']};
    background-color: {t['bg']};
    border-radius: 6px;
}}
QTabBar::tab {{
    background-color: {t['surface']};
    color: {t['muted']};
    border: {bw}px solid {t['border']};
    border-bottom: none;
    padding: {pv + 1}px {ph + 2}px;
    margin-right: 3px;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    font-weight: 700;
}}
QTabBar::tab:selected {{
    background-color: {t['sel_bg']};
    color: {t['sel_text']};
    border-color: {t['accent2']};
}}
QTabBar::tab:hover:!selected {{
    background-color: {t['btn_hover']};
    color: {t['text']};
}}
QListWidget, QListWidget#taxList, QTableWidget, QTreeWidget {{
    background-color: {t['bg_deep']};
    alternate-background-color: {t['surface_alt']};
    color: {t['text']};
    border: {bw}px solid {t['border']};
    border-radius: 7px;
    gridline-color: {t['border']};
}}
QListWidget::item, QTableWidget::item {{
    padding: 3px 6px;
}}
QListWidget::item:selected, QListWidget#taxList::item:selected, QTableWidget::item:selected {{
    background-color: {t['sel_bg']};
    color: {t['sel_text']};
    border-left: 4px solid {t['accent2']};
    font-weight: 800;
}}
QHeaderView::section {{
    background-color: {t['surface']};
    color: {t['accent']};
    border: {bw}px solid {t['border']};
    padding: 4px 6px;
    font-weight: 800;
}}
QLineEdit, QPlainTextEdit, QTextEdit {{
    background-color: {t['bg_deep']};
    color: {t['text']};
    border: {bw}px solid {t['border']};
    border-radius: 6px;
    padding: {pv}px {ph}px;
    selection-background-color: {t['sel_bg']};
    selection-color: {t['sel_text']};
}}
QComboBox {{
    background-color: {t['btn_bg']};
    color: {t['btn_text']};
    border: {bw}px solid {t['border']};
    border-radius: 6px;
    padding: {pv - 1}px {ph}px;
    font-weight: 700;
}}
QComboBox QAbstractItemView {{
    background-color: {t['surface']};
    color: {t['text']};
    border: {bw}px solid {t['accent']};
    selection-background-color: {t['sel_bg']};
    selection-color: {t['sel_text']};
}}
QPushButton {{
    background-color: {t['btn_bg']};
    color: {t['btn_text']};
    border: {bw}px solid {t['border']};
    border-radius: 7px;
    padding: {pv}px {ph}px;
    font-weight: 700;
}}
QPushButton:hover {{
    background-color: {t['btn_hover']};
    border-color: {t['accent']};
}}
QPushButton:checked {{
    background-color: {t['sel_bg']};
    color: {t['sel_text']};
    border-color: {t['accent2']};
}}
QPushButton:disabled {{
    color: {t['muted']};
    background-color: {t['bg_alt']};
}}
QPushButton#articulateBtn {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['sel_bg']}, stop:1 {t['accent']});
    color: {t['sel_text']};
    font-size: {fp + 2}px;
    font-weight: 900;
    border: 2px solid {t['accent2']};
    border-radius: 9px;
    padding: 9px 20px;
}}
QPushButton#dockCopyBtn {{
    background-color: {t['good']};
    color: #062218;
    font-weight: 900;
    border: {bw}px solid {t['text']};
    border-radius: 7px;
    padding: {pv + 1}px {ph + 4}px;
}}
QPushButton#dockCopyBtn:hover {{
    background-color: {t['accent']};
    color: {t['sel_text']};
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: {t['bg_deep']};
    border: 1px solid {t['border']};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {t['accent']};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background: {t['accent2']};
    border: 1.5px solid {t['text']};
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: {t['bg_deep']};
    width: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: {t['border']};
    border-radius: 5px;
    min-height: 24px;
}}
QMenu {{
    background-color: {t['surface']};
    color: {t['text']};
    border: {bw}px solid {t['accent']};
}}
QMenu::item:selected {{
    background-color: {t['sel_bg']};
    color: {t['sel_text']};
}}
QToolTip {{
    background-color: {t['surface']};
    color: {t['text']};
    border: 1px solid {t['accent']};
    padding: 4px;
}}
"""


def build_skin_bundle(
    *,
    skin_id: str,
    scale_pct: int,
    high_contrast: bool,
    opacity_pct: int,
    lua_bridge: LuaMotorBridge | None,
    load_skin_qss_fn: Callable[[str], tuple[Any, str]],
    skins_map: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    from synth_prompt.ui.oklch_skin_engine import (
        BUILTIN_SKINS as OKLCH_BUILTIN_SKINS,
        build_global_qss,
        resolve_from_descriptor,
        resolve_skin as resolve_oklch_skin,
    )

    desc, base_qss = load_skin_qss_fn(skin_id)
    eff_desc = desc if desc is not None else skins_map.get(skin_id)
    skin_name = getattr(eff_desc, "name", skin_id) if eff_desc is not None else skin_id

    # 1. Resolve paleta autoritativa (OKLCH/APCA ou SkinDescriptor .json/.wsz — nunca poluída por styles.qss)
    auth_tokens: dict[str, Any] = {}
    if skin_id in OKLCH_BUILTIN_SKINS:
        auth_tokens = resolve_oklch_skin(
            skin_id,
            scale_pct=scale_pct,
            high_contrast=high_contrast,
            opacity_pct=opacity_pct,
        )
    elif eff_desc is not None and hasattr(eff_desc, "bg"):
        auth_tokens = resolve_from_descriptor(
            eff_desc,
            scale_pct=scale_pct,
            high_contrast=high_contrast,
            opacity_pct=opacity_pct,
        )

    # 2. Extrai apenas o override específico da skin (descarta styles.qss comum)
    marker = "/* === SKIN OVERRIDE:"
    override_qss = ""
    if marker in base_qss:
        parts = base_qss.split(marker, 1)[1].split("*/", 1)
        override_qss = parts[1].strip() if len(parts) == 2 else ""

    hints, raw_colors = _extract_colors_from_qss(override_qss or base_qss)
    if auth_tokens:
        hints = dict(hints or {})
        hints.update({
            "bg": auth_tokens["bg_deep"],
            "surface": auth_tokens["surface"],
            "text": auth_tokens["text"],
            "accent": auth_tokens["accent"],
            "border": auth_tokens["border"],
        })
        raw_colors = [
            auth_tokens["bg_deep"],
            auth_tokens["surface"],
            auth_tokens["accent"],
            auth_tokens["text"],
            auth_tokens["border"],
        ]

    # 3. Mantém compatibilidade com quaisquer chaves extras do skin_tokens.lua
    lua_tokens: dict[str, Any] = {}
    if lua_bridge is not None:
        try:
            res = lua_bridge.call("skin_tokens", "resolve", {
                "skin_id": skin_id,
                "skin_name": skin_name,
                "scale_pct": scale_pct,
                "high_contrast": high_contrast,
                "opacity_pct": opacity_pct,
                "hints": hints,
                "raw_colors": raw_colors,
            })
            if isinstance(res, dict):
                lua_tokens = res
        except Exception:
            lua_tokens = {}
    if not lua_tokens:
        lua_tokens = _fallback_tokens(skin_id, skin_name, scale_pct, high_contrast)

    tokens = dict(lua_tokens)
    tokens.update(auth_tokens)

    # 4. Combina regras legadas tokenizadas + QSS perceptual completo (com geometria, radius e fonte)
    legacy_qss = _build_tokenized_qss(tokens)
    modern_qss = build_global_qss(tokens)
    full_qss = f"{legacy_qss}\n\n/* === OKLCH/APCA GLOBAL SKIN: {skin_id} === */\n{modern_qss}"
    return tokens, full_qss
