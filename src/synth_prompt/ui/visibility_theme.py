"""Camada QSS de alta visibilidade, contraste WCAG AA/AAA e escala dinâmica de fonte para PyQt6."""
from __future__ import annotations


def build_visibility_qss(scale_pct: int = 115, high_contrast: bool = True) -> str:
    """Gera QSS complementar aplicado após a skin para eliminar texto apagado, listas ilegíveis e controles espremidos."""
    scale = max(90, min(145, int(scale_pct))) / 100.0
    base_px = max(12, round(13 * scale))
    tab_px = max(12, round(13 * scale))
    btn_px = max(12, round(12.5 * scale))
    item_px = max(12, round(13 * scale))
    mono_px = max(12, round(13 * scale))

    if high_contrast:
        bg_main = "#0B1120"
        bg_panel = "#111827"
        bg_alt = "#172033"
        bg_hover = "#1E293B"
        fg_main = "#F8FAFC"
        fg_muted = "#CBD5E1"
        border_col = "#475569"
        border_hi = "#38BDF8"
        sel_bg = "#0284C7"
        sel_border = "#7DD3FC"
        chk_bg = "#059669"
        chk_border = "#34D399"
    else:
        bg_main = "#0F172A"
        bg_panel = "#162032"
        bg_alt = "#1C2940"
        bg_hover = "#24344D"
        fg_main = "#F1F5F9"
        fg_muted = "#CBD5E1"
        border_col = "#334155"
        border_hi = "#38BDF8"
        sel_bg = "#0369A1"
        sel_border = "#38BDF8"
        chk_bg = "#047857"
        chk_border = "#10B981"

    return f"""
/* === SYNTH-PROMPT VISIBILITY OVERLAY (v0.7.1) === */
QWidget {{
    font-size: {base_px}px;
}}

QLabel {{
    color: {fg_main};
}}

QLabel#launcherMuted {{
    color: {fg_muted};
}}

/* Abas amplas e de alto contraste */
QTabWidget::pane {{
    border: 1px solid {border_col};
    border-radius: 6px;
    background-color: {bg_main};
}}

QTabBar::tab {{
    background-color: {bg_panel};
    color: {fg_muted};
    border: 1px solid {border_col};
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 9px 15px;
    margin-right: 4px;
    font-size: {tab_px}px;
    font-weight: 700;
}}

QTabBar::tab:hover {{
    background-color: {bg_hover};
    color: #FFFFFF;
}}

QTabBar::tab:selected {{
    background-color: {bg_hover};
    color: #FFFFFF;
    border: 1px solid {border_hi};
    border-top: 3px solid {border_hi};
    border-bottom: 2px solid {bg_hover};
}}

/* Botões nítidos com estado :checked inconfundível */
QPushButton {{
    background-color: {bg_panel};
    color: {fg_main};
    border: 1px solid {border_col};
    border-radius: 6px;
    padding: 6px 12px;
    font-size: {btn_px}px;
    font-weight: 700;
}}

QPushButton:hover {{
    background-color: {bg_hover};
    border-color: {border_hi};
    color: #FFFFFF;
}}

QPushButton:pressed {{
    background-color: {sel_bg};
    color: #FFFFFF;
}}

QPushButton:checked {{
    background-color: {chk_bg};
    color: #FFFFFF;
    border: 2px solid {chk_border};
}}

QPushButton:disabled {{
    background-color: #0F172A;
    color: #64748B;
    border-color: #1E293B;
}}

/* Combos e Inputs legíveis */
QComboBox, QLineEdit {{
    background-color: {bg_panel};
    color: {fg_main};
    border: 1px solid {border_col};
    border-radius: 6px;
    padding: 6px 10px;
    font-size: {base_px}px;
    selection-background-color: {sel_bg};
    selection-color: #FFFFFF;
}}

QComboBox:hover, QLineEdit:focus, QComboBox:focus {{
    border: 1.5px solid {border_hi};
}}

QComboBox QAbstractItemView {{
    background-color: {bg_panel};
    color: {fg_main};
    border: 1.5px solid {border_hi};
    selection-background-color: {sel_bg};
    selection-color: #FFFFFF;
    outline: 0;
    padding: 4px;
}}

QCheckBox {{
    color: {fg_main};
    font-weight: 600;
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border: 1.5px solid {border_col};
    border-radius: 4px;
    background-color: {bg_panel};
}}

QCheckBox::indicator:checked {{
    background-color: {chk_bg};
    border: 1.5px solid {chk_border};
}}

/* Listas e Tabelas — elimina linhas brancas ilegiveis */
QListWidget, QTableWidget, QPlainTextEdit, QTextBrowser {{
    background-color: {bg_main};
    alternate-background-color: {bg_alt};
    color: {fg_main};
    border: 1px solid {border_col};
    border-radius: 6px;
    font-size: {item_px}px;
    selection-background-color: {sel_bg};
    selection-color: #FFFFFF;
    outline: 0;
}}

QListWidget::item {{
    padding: 7px 10px;
    border-bottom: 1px solid #1E293B;
    color: {fg_main};
}}

QListWidget::item:hover {{
    background-color: {bg_hover};
}}

QListWidget::item:selected {{
    background-color: {sel_bg};
    color: #FFFFFF;
    font-weight: 700;
    border-left: 4px solid {sel_border};
}}

QTableWidget {{
    gridline-color: #1E293B;
}}

QTableWidget::item {{
    padding: 6px 8px;
    color: {fg_main};
}}

QTableWidget::item:selected {{
    background-color: {sel_bg};
    color: #FFFFFF;
}}

QHeaderView::section {{
    background-color: {bg_panel};
    color: #FFFFFF;
    border: 1px solid {border_col};
    padding: 7px 10px;
    font-weight: 800;
    font-size: {btn_px}px;
}}

QPlainTextEdit {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: {mono_px}px;
    padding: 10px;
}}

/* Barras de rolagem visíveis */
QScrollBar:vertical {{
    background: {bg_main};
    width: 12px;
    border-radius: 6px;
}}
QScrollBar::handle:vertical {{
    background: #475569;
    min-height: 28px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{
    background: {border_hi};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""
