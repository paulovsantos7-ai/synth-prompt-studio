import math

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class RotaryKnob(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        title: str,
        low_label: str,
        high_label: str,
        accent_hex: str = "#38bdf8",
        initial: int = 50,
        parent=None,
    ):
        super().__init__(parent)
        self.title = title
        self.low_label = low_label
        self.high_label = high_label
        self.accent = QColor(accent_hex)
        self._value = max(0, min(100, initial))
        self._dragging = False
        self._last_y = 0.0
        self._hover = False

        self.setMinimumSize(102, 108)
        self.setMaximumSize(130, 118)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setMouseTracking(True)
        self.setToolTip(
            f"{title}: arraste na vertical ou role o mouse (duplo-clique reseta para 50%)"
        )

    def value(self) -> int:
        return self._value

    def setValue(self, val: int) -> None:
        clamped = max(0, min(100, int(val)))
        if clamped != self._value:
            self._value = clamped
            self.update()
            self.valueChanged.emit(self._value)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._last_y = event.globalPosition().y()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            dy = self._last_y - event.globalPosition().y()
            self._last_y = event.globalPosition().y()
            self.setValue(self._value + int(round(dy * 0.8)))
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        self.setValue(50)
        event.accept()

    def wheelEvent(self, event) -> None:
        step = 5 if event.angleDelta().y() > 0 else -5
        self.setValue(self._value + step)
        event.accept()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy, radius = w / 2.0, 52.0, 26.0

        p.setPen(QColor("#cbd5e1"))
        p.setFont(QFont("Inter", 7, QFont.Weight.Bold))
        p.drawText(QRectF(0, 1, w, 16), Qt.AlignmentFlag.AlignCenter, self.title)

        for tick in range(0, 11):
            ang = math.radians(225.0 - 270.0 * (tick / 10.0))
            r_in = radius + 8
            r_out = radius + (12 if tick in (0, 5, 10) else 10)
            tick_col = self.accent if (tick * 10 <= self._value) else QColor(148, 163, 184, 70)
            p.setPen(QPen(tick_col, 1.3))
            p.drawLine(
                QPointF(cx + r_in * math.cos(ang), cy - r_in * math.sin(ang)),
                QPointF(cx + r_out * math.cos(ang), cy - r_out * math.sin(ang)),
            )

        if self._hover or self._dragging:
            glow = QColor(self.accent)
            glow.setAlpha(48)
            p.setBrush(glow)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), radius + 9, radius + 9)

        arc_rect = QRectF(cx - radius - 3, cy - radius - 3, (radius + 3) * 2, (radius + 3) * 2)
        p.setPen(QPen(QColor(255, 255, 255, 32), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, 225 * 16, -270 * 16)

        t = self._value / 100.0
        p.setPen(QPen(self.accent, 4.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, 225 * 16, int(-270 * t * 16))

        grad = QLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius)
        grad.setColorAt(0.0, QColor(42, 48, 66, 238))
        grad.setColorAt(1.0, QColor(15, 20, 32, 248))
        p.setBrush(grad)
        border = self.accent if (self._hover or self._dragging) else QColor(255, 255, 255, 48)
        p.setPen(QPen(border, 1.4))
        p.drawEllipse(QPointF(cx, cy), radius - 3, radius - 3)

        rad = math.radians(225.0 - 270.0 * t)
        x1, y1 = cx + (radius - 12) * math.cos(rad), cy - (radius - 12) * math.sin(rad)
        x2, y2 = cx + (radius - 4) * math.cos(rad), cy - (radius - 4) * math.sin(rad)
        p.setPen(QPen(self.accent, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        p.setPen(QColor("#f8fafc"))
        p.setFont(QFont("JetBrains Mono", 8, QFont.Weight.Bold))
        p.drawText(QRectF(cx - 22, cy - 9, 44, 18), Qt.AlignmentFlag.AlignCenter, f"{self._value}%")

        p.setPen(QColor("#94a3b8"))
        p.setFont(QFont("Inter", 7))
        p.drawText(QRectF(2, h - 18, w / 2 - 2, 16), Qt.AlignmentFlag.AlignLeft, self.low_label)
        p.drawText(QRectF(w / 2, h - 18, w / 2 - 2, 16), Qt.AlignmentFlag.AlignRight, self.high_label)
