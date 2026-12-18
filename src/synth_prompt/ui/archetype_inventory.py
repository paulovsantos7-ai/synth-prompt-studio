"""Inventário Rápido de Personas — grade clicável com retratos, filtro por palavra-chave e DNA visual."""
from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable

from PyQt6.QtCore import QRectF, Qt, pyqtSignal, QEvent, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

PERSONA_EXTS: tuple[str, ...] = (".png", ".webp", ".jpg", ".jpeg", ".svg")
_PIXMAP_CACHE: dict[tuple[str, str, int, bool, float], QPixmap] = {}


def _fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def resolve_personas_dir() -> Path:
    """Resolve o diretório assets/personas tanto em dev quanto empacotado."""
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        cand = meipass / "assets" / "personas"
        if cand.is_dir():
            return cand
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "assets" / "personas"
        if cand.is_dir():
            return cand
    return Path("assets/personas")


def find_persona_image(spec: Any, personas_dir: Path | None = None) -> Path | None:
    """Localiza retrato da persona em assets/personas/<id>.{png,webp,jpg,svg} ou via atributo persona_image."""
    if personas_dir is None:
        from synth_prompt.core.persona_plugins import portrait_path
        plugin_portrait = portrait_path(spec)
        if plugin_portrait is not None:
            return plugin_portrait
    pdir = resolve_personas_dir() if personas_dir is None else personas_dir
    if personas_dir is None and getattr(sys, "frozen", False):
        from synth_prompt.core.custom_personas import resolve_personas_dir as user_personas_dir
        local = find_persona_image(spec, user_personas_dir())
        if local is not None:
            return local
    custom = getattr(spec, "persona_image", None)
    if custom:
        cp = Path(str(custom))
        if not cp.is_absolute():
            cp = pdir / cp
        if cp.is_file():
            return cp

    sid = str(getattr(spec, "id", "") or "").strip()
    slug = _fold(str(getattr(spec, "archetype", "") or "")).replace(" ", "_")
    for stem in (sid, slug):
        if not stem:
            continue
        for ext in PERSONA_EXTS:
            cand = pdir / f"{stem}{ext}"
            if cand.is_file():
                return cand
    return None


