"""Compact, subtly animated response display. Not an audio signal or an AI quality metric."""
from __future__ import annotations
import math
from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QTimer, QElapsedTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget, QSizePolicy
from synth_prompt.core.drive_spectrum import ORDER, LABELS, normalize, channel_at, response_at

class SpectralField(QWidget):
    channelActivated = pyqtSignal(str)
    _PALETTE = ('#e77870','#efad70','#e6d477','#89ce8c','#6ecfbd','#75a9ed','#aa9de7','#df98c8')

    def __init__(self, parent=None):
        super().__init__(parent)
        self._values = (0,)*8
        self._quiet = False
        self._noir = False
        self._hover = -1
        self._cache_key = None
        self._paths = []
        self._clock = QElapsedTimer()
        self._clock.start()
        self._motion = QTimer(self)
        self._motion.setInterval(67)  # ~15 Hz, cached paths; no geometry rebuild.
        self._motion.timeout.connect(self._motion_tick)
        self.setMinimumSize(180,112)
        self.setMaximumHeight(176)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.setMouseTracking(True)
        self.setAccessibleName('Resposta dos oito parâmetros')
        self.setAccessibleDescription('Curvas de intensidade dos knobs com oscilação visual decorativa, não áudio nem avaliação da IA.')
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def apply_tokens(self, tokens):
        noir = bool(tokens.get('is_light',False))
        if noir != self._noir:
            self._noir=noir; self.update()

    def set_options(self, *, discreto=False):
        quiet=bool(discreto)
        if quiet != self._quiet:
            self._quiet=quiet; self._sync_motion(); self.update()

    def set_values(self, knobs):
        values=normalize(knobs)
        if values != self._values:
            self._values=values; self._sync_motion(); self.update()

    def _sync_motion(self):
        active = self.isVisible() and not self._quiet and any(self._values)
        if active and not self._motion.isActive():
            self._motion.start()
        elif not active:
            self._motion.stop()

    def _motion_tick(self):
        if not self.isVisible() or self._quiet:
            self._motion.stop()
        elif not self.window().isMinimized():
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_motion()

    def hideEvent(self, event):
        self._motion.stop()
        super().hideEvent(event)

    def _fraction(self,event):
        return max(0.,min(.999999,(event.position().x()-14)/max(1,self.width()-28)))

    def mouseMoveEvent(self,event):
        i=channel_at(self._fraction(event))
        tip=f'{LABELS[i]}: {self._values[i]} / 100 · clique para focar o controle'
        if i != self._hover or self.toolTip() != tip:
            self._hover=i; self.setToolTip(tip)
        super().mouseMoveEvent(event)

    def mousePressEvent(self,event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.channelActivated.emit(ORDER[channel_at(self._fraction(event))]); event.accept()
        else:
            super().mousePressEvent(event)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        w,h=float(self.width()),float(self.height())
        # Deliberately no opaque screen rectangle: inherit the surrounding surface.
        if w < 30 or h < 24:
            p.end(); return
        left, span, cy=14.,w-28.,h*.5
        key = (w, h, self._values)
        if key != self._cache_key:
            self._paths = []
            for j, value in enumerate(self._values):
                if not value:
                    continue
                d = value / 100.
                path = QPainterPath()
                for k in range(161):
                    x = k / 160.
                    pt = QPointF(left + span*x, cy-h*response_at(j,d,x))
                    if k == 0: path.moveTo(pt)
                    else: path.lineTo(pt)
                self._paths.append((j,d,path))
            self._cache_key = key
        t = self._clock.elapsed() / 1000.
        for j,d,path in self._paths:
            # A slow 4-second breathing cycle, only +/- 3.5% of amplitude.
            pulse = 1. if self._quiet else 1. + .035*math.sin(t*math.tau/4.+j*.43)
            p.save()
            p.translate(0.,cy); p.scale(1.,pulse); p.translate(0.,-cy)
            c=QColor(self._PALETTE[j])
            if self._noir:
                c=QColor('#a83340' if j in (3,6) else '#514b47')
            factor=.55 if self._quiet else 1.
            # Thin optical trace + localized soft halo, no filled shapes.
            for width,opacity in ((6.,.065),(3.,.14),(1.25,.90)):
                col=QColor(c); col.setAlphaF(min(1.,opacity*d**.65*factor))
                pen=QPen(col); pen.setWidthF(width); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen); p.drawPath(path)
            p.restore()
        p.end()
