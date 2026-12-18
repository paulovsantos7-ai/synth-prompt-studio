"""Overlay singleton PyQt6: HUD inferior-direito com retrato hero + foco (dim/blur nos demais cards)."""
from __future__ import annotations

import math
from typing import Any

from PyQt6 import sip
from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QApplication, QScrollArea, QToolTip, QWidget

from synth_prompt.core.persona_telemetry import (
    PersonaStats,
    PersonaTelemetryStore,
    get_telemetry_store,
)

KNOB_LAYOUT: tuple[tuple[str, str], ...] = (
    ("rigor", "RIG"),
    ("criatividade", "CRI"),
    ("profundidade", "PRO"),
    ("densidade", "DEN"),
    ("pragmatismo", "PRG"),
    ("critica", "CRT"),
    ("listas", "LST"),
    ("seguranca", "SEG"),
)

HUD_DESIGN_W = 548
HUD_DESIGN_H = 398
HUD_MARGIN_R = 18
HUD_MARGIN_T = 16
DWELL_MS = 100
GRACE_MS = 175
ENTER_ANIM_MS = 180
EXIT_ANIM_MS = 105
EINK_ANIM_MS = 50
PORTRAIT_CACHE_MAX = 96


def _safe_color(raw: Any, fallback: str) -> QColor:
    col = QColor(str(raw or ""))
    return col if col.isValid() else QColor(fallback)


def _is_light_skin(tokens: dict[str, Any]) -> bool:
    sid = str(tokens.get("id", "") or "").lower()
    if sid == "paper_daylight":
        return True
    bg = _safe_color(tokens.get("bg_deep") or tokens.get("bg"), "#0F172A")
    return bg.lightnessF() > 0.62


def _clamp_accent_for_paper(col: QColor) -> QColor:
    out = QColor(col)
    h, s, l, a = out.getHslF()
    if l > 0.36:
        out.setHslF(max(0.0, h), min(0.85, s * 0.90), 0.31, a)
    return out


def _px_font(px: int, *, bold: bool = False, italic: bool = False, mono: bool = False) -> QFont:
    f = QFont("Monospace" if mono else "")
    f.setPixelSize(max(8, int(px)))
    f.setBold(bold)
    f.setItalic(italic)
    return f