def _initials(name: str) -> str:
    clean = "".join(ch if (ch.isalnum() or ch.isspace()) else " " for ch in str(name or ""))
    parts = [p for p in clean.split() if p]
    if not parts:
        return "P"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def render_persona_portrait(
    spec: Any,
    *,
    accent_hex: str,
    bg_hex: str,
    size: int = 86,
    selected: bool = False,
) -> QPixmap:
    """Renderiza retrato real da persona (assets/personas/) ou busto procedural em alta nitidez (2x)."""
    img_path = find_persona_image(spec)
    mtime = img_path.stat().st_mtime if img_path is not None else -1.0
    sid = str(getattr(spec, "id", "persona"))
    cache_key = (sid, f"{accent_hex}|{bg_hex}", size, selected, mtime)
    cached = _PIXMAP_CACHE.get(cache_key)
    if cached is not None:
        return cached

    scale = 2
    px_size = size * scale
    out = QPixmap(px_size, px_size)
    out.fill(Qt.GlobalColor.transparent)

    acc = QColor(accent_hex)
    bg = QColor(bg_hex)
    if not acc.isValid():
        acc = QColor("#38BDF8")
    if not bg.isValid():
        bg = QColor("#0F172A")

    radius = 16.0 * scale
    rect = QRectF(2.0 * scale, 2.0 * scale, px_size - 4.0 * scale, px_size - 4.0 * scale)

    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    p.setClipPath(clip)

    loaded_photo = False
    if img_path is not None:
        src = QPixmap(str(img_path))
        if not src.isNull():
            scaled = src.scaled(
                int(rect.width()),
                int(rect.height()),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, (scaled.width() - int(rect.width())) // 2)
            sy = max(0, (scaled.height() - int(rect.height())) // 2)
            p.drawPixmap(int(rect.x()), int(rect.y()), scaled, sx, sy, int(rect.width()), int(rect.height()))
            # Vinheta sutil na base para contraste de leitura
            vig = QLinearGradient(rect.left(), rect.center().y(), rect.left(), rect.bottom())
            vig.setColorAt(0.0, QColor(0, 0, 0, 0))
            vig.setColorAt(1.0, QColor(0, 0, 0, 120))
            p.fillRect(rect, vig)
            loaded_photo = True

    if not loaded_photo:
        # Retrato procedural de persona (auréola + busto + monograma)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        c_top = QColor(bg).darker(115)
        c_bot = QColor(acc)
        c_bot.setAlpha(95)
        grad.setColorAt(0.0, c_top)
        grad.setColorAt(1.0, bg)
        p.fillRect(rect, grad)

        halo = QRadialGradient(rect.center().x(), rect.top() + rect.height() * 0.38, rect.width() * 0.62)
        halo_c = QColor(acc)
        halo_c.setAlpha(110 if selected else 72)
        halo.setColorAt(0.0, halo_c)
        halo.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 0))
        p.fillRect(rect, halo)

        # Anel orbital geométrico atrás do busto
        ring_pen = QPen(QColor(acc.red(), acc.green(), acc.blue(), 110), 1.4 * scale)
        p.setPen(ring_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(
            QRectF(
                rect.center().x() - rect.width() * 0.30,
                rect.top() + rect.height() * 0.10,
                rect.width() * 0.60,
                rect.width() * 0.60,
            )
        )

        # Silhueta do busto (cabeça + ombros)
        sil_col = QColor(245, 248, 255, 225) if bg.lightness() < 130 else QColor(18, 24, 38, 220)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sil_col)

        head_r = rect.width() * 0.165
        head_cx = rect.center().x()
        head_cy = rect.top() + rect.height() * 0.37
        p.drawEllipse(QRectF(head_cx - head_r, head_cy - head_r, head_r * 2, head_r * 2))

        shoulders = QPainterPath()
        sh_top = head_cy + head_r * 1.12
        sh_w = rect.width() * 0.39
        shoulders.moveTo(head_cx - sh_w, rect.bottom() + 4 * scale)
        shoulders.cubicTo(
            head_cx - sh_w,
            sh_top,
            head_cx + sh_w,
            sh_top,
            head_cx + sh_w,
            rect.bottom() + 4 * scale,
        )
        shoulders.closeSubpath()
        p.drawPath(shoulders)

        # Monograma discreto no peito da persona
        mono = _initials(str(getattr(spec, "archetype", "P")))
        p.setPen(bg if bg.lightness() < 130 else QColor("#FFFFFF"))
        f = QFont("Sans Serif")
        f.setPixelSize(int(12 * scale))
        f.setWeight(QFont.Weight.Black)
        p.setFont(f)
        p.drawText(
            QRectF(rect.left(), rect.top() + rect.height() * 0.64, rect.width(), rect.height() * 0.30),
            Qt.AlignmentFlag.AlignCenter,
            mono,
        )

    # Borda de luz (rim border)
    p.setClipping(False)
    border_pen = QPen(acc if selected else QColor(acc.red(), acc.green(), acc.blue(), 165), (2.4 if selected else 1.4) * scale)
    p.setPen(border_pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect, radius, radius)

    # Micro-selo indicador de status no canto inferior direito (foto real vs. busto procedural)
    badge_d = 18 * scale
    bx = rect.right() - badge_d - 4 * scale
    by = rect.bottom() - badge_d - 4 * scale
    badge_rect = QRectF(bx, by, badge_d, badge_d)
    p.setPen(QPen(acc, 1.2 * scale))
    p.setBrush(QColor(bg.red(), bg.green(), bg.blue(), 225))
    p.drawEllipse(badge_rect)

    glyph = str(getattr(spec, "icon", "✦"))
    gf = QFont("Sans Serif")
    gf.setPixelSize(int(10 * scale))
    p.setFont(gf)
    p.setPen(QColor("#F8FAFC") if bg.lightness() < 130 else QColor("#0F172A"))
    p.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, glyph)

    p.end()
    out.setDevicePixelRatio(scale)
    _PIXMAP_CACHE[cache_key] = out
    return out


def _short_kingdom(kingdom: str) -> tuple[str, str]:
    raw = str(kingdom or "Geral")
    low = _fold(raw)
    if "investig" in low:
        return ("🔍", "Investigatio")
    if "architect" in low or "codex" in low or "techn" in low:
        return ("🧬", "Architectura")
    if "strateg" in low or "mercat" in low:
        return ("🔥", "Strategia")
    if "poies" in low or "ars" in low or "art" in low:
        return ("👁️", "Poiesis")
    if "paideia" in low or "didact" in low:
        return ("📚", "Paideia")
    if "praxis" in low or "operat" in low:
        return ("⚙️", "Praxis")
    clean = raw.replace("Regnum ", "").split("(", 1)[0].strip()
    return ("✦", clean or "Geral")


