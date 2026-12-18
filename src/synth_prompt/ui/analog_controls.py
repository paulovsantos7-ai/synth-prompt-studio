"""Controles físicos/analógicos customizados em QPainter: Knob Rotativo, Chave Toggle LED e Seletora Segmentada (v1.2.0)."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient, QLinearGradient
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget
from synth_prompt.ui.control_surface import knob_cap


def _col(tokens: dict, key: str, fallback: str) -> QColor:
    return QColor(str(tokens.get(key, fallback)))


class RotaryAnalogKnob(QWidget):
    """Dial analógico calibrado (arrastar, scroll wheel, duplo-clique reseta baseline, indicador de mutação)."""

    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        label: str,
        value: int = 50,
        baseline: int | None = None,
        compact: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = label
        self._value = max(0, min(100, int(value)))
        self._baseline = self._value if baseline is None else max(0, min(100, int(baseline)))
        self._compact = compact
        self._dragging = False
        self._drag_y = 0.0
        self._drag_val = self._value
        self._pulse = 0.0
        self._tokens: dict = {}

        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if compact:
            self.setFixedSize(48, 48)
        else:
            self.setMinimumSize(92, 86)
            self.setMaximumSize(124, 100)
        self.setToolTip(f"{label}: arraste ou role o mouse (duplo-clique reseta ao baseline).")

    def apply_tokens(self, tokens: dict) -> None:
        self._tokens = tokens
        self.update()

    def value(self) -> int:
        return self._value

    def setBaseline(self, bval: int) -> None:
        self._baseline = max(0, min(100, int(bval)))
        self.update()

    def setValue(self, val: int, emit_signal: bool = True) -> None:
        clamped = max(0, min(100, int(val)))
        if clamped == self._value:
            return
        self._value = clamped
        self.update()
        if emit_signal:
            self.valueChanged.emit(self._value)

    def trigger_pulse(self) -> None:
        self._pulse = 1.0
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_y = e.position().y()
            self._drag_val = self._value
            e.accept()

    def mouseMoveEvent(self, e) -> None:
        if self._dragging:
            dy = self._drag_y - e.position().y()
            self.setValue(int(round(self._drag_val + dy * 0.75)))
            e.accept()

    def mouseReleaseEvent(self, e) -> None:
        self._dragging = False
        e.accept()

    def mouseDoubleClickEvent(self, _e) -> None:
        self.setValue(self._baseline)

    def wheelEvent(self, e) -> None:
        step = 5 if (e.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 2
        delta = step if e.angleDelta().y() > 0 else -step
        self.setValue(self._value + delta)
        e.accept()

    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Right):
            self.setValue(self._value + 5)
        elif e.key() in (Qt.Key.Key_Down, Qt.Key.Key_Left):
            self.setValue(self._value - 5)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        t = self._tokens

        accent = _col(t, "accent", "#38BDF8")
        accent2 = _col(t, "accent2", "#818CF8")
        bg_deep = _col(t, "bg_deep", "#040B1A")
        surface = _col(t, "surface", "#0E254C")
        text_c = _col(t, "text", "#FFFFFF")
        muted = _col(t, "muted", "#94A3B8")
        warn = _col(t, "warn", "#FBBF24")

        dia = min(w - 14.0, (h - 24.0) if not self._compact else (h - 8.0))
        cx = w * 0.5
        cy = (dia * 0.5 + 5.0) if not self._compact else (h * 0.5)
        r = dia * 0.5

        arc_rect = QRectF(cx - r, cy - r, r * 2, r * 2)

        # Trilho base (225° -> -45°, sentido horário)
        p.setPen(QPen(surface.lighter(120), 4.0 if not self._compact else 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, int(225 * 16), int(-270 * 16))

        # Arco ativo
        span = -270.0 * (self._value / 100.0)
        p.setPen(QPen(accent if self._pulse <= 0 else warn, 4.4 if not self._compact else 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, int(225 * 16), int(span * 16))
        if self._pulse > 0:
            self._pulse = max(0.0, self._pulse - 0.15)

        # Marcações calibradas (compact off)
        if not self._compact:
            for tick in range(0, 11):
                rad = math.radians(225.0 - 270.0 * (tick / 10.0))
                r_in = r + 2.5
                r_out = r + (6.0 if tick % 5 == 0 else 4.5)
                p.setPen(QPen(muted, 1.3 if tick % 5 == 0 else 0.9))
                p.drawLine(
                    QPointF(cx + math.cos(rad) * r_in, cy - math.sin(rad) * r_in),
                    QPointF(cx + math.cos(rad) * r_out, cy - math.sin(rad) * r_out),
                )

        # Notch do Baseline do Táxon
        b_rad = math.radians(225.0 - 270.0 * (self._baseline / 100.0))
        bx = cx + math.cos(b_rad) * (r + 1.5)
        by = cy - math.sin(b_rad) * (r + 1.5)
        p.setBrush(warn)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(bx, by), 2.8 if not self._compact else 2.2, 2.8 if not self._compact else 2.2)

        # Pre-baked material cap; pointer and value are live, not in the texture.
        material_id = t.get("id", "natura")
        is_natura = material_id == "natura"
        cap_r = r * (0.99 if is_natura else 0.83)
        cap = knob_cap(material_id if material_id in ("natura", "poiesis", "noir") else "natura")
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawPixmap(QRectF(cx-cap_r, cy-cap_r, cap_r*2, cap_r*2), cap, QRectF(cap.rect()))
        face_text = QColor("#151515" if material_id == "noir" else "#f4f0e4")
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.5))
            p.drawEllipse(QPointF(cx, cy), r+3, r+3)

        # Ponteiro / agulha analógica
        v_rad = math.radians(225.0 - 270.0 * (self._value / 100.0))
        inner, outer = (0.58, 0.78) if is_natura else (0.48, 0.73)
        start = QPointF(cx + math.cos(v_rad)*cap_r*inner, cy - math.sin(v_rad)*cap_r*inner)
        end = QPointF(cx + math.cos(v_rad)*cap_r*outer, cy - math.sin(v_rad)*cap_r*outer)
        if is_natura:
            p.setPen(QPen(QColor("#111417"), 4.0 if not self._compact else 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(start, end)
        p.setPen(QPen(face_text, 2.2 if not self._compact else 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(start, end)

        # Valor numérico no centro
        f_val = QFont("DejaVu Sans Mono", (10 if not self._compact else 8) if is_natura else (8 if not self._compact else 7))
        f_val.setBold(True)
        p.setFont(f_val)
        p.setPen(face_text)
        p.drawText(QRectF(cx - cap_r, cy - 8, cap_r * 2, 16), Qt.AlignmentFlag.AlignCenter, f"{self._value}")

        if not self._compact:
            f_lbl = QFont("DejaVu Sans", 8)
            f_lbl.setBold(True)
            p.setFont(f_lbl)
            while p.fontMetrics().horizontalAdvance(self._label.upper()) > w - 6 and f_lbl.pointSize() > 6:
                f_lbl.setPointSize(f_lbl.pointSize()-1)
                p.setFont(f_lbl)
            p.setPen(text_c)
            p.drawText(QRectF(2, h - 18, w - 4, 16), Qt.AlignmentFlag.AlignCenter, self._label.upper())
        p.end()


class ToggleSwitch(QWidget):
    """Chave física iluminada ON/OFF (estilo hardware/mixer)."""

    toggled = pyqtSignal(bool)

    def __init__(self, label: str, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._label = label
        self._checked = bool(checked)
        self._tokens: dict = {}
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(26)
        self.setMinimumWidth(80 if not label else 120)

    def apply_tokens(self, tokens: dict) -> None:
        self._tokens = tokens
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, emit_signal: bool = True) -> None:
        val = bool(checked)
        if val == self._checked:
            return
        self._checked = val
        self.update()
        if emit_signal:
            self.toggled.emit(self._checked)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked)
            e.accept()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self._tokens
        accent = _col(t, "accent", "#38BDF8")
        good = _col(t, "good", "#34D399")
        bg_deep = _col(t, "bg_deep", "#040B1A")
        border = _col(t, "border", "#38BDF8")
        text_c = _col(t, "text", "#FFFFFF")
        muted = _col(t, "muted", "#94A3B8")

        sw_w, sw_h = 40.0, 20.0
        sy = (self.height() - sw_h) * 0.5
        sx = 2.0

        if t.get("id") == "natura":
            self._paint_hardware(p, sx, sy, sw_w, sw_h, text_c, muted)
            p.end()
            return
        p.setBrush(accent if self._checked else bg_deep)
        p.setPen(QPen(accent if self._checked else border, 1.4))
        p.drawRoundedRect(QRectF(sx, sy, sw_w, sw_h), sw_h * 0.5, sw_h * 0.5)

        thumb_r = 7.0
        tx = (sx + sw_w - thumb_r - 3.0) if self._checked else (sx + thumb_r + 3.0)
        p.setBrush(text_c if self._checked else muted)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(tx, sy + sw_h * 0.5), thumb_r, thumb_r)

        # Mini LED de status no lado ligado
        if self._checked:
            p.setBrush(good)
            p.drawEllipse(QPointF(sx + 10.0, sy + sw_h * 0.5), 2.5, 2.5)

        if self._label:
            f = QFont("DejaVu Sans", 9)
            f.setBold(self._checked)
            p.setFont(f)
            p.setPen(text_c if self._checked else muted)
            p.drawText(
                QRectF(sx + sw_w + 8.0, 0, self.width() - sw_w - 10.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self._label,
            )
        p.end()


    def _paint_hardware(self, p, sx, sy, sw_w, sw_h, text_c, muted):
        # Recessed slot, physically distinct slider, real state LED (not simulated telemetry).
        slot = QRectF(sx, sy, sw_w, sw_h)
        p.setPen(QPen(QColor("#77848b"), 1.0))
        p.setBrush(QColor("#0e1317"))
        p.drawRoundedRect(slot, 5, 5)
        p.setPen(QPen(QColor("#050709"), 1.5))
        p.drawLine(QPointF(sx+4, sy+2), QPointF(sx+sw_w-4, sy+2))
        p.setPen(Qt.PenStyle.NoPen)
        tx = sx + (sw_w-18 if self._checked else 3)
        p.setBrush(QColor(0,0,0,170))
        p.drawRoundedRect(QRectF(tx+1,sy+4,15,15),3,3)
        g = QLinearGradient(tx,sy+2,tx,sy+18)
        g.setColorAt(0,QColor("#c1c5c5")); g.setColorAt(.18,QColor("#737a7d")); g.setColorAt(1,QColor("#292e31"))
        p.setBrush(g); p.setPen(QPen(QColor("#4b5255"),1))
        p.drawRoundedRect(QRectF(tx,sy+2,15,15),3,3)
        led = QPointF(sx+(9 if self._checked else sw_w-9),sy+sw_h/2)
        p.setPen(Qt.PenStyle.NoPen)
        if self._checked:
            halo = QRadialGradient(led,8)
            halo.setColorAt(0,QColor(83,255,119,140)); halo.setColorAt(1,QColor(83,255,119,0))
            p.setBrush(halo); p.drawEllipse(led,8,8)
        p.setBrush(QColor("#080d0a")); p.drawEllipse(led,4.5,4.5)
        bulb = QRadialGradient(led-QPointF(1,1),5)
        bulb.setColorAt(0,QColor("#e4ffce" if self._checked else "#4b5750"))
        bulb.setColorAt(1,QColor("#12b64b" if self._checked else "#17221b"))
        p.setBrush(bulb); p.drawEllipse(led,3.4,3.4)
        if self._label:
            f=QFont("DejaVu Sans",9); f.setBold(self._checked); p.setFont(f)
            p.setPen(QColor("#f4f2e9" if self._checked else "#d4dce0"))
            area=QRectF(sx+sw_w+8,0,max(0,self.width()-sw_w-12),self.height())
            label=p.fontMetrics().elidedText(self._label,Qt.TextElideMode.ElideRight,int(area.width()))
            p.drawText(area,Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft,label)


class SegmentedSelectorSwitch(QWidget):
    """Chave seletora multiposição (ex.: CRISTAL | TORRE | RADAR ou HUD P | M | G)."""

    currentChanged = pyqtSignal(str)

    def __init__(self, options: list[tuple[str, str]], initial: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._options = list(options)
        self._current = initial or (options[0][0] if options else "")
        self._tokens: dict = {}
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(30)
        self.setMinimumWidth(max(130, len(options) * 62))

    def apply_tokens(self, tokens: dict) -> None:
        self._tokens = tokens
        self.update()

    def currentId(self) -> str:
        return self._current

    def setCurrentId(self, opt_id: str, emit_signal: bool = False) -> None:
        if opt_id == self._current:
            return
        if any(k == opt_id for k, _ in self._options):
            self._current = opt_id
            self.update()
            if emit_signal:
                self.currentChanged.emit(opt_id)

    def mousePressEvent(self, e) -> None:
        if not self._options:
            return
        seg_w = self.width() / float(len(self._options))
        idx = max(0, min(len(self._options) - 1, int(e.position().x() / seg_w)))
        oid = self._options[idx][0]
        if oid != self._current:
            self._current = oid
            self.update()
            self.currentChanged.emit(oid)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self._tokens
        bg_deep = _col(t, "bg_deep", "#040B1A")
        border = _col(t, "border", "#38BDF8")
        sel_bg = _col(t, "sel_bg", "#0284C7")
        sel_txt = _col(t, "sel_text", "#FFFFFF")
        accent2 = _col(t, "accent2", "#818CF8")
        muted = _col(t, "muted", "#94A3B8")

        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setBrush(bg_deep)
        p.setPen(QPen(border, 1.4))
        p.drawRoundedRect(rect, 7, 7)

        n = len(self._options)
        if n <= 0:
            p.end()
            return
        seg_w = rect.width() / n
        f = QFont("DejaVu Sans", 8)
        for i, (oid, label) in enumerate(self._options):
            srect = QRectF(rect.x() + i * seg_w + 2, rect.y() + 2, seg_w - 4, rect.height() - 4)
            active = (oid == self._current)
            if active:
                p.setBrush(sel_bg)
                p.setPen(QPen(accent2, 1.0))
                p.drawRoundedRect(srect, 5, 5)
            f.setBold(active)
            p.setFont(f)
            p.setPen(sel_txt if active else muted)
            p.drawText(srect, Qt.AlignmentFlag.AlignCenter, label)
        p.end()


class SkinSwatchBar(QFrame):
    """Indicador visual ao vivo das cores reais da skin ativa."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._dots: list[QLabel] = []
        hl = QHBoxLayout(self)
        hl.setContentsMargins(4, 0, 4, 0)
        hl.setSpacing(3)
        for _ in range(4):
            d = QLabel("●")
            d.setStyleSheet("font-size: 13px; background: transparent;")
            self._dots.append(d)
            hl.addWidget(d)

    def apply_tokens(self, tokens: dict) -> None:
        keys = ("bg", "surface", "accent", "accent2")
        for lbl, key in zip(self._dots, keys):
            hx = str(tokens.get(key, "#38BDF8"))
            lbl.setStyleSheet(f"color: {hx}; font-size: 14px; background: transparent;")
            lbl.setToolTip(f"{key}: {hx}")