def _soft_blur_pixmap(raw: QPixmap, *, is_light: bool) -> QPixmap:
    """Desfoque leve determinístico via pirâmide bilinear (sem custo/bugs de QGraphicsBlurEffect)."""
    if raw.isNull() or raw.width() < 12 or raw.height() < 12:
        return QPixmap()
    s1 = 0.36 if is_light else 0.30
    s2 = 0.76 if is_light else 0.68
    w1 = max(2, int(round(raw.width() * s1)))
    h1 = max(2, int(round(raw.height() * s1)))
    pass1 = raw.scaled(
        QSize(w1, h1),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    w2 = max(2, int(round(w1 * s2)))
    h2 = max(2, int(round(h1 * s2)))
    pass2 = pass1.scaled(
        QSize(w2, h2),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return pass2.scaled(
        raw.size(),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class PersonaDimBackdrop(QWidget):
    """Escurece e suaviza os demais cards da grade, preservando recorte nítido sobre o card em hover."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._blurred = QPixmap()
        self._cutout = QRect()
        self._accent = QColor("#22D3EE")
        self._opacity = 0.0
        self._is_light = False
        self.hide()

    def set_scene(
        self,
        *,
        blurred: QPixmap,
        cutout: QRect,
        accent: QColor,
        is_light: bool,
    ) -> None:
        self._blurred = blurred
        self._cutout = QRect(cutout)
        self._accent = QColor(accent)
        self._is_light = bool(is_light)
        self.update()

    def set_cutout(self, cutout: QRect, accent: QColor) -> None:
        self._cutout = QRect(cutout)
        self._accent = QColor(accent)
        self.update()

    def set_opacity(self, opacity: float) -> None:
        self._opacity = max(0.0, min(1.0, float(opacity)))
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self._opacity <= 0.01:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        full_rect = QRectF(self.rect())
        all_path = QPainterPath()
        all_path.addRect(full_rect)

        hole_path = QPainterPath()
        has_hole = self._cutout.isValid() and not self._cutout.isEmpty()
        cut_f = QRectF()
        if has_hole:
            cut_f = QRectF(self._cutout.intersected(self.rect())).adjusted(0.5, 0.5, -0.5, -0.5)
            if cut_f.width() > 4.0 and cut_f.height() > 4.0:
                hole_path.addRoundedRect(cut_f, 10.0, 10.0)
            else:
                has_hole = False

        outer_region = all_path.subtracted(hole_path) if has_hole else all_path

        painter.save()
        painter.setOpacity(self._opacity)
        painter.setClipPath(outer_region)

        if not self._blurred.isNull():
            painter.drawPixmap(self.rect(), self._blurred)

        veil = QColor(24, 21, 18, 68) if self._is_light else QColor(6, 10, 18, 120)
        painter.fillRect(self.rect(), veil)
        painter.restore()

        if has_hole:
            painter.setOpacity(self._opacity)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if not self._is_light:
                halo = QColor(self._accent)
                halo.setAlpha(110)
                painter.setPen(QPen(halo, 4.5))
                painter.drawRoundedRect(cut_f, 10.0, 10.0)
            painter.setPen(QPen(self._accent, 2.2))
            painter.drawRoundedRect(cut_f, 10.0, 10.0)

        painter.end()


class PersonaHoverHud(QWidget):
    """Card expandido ancorado no canto inferior direito com retrato hero (212x212) e barras HUD."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._spec: Any = None
        self._stats: PersonaStats | None = None
        self._tokens: dict[str, Any] = {}
        self._progress: float = 0.0
        self._opacity: float = 0.0
        self._portrait_cache: dict[tuple[str, str, str, int], QPixmap] = {}
        self.hide()

    def set_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        self._portrait_cache.clear()
        if self.isVisible():
            self.update()

    def set_payload(self, spec: Any, stats: PersonaStats) -> None:
        self._spec = spec
        self._stats = stats
        self.update()

    def set_anim_state(self, *, progress: float, opacity: float) -> None:
        self._progress = max(0.0, min(1.0, float(progress)))
        self._opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def _get_portrait_pixmap(self, spec: Any, accent_hex: str, bg_hex: str, size: int) -> QPixmap:
        sid = str(getattr(spec, "id", "") or "unknown")
        key = (sid, accent_hex, bg_hex, size)
        cached = self._portrait_cache.get(key)
        if cached is not None and not cached.isNull():
            return cached

        pix: QPixmap | None = None
        try:
            from synth_prompt.ui.archetype_inventory import render_persona_portrait

            pix = render_persona_portrait(
                spec,
                accent_hex=accent_hex,
                bg_hex=bg_hex,
                size=size,
                selected=True,
            )
        except Exception:
            pix = None

        if pix is None or pix.isNull():
            pix = QPixmap(size, size)
            pix.fill(_safe_color(bg_hex, "#1E293B"))
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setPen(_safe_color(accent_hex, "#38BDF8"))
            p.setFont(_px_font(size // 3, bold=True))
            icon = str(getattr(spec, "icon", "✦") or "✦")
            p.drawText(pix.rect(), int(Qt.AlignmentFlag.AlignCenter), icon)
            p.end()

        if len(self._portrait_cache) >= PORTRAIT_CACHE_MAX:
            oldest = next(iter(self._portrait_cache))
            self._portrait_cache.pop(oldest, None)
        self._portrait_cache[key] = pix
        return pix

    def _palette(self, spec: Any) -> dict[str, Any]:
        light = _is_light_skin(self._tokens)
        raw_accent = _safe_color(getattr(spec, "accent_color", "#22D3EE"), "#22D3EE")
        if light:
            return {
                "is_light": True,
                "bg": QColor("#FAF7F0"),
                "surface_alt": QColor("#ECE6D8"),
                "border": QColor("#1E242B"),
                "text": QColor("#11161D"),
                "muted": QColor("#4A5568"),
                "track": QColor("#DFD7C8"),
                "accent": _clamp_accent_for_paper(raw_accent),
                "ok": QColor("#166534"),
                "warn": QColor("#92400E"),
                "badge_bg": QColor(17, 22, 29, 228),
                "badge_fg": QColor("#FAF7F0"),
                "portrait_bg": "#1A222D",
            }
        return {
            "is_light": False,
            "bg": QColor(13, 20, 32, 248),
            "surface_alt": QColor(22, 33, 52, 238),
            "border": raw_accent,
            "text": QColor("#F8FAFC"),
            "muted": QColor("#94A3B8"),
            "track": QColor(30, 41, 59, 242),
            "accent": raw_accent,
            "ok": QColor("#34D399"),
            "warn": QColor("#FBBF24"),
            "badge_bg": QColor(9, 14, 24, 226),
            "badge_fg": raw_accent,
            "portrait_bg": "#0F172A",
        }

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self._spec is None or self._stats is None or self._opacity <= 0.01:
            return

        spec = self._spec
        stats = self._stats
        pal = self._palette(spec)
        is_light = bool(pal["is_light"])

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.setOpacity(self._opacity)

        outer = QRectF(self.rect())
        pad = 4.0 if is_light else 7.0
        card_rect = outer.adjusted(pad, pad, -pad, -pad)
        radius = 12.0 if is_light else 14.0

        if is_light:
            # Sombra editorial sutil (sem halo neon) para destacar o card em E-Ink Paper
            sh = QPainterPath()
            sh.addRoundedRect(card_rect.translated(2.5, 3.0), radius, radius)
            painter.fillPath(sh, QColor(20, 24, 30, 42))
        else:
            for spread, alpha in ((5.5, 48), (2.5, 82)):
                sh_r = card_rect.adjusted(-spread, -spread + 2.0, spread, spread + 2.0)
                sh_p = QPainterPath()
                sh_p.addRoundedRect(sh_r, radius + spread, radius + spread)
                painter.fillPath(sh_p, QColor(0, 0, 0, alpha))

        clip = QPainterPath()
        clip.addRoundedRect(card_rect, radius, radius)
        painter.fillPath(clip, pal["bg"])

        painter.save()
        painter.setClipPath(clip)

        # Espaço de coordenadas canônico (536 x 386) escalado proporcionalmente
        dw = float(HUD_DESIGN_W) - 12.0
        dh = float(HUD_DESIGN_H) - 12.0
        scale = min(card_rect.width() / dw, card_rect.height() / dh)
        ox = card_rect.left() + (card_rect.width() - dw * scale) * 0.5
        oy = card_rect.top() + (card_rect.height() - dh * scale) * 0.5
        painter.translate(ox, oy)
        painter.scale(scale, scale)

        # Faixa de acento superior
        painter.fillRect(QRectF(0.0, 0.0, dw, 4.0), pal["accent"])

        bar_t = 1.0 if is_light else (1.0 - math.pow(1.0 - max(0.0, min(1.0, self._progress)), 3))

        knobs_raw = dict(getattr(spec, "knobs", {}) or {})
        knob_vals = [max(0, min(100, int(knobs_raw.get(k, 0)))) for k, _ in KNOB_LAYOUT]
        ovr = int(round(sum(knob_vals) / max(1, len(knob_vals))))

        # ===== COLUNA ESQUERDA: RETRATO HERO (212x212) + XP + SUCESSO =====
        lx = 16.0
        lw = 212.0
        psize = 212.0
        py = 18.0

        pix = self._get_portrait_pixmap(spec, pal["accent"].name(), pal["portrait_bg"], 240)
        pr = QRectF(lx, py, psize, psize)
        pclip = QPainterPath()
        pclip.addRoundedRect(pr, 12.0, 12.0)
        painter.fillPath(pclip, QColor(pal["portrait_bg"]))
        painter.save()
        painter.setClipPath(pclip)
        painter.drawPixmap(pr.toRect(), pix)
        painter.restore()
        painter.setPen(QPen(pal["accent"] if not is_light else pal["border"], 1.8))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(pr, 12.0, 12.0)

        # Badge OVR sobre o canto superior direito do retrato
        ovr_r = QRectF(lx + psize - 66.0, py + 8.0, 58.0, 22.0)
        painter.setPen(QPen(pal["accent"], 1.1))
        painter.setBrush(pal["badge_bg"])
        painter.drawRoundedRect(ovr_r, 6.0, 6.0)
        painter.setFont(_px_font(11, bold=True))
        painter.setPen(pal["badge_fg"])
        painter.drawText(ovr_r, int(Qt.AlignmentFlag.AlignCenter), f"OVR {ovr}")

        # Pill Nível / Tier
        ly = 240.0
        lvl_r = QRectF(lx, ly, lw, 22.0)
        painter.setPen(QPen(pal["border"], 0.9))
        painter.setBrush(pal["surface_alt"])
        painter.drawRoundedRect(lvl_r, 6.0, 6.0)
        painter.setFont(_px_font(10, bold=True))
        painter.setPen(pal["text"])
        painter.drawText(
            lvl_r.adjusted(8, 0, -8, 0),
            int(Qt.AlignmentFlag.AlignCenter),
            f"LVL {stats.level} · {stats.tier}",
        )

        # XP & Streak
        ly = 272.0
        painter.setFont(_px_font(10, bold=True))
        painter.setPen(pal["muted"])
        painter.drawText(
            QRectF(lx, ly, 102.0, 15.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            f"XP {stats.xp}/{stats.level_ceil_xp}",
        )
        painter.setPen(pal["text"])
        painter.drawText(
            QRectF(lx + 96.0, ly, lw - 96.0, 15.0),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            f"🔥 {stats.current_streak}d · {stats.activations} usos",
        )
        self._draw_bar(
            painter,
            QRectF(lx, ly + 18.0, lw, 8.0),
            pal["track"],
            pal["accent"],
            stats.level_progress * bar_t,
            is_light=is_light,
        )

        # Taxa de Sucesso (Raw + Wilson 95%)
        ly = 308.0
        painter.setFont(_px_font(10, bold=True))
        painter.setPen(pal["muted"])
        painter.drawText(
            QRectF(lx, ly, 92.0, 15.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            "SUCESSO (W95)",
        )
        if stats.raw_success_rate is None or stats.wilson_lower_95 is None:
            rate_label = "SEM DADOS (0)"
            raw_fill = 0.0
            wilson_mark = None
            rate_color = pal["muted"]
        else:
            raw_pct = stats.raw_success_rate * 100.0
            w_pct = stats.wilson_lower_95 * 100.0
            rate_label = f"{raw_pct:.0f}% ({stats.successes}/{stats.total_runs}) · W{w_pct:.0f}%"
            raw_fill = stats.raw_success_rate
            wilson_mark = stats.wilson_lower_95
            rate_color = pal["ok"] if stats.wilson_lower_95 >= 0.65 else pal["warn"]

        painter.setPen(rate_color)
        painter.drawText(
            QRectF(lx + 84.0, ly, lw - 84.0, 15.0),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            rate_label,
        )
        sr_rect = QRectF(lx, ly + 19.0, lw, 10.0)
        self._draw_bar(painter, sr_rect, pal["track"], rate_color, raw_fill * bar_t, is_light=is_light)
        if wilson_mark is not None:
            mx = sr_rect.left() + sr_rect.width() * max(0.0, min(1.0, wilson_mark * bar_t))
            painter.setPen(QPen(pal["text"], 2.0))
            painter.drawLine(QPoint(int(mx), int(sr_rect.top() - 1)), QPoint(int(mx), int(sr_rect.bottom() + 1)))

        # ===== COLUNA DIREITA: IDENTIDADE + DESCRIÇÃO + 8 BARRAS DNA =====
        rx = 246.0
        rw = dw - rx - 16.0  # 274 px

        f_name = _px_font(17, bold=True)
        painter.setFont(f_name)
        painter.setPen(pal["text"])
        name_raw = str(getattr(spec, "archetype", getattr(spec, "id", "Persona")))
        painter.drawText(
            QRectF(rx, 15.0, rw, 44.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
            name_raw,
        )

        f_bio = _px_font(11, italic=True)
        painter.setFont(f_bio)
        painter.setPen(pal["accent"])
        bio_raw = str(getattr(spec, "binomial", "") or getattr(spec, "species_name", "") or "")
        bio_txt = QFontMetrics(f_bio).elidedText(bio_raw, Qt.TextElideMode.ElideRight, int(rw))
        painter.drawText(
            QRectF(rx, 61.0, rw, 16.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            bio_txt,
        )

        f_tag = _px_font(11)
        painter.setFont(f_tag)
        painter.setPen(pal["muted"])
        tag_raw = str(getattr(spec, "tagline", "") or getattr(spec, "species_name", "") or "")
        painter.drawText(
            QRectF(rx, 81.0, rw, 46.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
            tag_raw,
        )

        # Divisor + título dos atributos
        painter.setPen(QPen(pal["track"], 1.0))
        painter.drawLine(QPoint(int(rx), 133), QPoint(int(rx + rw), 133))
        painter.setFont(_px_font(10, bold=True))
        painter.setPen(pal["muted"])
        painter.drawText(
            QRectF(rx, 139.0, rw, 16.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            "ATRIBUTOS COGNITIVOS (KNOBS)",
        )

        # 8 barras verticais com largura generosa (196 px cada)
        f_mono = _px_font(11, bold=True, mono=True)
        painter.setFont(f_mono)
        by0 = 161.0
        for idx, (k_key, k_lbl) in enumerate(KNOB_LAYOUT):
            by = by0 + idx * 22.0
            val = max(0, min(100, int(knobs_raw.get(k_key, 0))))

            painter.setPen(pal["muted"])
            painter.drawText(
                QRectF(rx, by, 34.0, 17.0),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                k_lbl,
            )

            track_r = QRectF(rx + 38.0, by + 4.0, rw - 78.0, 9.0)
            self._draw_bar(
                painter,
                track_r,
                pal["track"],
                pal["accent"],
                (val / 100.0) * bar_t,
                is_light=is_light,
            )

            painter.setPen(pal["text"])
            painter.drawText(
                QRectF(rx + rw - 34.0, by, 34.0, 17.0),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                str(val),
            )

        # ===== RODAPÉ DE GAMIFICAÇÃO =====
        painter.setPen(QPen(pal["track"], 1.0))
        painter.drawLine(QPoint(16, 350), QPoint(int(dw - 16), 350))
        painter.setFont(_px_font(10))
        painter.setPen(pal["muted"])
        painter.drawText(
            QRectF(16.0, 355.0, dw - 32.0, 22.0),
            int(Qt.AlignmentFlag.AlignCenter),
            "2× clique: +15 XP  ·  Botão direito: +40 XP (Sucesso)  /  +10 XP (Ajuste)  ·  Zerar",
        )

        painter.restore()

        # Borda externa final
        painter.setOpacity(self._opacity)
        painter.setPen(QPen(pal["border"], 1.6 if is_light else 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(card_rect, radius, radius)
        painter.end()

    @staticmethod
    def _draw_bar(
        painter: QPainter,
        rect: QRectF,
        track_col: QColor,
        fill_col: QColor,
        ratio: float,
        *,
        is_light: bool,
    ) -> None:
        r = rect.height() * 0.5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_col)
        painter.drawRoundedRect(rect, r, r)
        clamped = max(0.0, min(1.0, float(ratio)))
        if clamped > 0.01:
            fw = max(rect.height(), rect.width() * clamped)
            fill_r = QRectF(rect.left(), rect.top(), min(rect.width(), fw), rect.height())
            painter.setBrush(fill_col)
            painter.drawRoundedRect(fill_r, r, r)
            if not is_light and rect.width() * clamped > 14:
                painter.setBrush(QColor(255, 255, 255, 68))
                painter.drawRoundedRect(
                    QRectF(fill_r.left() + 2, fill_r.top() + 1, fill_r.width() - 4, max(1.0, fill_r.height() * 0.34)),
                    r * 0.5,
                    r * 0.5,
                )


class PersonaHudController(QObject):
    """Gerencia hover intent, backdrop dim/blur, supressão de tooltip nativo e HUD inferior-direito."""

    def __init__(
        self,
        inventory_widget: QWidget,
        *,
        store: PersonaTelemetryStore | None = None,
    ) -> None:
        super().__init__(inventory_widget)
        self._inv = inventory_widget
        self._store = store or get_telemetry_store()
        self._tokens: dict[str, Any] = {}
        self._bound_cards: list[tuple[QWidget, str]] = []
        self._connected_scrollbars: list[Any] = []
        self._watched_window: QWidget | None = None
        self._grid_container: QWidget = inventory_widget
        self._backdrop = PersonaDimBackdrop(inventory_widget.window())
        self._hud = PersonaHoverHud(inventory_widget.window())

        self._active_card: QWidget | None = None
        self._pending_card: QWidget | None = None
        self._start_rect = QRect()
        self._end_rect = QRect()
        self._backdrop_vp_size = QSize()
        self._is_hiding = False

        self._dwell_timer = QTimer(self)
        self._dwell_timer.setSingleShot(True)
        self._dwell_timer.timeout.connect(self._on_dwell_timeout)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._start_hide_anim)

        self._anim = QVariantAnimation(self)
        self._anim.valueChanged.connect(self._on_anim_value)
        self._anim.finished.connect(self._on_anim_finished)

    @property
    def hud(self) -> PersonaHoverHud:
        return self._hud

    @property
    def backdrop(self) -> PersonaDimBackdrop:
        return self._backdrop

    def set_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        self._hud.set_tokens(self._tokens)

    def _ensure_overlay_parent(self) -> QWidget:
        win = self._inv.window()
        for ov in (self._backdrop, self._hud):
            if ov.parent() is not win:
                ov.setParent(win)
                ov.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
                ov.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
                ov.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if self._watched_window is not win:
            if self._watched_window is not None:
                try:
                    self._watched_window.removeEventFilter(self)
                except RuntimeError:
                    pass
            self._watched_window = win
            win.installEventFilter(self)
        return win

    def _find_grid_container(self, cards: list[QWidget]) -> tuple[QWidget, QScrollArea | None]:
        if not cards:
            return self._inv, None
        node: QWidget | None = cards[0].parentWidget()
        win = self._inv.window()
        while node is not None and node is not win:
            if isinstance(node, QScrollArea):
                return node.viewport() or node, node
            node = node.parentWidget()
        return self._inv, None

    def _disconnect_scrollbars(self) -> None:
        for sb in self._connected_scrollbars:
            try:
                sb.valueChanged.disconnect(self._hide_immediately)
            except (RuntimeError, TypeError):
                pass
        self._connected_scrollbars.clear()

    def unbind_all(self) -> None:
        self._hide_immediately()
        self._disconnect_scrollbars()
        for card, orig_tip in self._bound_cards:
            try:
                card.removeEventFilter(self)
                if orig_tip:
                    card.setToolTip(orig_tip)
            except RuntimeError:
                pass
        self._bound_cards.clear()

    def sync_cards(self, cards_map: dict[str, Any]) -> None:
        self.unbind_all()
        if sip.isdeleted(self._inv) or getattr(self._inv, '_hg_shell', None) is not None:
            # Holy Grail has a permanent detail panel; retain telemetry, no hover filters.
            return
        self._ensure_overlay_parent()
        cards: list[QWidget] = []
        for card in cards_map.values():
            if isinstance(card, QWidget):
                orig_tip = card.toolTip()
                if not hasattr(self._inv,'_hg_shell'):
                    card.setToolTip("")
                card.installEventFilter(self)
                self._bound_cards.append((card, orig_tip))
                cards.append(card)

        container, scroll_area = self._find_grid_container(cards)
        self._grid_container = container
        if scroll_area is not None:
            for sb in (scroll_area.verticalScrollBar(), scroll_area.horizontalScrollBar()):
                if sb is not None:
                    sb.valueChanged.connect(self._hide_immediately)
                    self._connected_scrollbars.append(sb)

    def record_activation(self, spec_or_id: Any) -> PersonaStats | None:
        sid = str(getattr(spec_or_id, "id", spec_or_id) or "").strip()
        if not sid:
            return None
        try:
            stats = self._store.record_activation(sid)
        except ValueError:
            return None
        self._refresh_if_showing(sid, stats)
        return stats

    def record_outcome(self, spec_or_id: Any, *, success: bool) -> PersonaStats | None:
        sid = str(getattr(spec_or_id, "id", spec_or_id) or "").strip()
        if not sid:
            return None
        try:
            stats = self._store.record_outcome(sid, success=success)
        except ValueError:
            return None
        self._refresh_if_showing(sid, stats)
        return stats

    def reset_persona(self, spec_or_id: Any) -> None:
        sid = str(getattr(spec_or_id, "id", spec_or_id) or "").strip()
        if not sid:
            return
        try:
            self._store.reset_persona(sid)
        except ValueError:
            return
        self._refresh_if_showing(sid, PersonaStats(taxon_id=sid))

    def _refresh_if_showing(self, sid: str, stats: PersonaStats) -> None:
        if sip.isdeleted(self._hud) or self._active_card is None or sip.isdeleted(self._active_card) or not self._hud.isVisible():
            return
        spec = getattr(self._active_card, "spec", None)
        if spec is not None and str(getattr(spec, "id", "")) == sid:
            self._hud.set_payload(spec, stats)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        # SYNTH_HG_RECOVERY_V2: destruction can dispatch events before Python wrappers vanish.
        if sip.isdeleted(self) or sip.isdeleted(self._inv) or sip.isdeleted(obj):
            return False
        if sip.isdeleted(self._hud) or sip.isdeleted(self._backdrop):
            return False
        if getattr(self._inv, '_hg_shell', None) is not None:
            return False
        etype = event.type()
        if obj is self._watched_window:
            if etype in (QEvent.Type.Resize, QEvent.Type.Hide, QEvent.Type.WindowDeactivate):
                self._hide_immediately()
            return False

        if etype == QEvent.Type.ToolTip:
            QToolTip.hideText()
            return True
        if etype == QEvent.Type.Enter and isinstance(obj, QWidget):
            self._on_card_enter(obj)
        elif etype == QEvent.Type.Leave and isinstance(obj, QWidget):
            self._on_card_leave(obj)
        elif etype == QEvent.Type.Wheel:
            self._hide_immediately()
        return False

    def _on_card_enter(self, card: QWidget) -> None:
        QToolTip.hideText()
        self._hide_timer.stop()
        self._pending_card = card
        if self._hud.isVisible() and not self._is_hiding:
            self._show_for_card(card, momentum=True)
        else:
            self._dwell_timer.start(DWELL_MS)

    def _on_card_leave(self, card: QWidget) -> None:
        if self._pending_card is card:
            self._dwell_timer.stop()
            self._pending_card = None
        if self._active_card is card:
            if QApplication.platformName() != "offscreen":
                local_pos = card.mapFromGlobal(QCursor.pos())
                if card.rect().contains(local_pos):
                    return
            self._hide_timer.start(GRACE_MS)

    def _on_dwell_timeout(self) -> None:
        if self._pending_card is not None:
            self._show_for_card(self._pending_card, momentum=False)

    def _compute_hud_rects(self, win: QWidget) -> tuple[QRect, QRect]:
        wr = win.rect()
        if wr.height() >= 820:
            margin_b = 104
        elif wr.height() >= 600:
            margin_b = 64
        else:
            margin_b = 14

        avail_w = max(260, wr.width() - HUD_MARGIN_R * 2)
        avail_h = max(200, wr.height() - HUD_MARGIN_T - margin_b)
        scale = min(1.0, avail_w / float(HUD_DESIGN_W), avail_h / float(HUD_DESIGN_H))
        tw = max(260, int(round(HUD_DESIGN_W * scale)))
        th = max(190, int(round(HUD_DESIGN_H * scale)))

        ex = max(10, wr.width() - tw - HUD_MARGIN_R)
        ey = max(10, wr.height() - th - margin_b)
        end_rect = QRect(ex, ey, tw, th)

        # Entrada sutil pelo próprio canto inferior direito (zero voo cruzando a tela)
        sw = max(220, int(round(tw * 0.91)))
        sh = max(160, int(round(th * 0.91)))
        start_rect = QRect(ex + (tw - sw), ey + (th - sh), sw, sh)
        return start_rect, end_rect

    def _accent_for_spec(self, spec: Any) -> QColor:
        raw = _safe_color(getattr(spec, "accent_color", "#22D3EE"), "#22D3EE")
        return _clamp_accent_for_paper(raw) if _is_light_skin(self._tokens) else raw

    def _update_backdrop(self, card: QWidget, spec: Any, win: QWidget, *, recapture: bool) -> None:
        vp = self._grid_container
        if vp is None or not vp.isVisible() or vp.width() < 20 or vp.height() < 20:
            self._backdrop.hide()
            return

        vp_tl = vp.mapTo(win, QPoint(0, 0))
        vp_geo = QRect(vp_tl, vp.size()).intersected(win.rect())
        if vp_geo.isEmpty():
            self._backdrop.hide()
            return

        card_tl_in_vp = card.mapTo(vp, QPoint(0, 0))
        cutout = QRect(card_tl_in_vp, card.size()).intersected(vp.rect())
        accent = self._accent_for_spec(spec)
        is_light = _is_light_skin(self._tokens)

        self._backdrop.setGeometry(vp_geo)
        if recapture or self._backdrop_vp_size != vp.size():
            blurred = QPixmap()
            try:
                was_vis = self._backdrop.isVisible()
                if was_vis:
                    self._backdrop.hide()
                raw = vp.grab()
                blurred = _soft_blur_pixmap(raw, is_light=is_light)
            except Exception:
                blurred = QPixmap()
            self._backdrop_vp_size = QSize(vp.size())
            self._backdrop.set_scene(
                blurred=blurred,
                cutout=cutout,
                accent=accent,
                is_light=is_light,
            )
        else:
            self._backdrop.set_cutout(cutout, accent)

    def _show_for_card(self, card: QWidget, *, momentum: bool = False) -> None:
        if (sip.isdeleted(self) or sip.isdeleted(self._inv) or sip.isdeleted(card)
                or sip.isdeleted(self._hud) or sip.isdeleted(self._backdrop)):
            return
        if not self._inv.isVisible() or not card.isVisible():
            self._hide_immediately()
            return
        QToolTip.hideText()
        spec = getattr(card, "spec", None)
        if spec is None:
            return
        win = self._ensure_overlay_parent()
        sid = str(getattr(spec, "id", "") or "").strip()
        try:
            stats = self._store.get_stats(sid)
        except ValueError:
            stats = PersonaStats(taxon_id=sid)

        self._active_card = card
        self._is_hiding = False
        self._start_rect, self._end_rect = self._compute_hud_rects(win)
        self._hud.set_payload(spec, stats)

        recapture = not (momentum and self._backdrop.isVisible())
        self._update_backdrop(card, spec, win, recapture=recapture)

        self._backdrop.show()
        self._backdrop.raise_()
        self._hud.show()
        self._hud.raise_()

        if momentum and not self._anim.state():
            self._hud.setGeometry(self._end_rect)
            self._hud.set_anim_state(progress=1.0, opacity=1.0)
            self._backdrop.set_opacity(1.0)
            return

        self._anim.stop()
        if _is_light_skin(self._tokens):
            self._anim.setDuration(EINK_ANIM_MS)
            self._anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutCubic))
        else:
            curve = QEasingCurve(QEasingCurve.Type.OutBack)
            curve.setOvershoot(1.08)
            self._anim.setDuration(ENTER_ANIM_MS)
            self._anim.setEasingCurve(curve)
        self._hud.setGeometry(self._start_rect)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _start_hide_anim(self) -> None:
        if sip.isdeleted(self) or sip.isdeleted(self._hud) or sip.isdeleted(self._backdrop):
            return
        if not self._hud.isVisible() and not self._backdrop.isVisible():
            return
        self._is_hiding = True
        self._anim.stop()
        self._anim.setDuration(EINK_ANIM_MS if _is_light_skin(self._tokens) else EXIT_ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutCubic))
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _hide_immediately(self, *_args: Any) -> None:
        if sip.isdeleted(self):
            return
        for timer in (self._dwell_timer, self._hide_timer, self._anim):
            if not sip.isdeleted(timer):
                timer.stop()
        self._active_card = None
        self._pending_card = None
        self._is_hiding = False
        for overlay in (self._backdrop, self._hud):
            if not sip.isdeleted(overlay):
                overlay.hide()

    def _on_anim_value(self, value: Any) -> None:
        if sip.isdeleted(self._hud) or sip.isdeleted(self._backdrop):
            return
        t = float(value)
        sx, sy, sw, sh = (
            self._start_rect.x(),
            self._start_rect.y(),
            self._start_rect.width(),
            self._start_rect.height(),
        )
        ex, ey, ew, eh = (
            self._end_rect.x(),
            self._end_rect.y(),
            self._end_rect.width(),
            self._end_rect.height(),
        )
        cur = QRect(
            int(round(sx + (ex - sx) * t)),
            int(round(sy + (ey - sy) * t)),
            max(16, int(round(sw + (ew - sw) * t))),
            max(16, int(round(sh + (eh - sh) * t))),
        )
        clamped = max(0.0, min(1.0, t))
        self._hud.setGeometry(cur)
        self._hud.set_anim_state(progress=clamped, opacity=clamped)
        self._backdrop.set_opacity(clamped)

    def _on_anim_finished(self) -> None:
        if sip.isdeleted(self._hud) or sip.isdeleted(self._backdrop):
            return
        if self._is_hiding:
            self._backdrop.hide()
            self._hud.hide()
            self._active_card = None
            self._is_hiding = False