CURATED_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("🧬 Código / ABI", "codigo"),
    ("📜 Memória / Timeline", "memoria"),
    ("🔥 Marketing / Guerrilha", "marketing"),
    ("👁️ Semiótica / Visual", "semiotica"),
    ("🛡️ Auditoria / Risco", "auditoria"),
    ("🔍 OSINT / Pesquisa", "osint"),
    ("🏗️ Arquitetura", "arquitetura"),
    ("⚡ Estratégia", "estrategia"),
)


class ArchetypeSlotCard(QFrame):
    """Card clicável de Persona com retrato visual, reino e indicadores de DNA (R/C/P)."""

    clicked = pyqtSignal(object)
    double_clicked = pyqtSignal(object)
    # SYNTH_PERSONA_CARD_V2
    quick_copy_requested = pyqtSignal(object)
    edit_requested = pyqtSignal(object)
    delete_requested = pyqtSignal(object)
    telemetry_action = pyqtSignal(object, str)

    def __init__(self, spec: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._selected = False
        self._tokens: dict[str, Any] = {}

        self.setObjectName("inventorySlot")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(196)
        self.setMinimumWidth(164)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(5)
        k_icon, k_name = _short_kingdom(getattr(spec, "kingdom", ""))
        self.dot_lbl = QLabel("●")
        self.dot_lbl.setFixedWidth(12)
        self.kingdom_lbl = QLabel(f"{k_icon} {k_name}")
        self.active_badge = QLabel("ATIVO")
        self.active_badge.setVisible(False)
        top.addWidget(self.dot_lbl)
        top.addWidget(self.kingdom_lbl, 1)
        top.addWidget(self.active_badge)
        lay.addLayout(top)

        # Retrato da Persona (substitui o ícone solto)
        self.portrait_lbl = QLabel()
        self.portrait_lbl.setFixedSize(86, 86)
        self.portrait_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.portrait_lbl.setStyleSheet("background: transparent;")
        lay.addWidget(self.portrait_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        self.name_lbl = QLabel(str(getattr(spec, "archetype", getattr(spec, "id", "Persona"))))
        self.name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_lbl.setWordWrap(False)

        species = str(getattr(spec, "species_name", "") or getattr(spec, "tagline", ""))
        if len(species) > 28:
            species = species[:27].rstrip() + "…"
        self.sub_lbl = QLabel(species)
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lay.addWidget(self.name_lbl)
        lay.addWidget(self.sub_lbl)

        knobs = dict(getattr(spec, "knobs", {}) or {})
        r_val = int(knobs.get("rigor", 75))
        c_val = int(knobs.get("criatividade", 75))
        p_val = int(knobs.get("profundidade", 80))

        self.dna_lbl = QLabel(f"R:{r_val}  ·  C:{c_val}  ·  P:{p_val}")
        self.dna_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.dna_lbl)
        self.copy_prompt_btn = QPushButton("Copiar prompt", self)
        self.copy_prompt_btn.setObjectName("personaQuickCopy")
        self.copy_prompt_btn.setFixedHeight(26)
        self.copy_prompt_btn.setAccessibleName("Copiar prompt de " + self.name_lbl.text())
        self.copy_prompt_btn.setToolTip("Copia a sessão desta persona ou o preset base, sem abrir o cockpit.")
        self.copy_prompt_btn.clicked.connect(lambda _checked=False: self.quick_copy_requested.emit(self.spec))
        self.copy_prompt_btn.hide()
        lay.addWidget(self.copy_prompt_btn)
        self._copy_feedback_timer = QTimer(self)
        self._copy_feedback_timer.setSingleShot(True)
        self._copy_feedback_timer.timeout.connect(self._reset_copy_feedback)

        self.accent_bar = QFrame()
        self.accent_bar.setFixedHeight(3)
        lay.addWidget(self.accent_bar)

        domains = ", ".join(getattr(spec, "default_domains", ()) or ())
        img_p = find_persona_image(spec)
        img_note = f"Retrato: {img_p.name}" if img_p else f"Retrato customizável: assets/personas/{getattr(spec, 'id', '')}.png"
        self.setToolTip(
            f"<b>{getattr(spec, 'archetype', '')}</b><br>"
            f"<i>{getattr(spec, 'binomial', '')}</i><br><br>"
            f"{getattr(spec, 'tagline', '')}<br><br>"
            f"<b>Domínios:</b> {domains or '—'}<br>"
            f"<b>DNA:</b> Rigor {r_val} · Criatividade {c_val} · Profundidade {p_val}<br>"
            f"<span style='font-size:11px;'>{img_note}</span><br>"
            f"<i>Clique para selecionar · Duplo clique para abrir no Estúdio</i>"
        )
        self._apply_style()

    def _reset_copy_feedback(self):
        self.copy_prompt_btn.setText("Copiar prompt")

    def set_copy_feedback(self, success, detail=""):
        self.copy_prompt_btn.setText("Copiado" if success else "Falhou")
        self.copy_prompt_btn.setToolTip(detail or "Copiar prompt sem abrir o cockpit")
        self._copy_feedback_timer.start(1500)

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self.active_badge.setVisible(self._selected)
        self._apply_style()

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        self._apply_style()

    def _apply_style(self) -> None:
        from synth_prompt.ui.holy_grail_taxonomy import enabled,style_card
        if enabled():
            style_card(self); return
        t = self._tokens
        is_light = bool(t.get("is_light", False))
        bg_deep = str(t.get("bg_deep") or t.get("bg", "#0F172A"))
        surface = str(t.get("surface", "#162033"))
        surface_alt = str(t.get("surface_alt", "#1E2D47"))
        border = str(t.get("border", "#334155"))
        text = str(t.get("text") or t.get("fg", "#F8FAFC"))
        muted = str(t.get("muted", "#94A3B8"))
        skin_acc = str(t.get("accent", "#38BDF8"))
        accent_fg = str(t.get("accent_fg", "#090B10"))
        spec_col = str(getattr(self.spec, "accent_color", skin_acc) or skin_acc)
        hi_col = skin_acc if is_light else spec_col

        bg = surface_alt if self._selected else surface
        bd = hi_col if self._selected else border
        bw = 2 if self._selected else 1

        self.setStyleSheet(
            f"""
            QFrame#inventorySlot {{
                background-color: {bg};
                border: {bw}px solid {bd};
                border-radius: 11px;
            }}
            QFrame#inventorySlot:hover {{
                background-color: {surface_alt};
                border: 2px solid {hi_col};
            }}
            """
        )
        self.dot_lbl.setStyleSheet(f"color: {hi_col}; font-size: 11px; background: transparent;")
        self.kingdom_lbl.setStyleSheet(f"color: {muted}; font-size: 10px; font-weight: 700; background: transparent;")
        self.active_badge.setStyleSheet(
            f"background-color: {hi_col}; color: {accent_fg}; border-radius: 4px; "
            f"padding: 1px 5px; font-size: 9px; font-weight: 900;"
        )
        self.name_lbl.setStyleSheet(f"color: {text}; font-size: 12px; font-weight: 800; background: transparent;")
        self.sub_lbl.setStyleSheet(f"color: {muted}; font-size: 10px; background: transparent;")
        self.dna_lbl.setStyleSheet(f"color: {hi_col}; font-size: 10px; font-weight: 700; background: transparent;")
        self.accent_bar.setStyleSheet(f"background-color: {hi_col}; border: none; border-radius: 1px;")

        pix = render_persona_portrait(
            self.spec,
            accent_hex=hi_col,
            bg_hex=bg_deep,
            size=86,
            selected=self._selected,
        )
        self.portrait_lbl.setPixmap(pix)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.spec)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.spec)
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        import shutil
        from PyQt6.QtWidgets import QFileDialog, QMenu
        from synth_prompt.core.custom_personas import custom_ids

        menu = QMenu(self)
        act_set = menu.addAction("🖼️ Definir retrato da persona…")
        existing = find_persona_image(self.spec)
        act_clear = menu.addAction("♻️ Remover retrato (voltar ao procedural)")
        act_clear.setEnabled(existing is not None)

        sid = str(getattr(self.spec, "id", "") or "").strip()
        is_custom = sid in custom_ids()
        act_edit = None
        act_delete = None
        if is_custom:
            menu.addSeparator()
            act_edit = menu.addAction("✏️ Editar persona…")
            act_delete = menu.addAction("🗑️ Excluir persona customizada")

        menu.addSeparator()
        act_ok = menu.addAction("✅ Registrar sucesso (+40 XP)")
        act_fail = menu.addAction("⚠️ Registrar ajuste/falha (+10 XP)")
        act_reset_xp = menu.addAction("↺ Zerar telemetria da persona")

        chosen = menu.exec(event.globalPos())
        if chosen is None or not sid:
            return

        if chosen == act_ok:
            self.telemetry_action.emit(self.spec, "success")
            return
        if chosen == act_fail:
            self.telemetry_action.emit(self.spec, "failure")
            return
        if chosen == act_reset_xp:
            self.telemetry_action.emit(self.spec, "reset")
            return

        if chosen == act_edit:
            self.edit_requested.emit(self.spec)
            return
        if chosen == act_delete:
            self.delete_requested.emit(self.spec)
            return

        pdir = resolve_personas_dir()
        if chosen == act_set:
            src_str, _ = QFileDialog.getOpenFileName(
                self,
                f"Escolher retrato para {getattr(self.spec, 'archetype', sid)}",
                str(Path.home()),
                "Imagens (*.png *.jpg *.jpeg *.webp *.svg)",
            )
            if not src_str:
                return
            src_p = Path(src_str)
            pdir.mkdir(parents=True, exist_ok=True)
            for ext in PERSONA_EXTS:
                old = pdir / f"{sid}{ext}"
                if old.is_file():
                    old.unlink()
            dst = pdir / f"{sid}{src_p.suffix.lower()}"
            shutil.copy2(src_p, dst)
            for key in [k for k in _PIXMAP_CACHE if k[0] == sid]:
                _PIXMAP_CACHE.pop(key, None)
            self._apply_style()
        elif chosen == act_clear and existing is not None:
            if existing.is_file():
                existing.unlink()
            for key in [k for k in _PIXMAP_CACHE if k[0] == sid]:
                _PIXMAP_CACHE.pop(key, None)
            self._apply_style()

class ArchetypeInventoryWidget(QWidget):
    """Inventário visual de Personas com abas de categoria por reino, filtro por palavra-chave e chips."""

    taxon_selected = pyqtSignal(object)
    taxon_activated = pyqtSignal(object)
    taxon_copy_requested = pyqtSignal(object)
    manual_requested = pyqtSignal()
    personas_changed = pyqtSignal(list)

    def __init__(self, *, show_manual_btn: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hud_controller: Any = None
        self._base_records: list[Any] = []
        self._records: list[Any] = []
        self._cards: dict[str, ArchetypeSlotCard] = {}
        self._visible_ids: list[str] = []
        self._selected_id: str | None = None
        self._active_kingdom: str = "__ALL__"
        self._tokens: dict[str, Any] = {}
        self._last_cols = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "🔎 Filtrar personas por palavra-chave (ex.: código, memória, marketing, semiótica, OSINT)…"
        )
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filters)

        self.count_lbl = QLabel("0 / 0")
        self.count_lbl.setObjectName("launcherAccent")
        self.count_lbl.setMinimumWidth(68)
        self.count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.count_lbl)

        self.new_persona_btn = QPushButton("➕ Nova Persona")
        self.new_persona_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_persona_btn.clicked.connect(lambda _=False: self.open_persona_creator())
        search_row.addWidget(self.new_persona_btn)

        if show_manual_btn:
            self.manual_btn = QPushButton("📖 Manual")
            self.manual_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.manual_btn.clicked.connect(self.manual_requested.emit)
            search_row.addWidget(self.manual_btn)
        else:
            self.manual_btn = None

        root.addLayout(search_row)

        self._cat_layout = QHBoxLayout()
        self._cat_layout.setSpacing(6)
        self._cat_buttons: dict[str, QPushButton] = {}
        from synth_prompt.ui.holy_grail_taxonomy import enabled  # SYNTH_HOLY_GRAIL_V1
        if enabled():
            self._hg_category_host = QWidget()
            self._hg_category_host.setLayout(self._cat_layout)
            root.addWidget(self._hg_category_host)
        else:
            root.addLayout(self._cat_layout)

        self._chip_layout = QHBoxLayout()
        self._chip_layout.setSpacing(5)
        self._chip_buttons: list[QPushButton] = []
        if enabled():
            chip_host=QWidget();chip_host.setLayout(self._chip_layout)
            chip_scroll=QScrollArea();chip_scroll.setWidgetResizable(True)
            chip_scroll.setFrameShape(QFrame.Shape.NoFrame)
            chip_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            chip_scroll.setFixedHeight(45);chip_scroll.setWidget(chip_host)
            root.addWidget(chip_scroll)
        else:
            root.addLayout(self._chip_layout)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(2, 4, 4, 4)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.scroll.setWidget(self.grid_host)
        # SYNTH_PERSONA_SURFACE_V1: coalesce viewport resize events; no recurring timer.
        self._hg_resize_timer = QTimer(self)
        self._hg_resize_timer.setSingleShot(True)
        self._hg_resize_timer.timeout.connect(self._relayout_grid)
        if enabled():
            self._hg_viewport = self.scroll.viewport()
            self._hg_viewport.installEventFilter(self)
        root.addWidget(self.scroll, 1)

        self.empty_frame = QFrame()
        self.empty_frame.setObjectName("blueGlassCard")
        el = QHBoxLayout(self.empty_frame)
        self.empty_lbl = QLabel("Nenhuma persona encontrada para esse filtro.")
        clear_btn = QPushButton("Limpar filtros")
        clear_btn.clicked.connect(self.reset_filters)
        el.addWidget(self.empty_lbl, 1)
        el.addWidget(clear_btn)
        self.empty_frame.setVisible(False)
        root.addWidget(self.empty_frame)


    def focus_search(self) -> None:
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def set_filter(self, text: str, auto_select_first: bool = False) -> None:
        s = str(text or "")
        if self.search_edit.text() != s:
            self.search_edit.blockSignals(True)
            self.search_edit.setText(s)
            self.search_edit.blockSignals(False)
        self._apply_filters()
        if auto_select_first and self._visible_ids:
            self.select_taxon_by_id(self._visible_ids[0], emit_signal=True)

    def reset_filters(self) -> None:
        self._active_kingdom = "__ALL__"
        self.search_edit.clear()
        self._sync_cat_buttons()
        self._apply_filters()

    def _clear_layout(self, layout: QHBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _search_blob(self, spec: Any) -> str:
        parts = [
            getattr(spec, "id", ""),
            getattr(spec, "archetype", ""),
            getattr(spec, "species_name", ""),
            getattr(spec, "binomial", ""),
            getattr(spec, "tagline", ""),
            getattr(spec, "kingdom", ""),
            getattr(spec, "phylum", ""),
            getattr(spec, "order", ""),
            getattr(spec, "family_name", ""),
            " ".join(getattr(spec, "default_domains", ()) or ()),
            " ".join(getattr(spec, "default_deliverables", ()) or ()),
        ]
        return _fold(" ".join(str(p) for p in parts))

    def populate_records(self, records: Iterable[Any]) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().setParent(None)
        for card in self._cards.values():
            card.deleteLater()
        self._cards.clear()

        from synth_prompt.core.custom_personas import custom_ids, get_all_taxa

        local_ids = custom_ids()
        self._base_records = [r for r in records if r.id not in local_ids]
        # SYNTH_PERSONA_PLUGINS_V1
        from synth_prompt.core.persona_plugins import visible
        self._records = visible(get_all_taxa(self._base_records))
        for spec in self._records:
            sid = str(getattr(spec, "id", ""))
            card = ArchetypeSlotCard(spec, self.grid_host)
            card.apply_skin_tokens(self._tokens)
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(self._on_card_double_clicked)
            card.quick_copy_requested.connect(self.taxon_copy_requested.emit)
            card.edit_requested.connect(lambda s: self.open_persona_creator(edit_spec=s))
            card.delete_requested.connect(self._on_delete_custom_persona)
            card.telemetry_action.connect(self._on_card_telemetry_action)
            self._cards[sid] = card
        self._ensure_hud_controller().sync_cards(self._cards)

        self._rebuild_category_tabs()
        self._rebuild_keyword_chips()
        self._apply_filters()

        if self._selected_id and self._selected_id in self._cards:
            self.select_taxon_by_id(self._selected_id)
        elif self._records:
            self.select_taxon_by_id(str(getattr(self._records[0], "id", "")))

    # SYNTH_HG_POLISH_V3
    def _rebuild_category_tabs(self) -> None:
        from synth_prompt.ui.holy_grail_taxonomy import enabled as hg_enabled
        self._clear_layout(self._cat_layout)
        self._cat_buttons.clear()

        counts: dict[str, int] = {}
        for spec in self._records:
            k = str(getattr(spec, "kingdom", "Geral"))
            if hg_enabled(): k = _short_kingdom(k)[1]
            counts[k] = counts.get(k, 0) + 1

        def _add_tab(key: str, label: str) -> None:
            from synth_prompt.ui.holy_grail_taxonomy import enabled
            if enabled():
                label=label.split(' ',1)[-1]
            btn = QPushButton(label)
            if enabled():btn.setObjectName('hgNav')
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._select_kingdom(k))
            self._cat_buttons[key] = btn
            self._cat_layout.addWidget(btn)

        _add_tab("__ALL__", f"✦ Todas ({len(self._records)})")
        for k, n in counts.items():
            icon, short = _short_kingdom(k)
            _add_tab(k, f"{icon} {k if hg_enabled() else short} ({n})")
        self._cat_layout.addStretch(1)
        self._sync_cat_buttons()

    def _rebuild_keyword_chips(self) -> None:
        self._clear_layout(self._chip_layout)
        self._chip_buttons.clear()

        blobs = [self._search_blob(spec) for spec in self._records]
        lbl = QLabel("Filtros rápidos:")
        lbl.setObjectName("launcherMuted")
        self._chip_layout.addWidget(lbl)

        for chip_label, kw in CURATED_KEYWORDS:
            if any(kw in b for b in blobs):
                btn = QPushButton(chip_label)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setStyleSheet("font-size: 11px; padding: 3px 8px;")
                btn.clicked.connect(lambda _=False, q=kw: self._toggle_chip(q))
                self._chip_buttons.append(btn)
                self._chip_layout.addWidget(btn)
        self._chip_layout.addStretch(1)

    def _toggle_chip(self, kw: str) -> None:
        cur = _fold(self.search_edit.text()).strip()
        if cur == kw:
            self.search_edit.clear()
        else:
            self.search_edit.setText(kw)

    def _select_kingdom(self, key: str) -> None:
        self._active_kingdom = key
        if hasattr(self,'_hg_shell'):
            self._hg_shell._set_nav_mode(0)
        self._sync_cat_buttons()
        self._apply_filters()

    def _sync_cat_buttons(self) -> None:
        for k, btn in self._cat_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(k == self._active_kingdom)
            btn.blockSignals(False)

    def _apply_filters(self) -> None:
        from synth_prompt.ui.holy_grail_taxonomy import enabled as hg_enabled
        q = _fold(self.search_edit.text()).strip()
        tokens = q.split() if q else []
        visible: list[str] = []
        for spec in self._records:
            sid = str(getattr(spec, "id", ""))
            kingdom = str(getattr(spec, "kingdom", ""))
            if hg_enabled(): kingdom = _short_kingdom(kingdom)[1]
            if self._active_kingdom != "__ALL__" and kingdom != self._active_kingdom:
                continue
            if tokens:
                blob = self._search_blob(spec)
                if not all(tok in blob for tok in tokens):
                    continue
            visible.append(sid)

        self._visible_ids = visible
        self.count_lbl.setText(f"{len(visible)} / {len(self._cards) if hg_enabled() else len(self._records)}")
        self.empty_frame.setVisible(len(visible) == 0 and len(self._records) > 0)
        self._relayout_grid(force=True)

    def _calc_cols(self) -> int:
        from synth_prompt.ui.holy_grail_taxonomy import enabled
        if enabled():
            return max(1,min(4,(self.scroll.viewport().width()-6+10)//(200+10)))
        w = max(340, self.scroll.viewport().width())
        return max(2, min(6, w // 178))

    def _relayout_grid(self, *, force: bool = False) -> None:
        cols = self._calc_cols()
        # SYNTH_CARD_GRID_QA_V1
        from synth_prompt.ui.holy_grail_taxonomy import enabled as hg_enabled, CARD_WIDTH, set_card_width
        width = max(200,min(CARD_WIDTH,(self.scroll.viewport().width()-6-10*(cols-1))//cols))
        if not force and cols == self._last_cols:
            if not hg_enabled() or getattr(self,"_hg_card_width",None)==width:return
        self._last_cols = cols
        self._hg_card_width=width

        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()

        if hg_enabled():
            for col in range(max(4,self.grid.columnCount())):
                self.grid.setColumnStretch(col,0)
                self.grid.setColumnMinimumWidth(col,width if col<cols else 0)
        for idx, sid in enumerate(self._visible_ids):
            card = self._cards.get(sid)
            if card is None:
                continue
            r, c = divmod(idx, cols)
            if hg_enabled():set_card_width(card,width)
            self.grid.addWidget(card, r, c, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop) if hg_enabled() else self.grid.addWidget(card, r, c)
            card.show()

    def hideEvent(self, event):  # noqa: N802
        if self._hud_controller is not None:
            self._hud_controller._hide_immediately()
        super().hideEvent(event)

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.Resize and hasattr(self, '_hg_resize_timer')
                and obj is getattr(self, '_hg_viewport', None)):
            self._hg_resize_timer.start(0)
        return super().eventFilter(obj,event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        from synth_prompt.ui.holy_grail_taxonomy import enabled
        if enabled() and hasattr(self,'_hg_resize_timer'):
            self._hg_resize_timer.start(0)
        elif hasattr(self,'scroll'):
            self._relayout_grid(force=False)

    def _on_card_clicked(self, spec: Any) -> None:
        sid = str(getattr(spec, "id", ""))
        self.select_taxon_by_id(sid, emit_signal=True)

    # SYNTH_PERSONA_INSPECTOR_V1
    def _on_card_double_clicked(self, spec: Any) -> None:
        sid = str(getattr(spec, "id", ""))
        from synth_prompt.ui.holy_grail_taxonomy import enabled as hg_enabled
        if hg_enabled():
            self.select_taxon_by_id(sid, emit_signal=True)
            from synth_prompt.ui.persona_inspector import open_inspector
            open_inspector(self, spec)
            return
        self.select_taxon_by_id(sid, emit_signal=False)
        self._ensure_hud_controller().record_activation(spec)
        self.taxon_activated.emit(spec)

    def _activate_current(self) -> None:
        if self._selected_id and self._selected_id in self._cards:
            self.taxon_activated.emit(self._cards[self._selected_id].spec)

    def select_taxon_by_id(self, taxon_id: str, *, emit_signal: bool = False) -> bool:
        if taxon_id not in self._cards:
            return False
        self._selected_id = taxon_id
        for sid, card in self._cards.items():
            card.set_selected(sid == taxon_id)
        spec = self._cards[taxon_id].spec
        if emit_signal:
            self.taxon_selected.emit(spec)
        return True

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        for card in self._cards.values():
            card.apply_skin_tokens(self._tokens)
        self._ensure_hud_controller().set_tokens(self._tokens)

    def _ensure_hud_controller(self):
        if self._hud_controller is None:
            from synth_prompt.ui.persona_hud_overlay import PersonaHudController

            self._hud_controller = PersonaHudController(self)
            self._hud_controller.set_tokens(self._tokens)
        return self._hud_controller

    def _on_card_telemetry_action(self, spec: Any, action: str) -> None:
        ctrl = self._ensure_hud_controller()
        if action == "success":
            ctrl.record_outcome(spec, success=True)
        elif action == "failure":
            ctrl.record_outcome(spec, success=False)
        elif action == "reset":
            ctrl.reset_persona(spec)

    def open_persona_creator(self, *, edit_spec: Any = None) -> None:
        from PyQt6.QtWidgets import QDialog
        from synth_prompt.ui.persona_creator_dialog import PersonaCreatorDialog

        dlg = PersonaCreatorDialog(edit_spec=edit_spec, tokens=self._tokens, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.created_spec is not None:
            sid = str(dlg.created_spec.id)
            for key in [k for k in _PIXMAP_CACHE if k[0] == sid]:
                _PIXMAP_CACHE.pop(key, None)
            self.populate_records(self._base_records)
            self.select_taxon_by_id(sid, emit_signal=True)
            self.personas_changed.emit(list(self._records))

    def _on_delete_custom_persona(self, spec: Any) -> None:
        from PyQt6.QtWidgets import QMessageBox
        from synth_prompt.core.custom_personas import delete_custom_persona

        sid = str(getattr(spec, "id", ""))
        name = str(getattr(spec, "archetype", sid))
        ans = QMessageBox.question(
            self,
            "Excluir Persona",
            f"Excluir a persona customizada '{name}' ({sid})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        if delete_custom_persona(sid, remove_portrait=False):
            for key in [k for k in _PIXMAP_CACHE if k[0] == sid]:
                _PIXMAP_CACHE.pop(key, None)
            if self._selected_id == sid:
                self._selected_id = None
            self.populate_records(self._base_records)
            self.personas_changed.emit(list(self._records))


def _list_personas_manifest() -> int:
    from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

    pdir = resolve_personas_dir()
    print(f"Pasta de retratos: {pdir}")
    for spec in BUILTIN_TAXA:
        found = find_persona_image(spec, pdir)
        status = f"[IMAGEM] {found.name}" if found else f"[PROCEDURAL] salvar como {spec.id}.png"
        print(f"  {spec.id:34s} | {spec.archetype:22s} | {status}")
    return 0


def _run_preview() -> int:
    from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA
    from synth_prompt.ui.boot_curtain import BootCurtain
    from synth_prompt.ui.oklch_skin_engine import apply_skin_to_app
    from synth_prompt.ui.tutorial_manual_dialog import SystemManualDialog

    app = QApplication(sys.argv)
    win = QWidget()
    win.setObjectName("launcherPage")
    win.setWindowTitle("SYNTH-PROMPT — Preview Personas")
    win.resize(1040, 720)

    lay = QVBoxLayout(win)
    lay.setContentsMargins(16, 16, 16, 16)
    inv = ArchetypeInventoryWidget(show_manual_btn=True)
    inv.populate_records(BUILTIN_TAXA)
    lay.addWidget(inv)

    tokens = apply_skin_to_app(app, win, "nocturne_calm")
    inv.apply_skin_tokens(tokens)
    inv.manual_requested.connect(lambda: SystemManualDialog(tokens=tokens, parent=win).exec())

    curtain = BootCurtain(version="1.5.1-personas", tokens=tokens)
    curtain.run_sequence(on_finished=win.show, step_ms=200)
    return app.exec()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--list-personas", action="store_true")
    args = parser.parse_args()
    if args.list_personas:
        raise SystemExit(_list_personas_manifest())
    if args.preview:
        raise SystemExit(_run_preview())
