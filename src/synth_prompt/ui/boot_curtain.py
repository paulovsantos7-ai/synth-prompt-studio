"""Boot Curtain (tela de carregamento) — DEVe: Declare the idea. Compile the intention. Verify like GOD."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

DEVE_MOTTO = "Declare the idea. Compile the intention. Verify like GOD."
DEFAULT_BOOT_STEPS: tuple[tuple[int, str], ...] = (
    (22, "Declarando taxonomia e panteão de arquétipos…"),
    (48, "Compilando motor perceptual OKLCH / APCA e bridge Lua…"),
    (78, "Indexando inventário rápido e filtros semânticos…"),
    (100, "Verificação íntegra. Sistema pronto."),
)


class BootCurtain(QWidget):
    """Cortina frameless de inicialização com indicadores de fase DEVe e fade-out suave."""

    def __init__(
        self,
        *,
        version: str = "1.5.0",
        banner_path: Path | None = None,
        tokens: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._version = version
        self._tokens: dict[str, Any] = dict(tokens or {})
        self._on_closed: Callable[[], None] | None = None
        self._timer: QTimer | None = None
        self._anim: QPropertyAnimation | None = None
        self._closing = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.SplashScreen
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setFixedSize(620, 360 if banner_path is None else 430)

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame(self)
        self.card.setObjectName("bootCurtainCard")
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(12)

        # Topo: badge + botão pular
        top_row = QHBoxLayout()
        self.badge_lbl = QLabel(f"SYNTH-PROMPT  //  v{self._version}")
        self.badge_lbl.setObjectName("bootBadge")
        self.skip_btn = QPushButton("Pular (ESC)")
        self.skip_btn.setObjectName("bootSkipBtn")
        self.skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.skip_btn.setFixedHeight(26)
        self.skip_btn.clicked.connect(lambda: self.finish())
        top_row.addWidget(self.badge_lbl)
        top_row.addStretch(1)
        top_row.addWidget(self.skip_btn)
        lay.addLayout(top_row)

        # Arte opcional (banner)
        if banner_path is not None and banner_path.exists():
            pix = QPixmap(str(banner_path))
            if not pix.isNull():
                img_lbl = QLabel()
                img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                img_lbl.setPixmap(
                    pix.scaled(
                        560,
                        110,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                lay.addWidget(img_lbl)

        # Marca DEVe
        self.brand_lbl = QLabel("DEVe")
        self.brand_lbl.setObjectName("bootBrand")
        self.brand_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.motto_lbl = QLabel(DEVE_MOTTO)
        self.motto_lbl.setObjectName("bootMotto")
        self.motto_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.motto_lbl.setWordWrap(True)

        lay.addStretch(1)
        lay.addWidget(self.brand_lbl)
        lay.addWidget(self.motto_lbl)
        lay.addStretch(1)

        # Indicadores visuais das 4 fases
        phase_row = QHBoxLayout()
        phase_row.setSpacing(8)
        self._phase_pills: list[QLabel] = []
        for label in ("1. DECLARE", "2. COMPILE", "3. VERIFY", "4. READY"):
            pill = QLabel(label)
            pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pill.setFixedHeight(26)
            self._phase_pills.append(pill)
            phase_row.addWidget(pill, 1)
        lay.addLayout(phase_row)

        # Progresso + mensagem de status
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        lay.addWidget(self.progress)

        self.status_lbl = QLabel("Inicializando núcleo…")
        self.status_lbl.setObjectName("bootStatus")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.status_lbl)

        root_lay.addWidget(self.card)
        self.apply_skin_tokens(self._tokens)
        self._center_on_screen()

    def _center_on_screen(self) -> None:
        app = QApplication.instance()
        screen = app.primaryScreen() if app is not None else None
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def apply_skin_tokens(self, tokens: dict[str, Any]) -> None:
        self._tokens = dict(tokens or {})
        bg = str(self._tokens.get("bg_deep") or self._tokens.get("bg", "#0B1020"))
        panel = str(self._tokens.get("bg_panel") or self._tokens.get("surface", "#11182C"))
        border = str(self._tokens.get("border", "#38BDF8"))
        text = str(self._tokens.get("text") or self._tokens.get("fg", "#F8FAFC"))
        muted = str(self._tokens.get("muted", "#94A3B8"))
        accent = str(self._tokens.get("accent", "#38BDF8"))
        self.setStyleSheet(
            f"""
            QFrame#bootCurtainCard {{
                background-color: {bg};
                border: 2px solid {accent};
                border-radius: 14px;
            }}
            QLabel#bootBadge {{
                color: {accent};
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 1px;
                background: transparent;
            }}
            QLabel#bootBrand {{
                color: {text};
                font-size: 46px;
                font-weight: 900;
                letter-spacing: 6px;
                background: transparent;
            }}
            QLabel#bootMotto {{
                color: {muted};
                font-size: 13px;
                font-weight: 600;
                letter-spacing: 0.4px;
                background: transparent;
            }}
            QLabel#bootStatus {{
                color: {muted};
                font-size: 12px;
                background: transparent;
            }}
            QPushButton#bootSkipBtn {{
                background-color: {panel};
                color: {muted};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton#bootSkipBtn:hover {{
                color: {text};
                border-color: {accent};
            }}
            QProgressBar {{
                background-color: {panel};
                border: 1px solid {border};
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background-color: {accent};
                border-radius: 3px;
            }}
            """
        )
        self._refresh_phase_pills(self.progress.value())

    def _refresh_phase_pills(self, percent: int) -> None:
        panel = str(self._tokens.get("bg_panel") or self._tokens.get("surface", "#11182C"))
        border = str(self._tokens.get("border", "#334155"))
        muted = str(self._tokens.get("muted", "#94A3B8"))
        accent = str(self._tokens.get("accent", "#38BDF8"))
        accent_fg = str(self._tokens.get("accent_fg", "#090B10"))
        good = str(self._tokens.get("good", "#34D399"))

        thresholds = (10, 40, 70, 95)
        for idx, pill in enumerate(self._phase_pills):
            if percent >= thresholds[idx]:
                is_done = idx < 3 and percent >= thresholds[idx + 1]
                col = good if is_done else accent
                pill.setStyleSheet(
                    f"background-color: {col}; color: {accent_fg}; "
                    f"border: 1px solid {col}; border-radius: 6px; font-size: 10px; font-weight: 800;"
                )
            else:
                pill.setStyleSheet(
                    f"background-color: {panel}; color: {muted}; "
                    f"border: 1px solid {border}; border-radius: 6px; font-size: 10px; font-weight: 700;"
                )

    def set_progress(self, percent: int, message: str) -> None:
        val = max(0, min(100, int(percent)))
        self.progress.setValue(val)
        self.status_lbl.setText(message)
        self._refresh_phase_pills(val)
        app = QApplication.instance()
        if app is not None:
            app.processEvents()

    def run_sequence(
        self,
        steps: tuple[tuple[int, str], ...] | list[tuple[int, str]] = DEFAULT_BOOT_STEPS,
        *,
        on_finished: Callable[[], None] | None = None,
        step_ms: int = 230,
    ) -> None:
        """Executa sequência assíncrona não-bloqueante de passos e fecha com fade-out."""
        self._on_closed = on_finished
        queue = list(steps)
        self.show()

        def _tick() -> None:
            if self._closing:
                return
            if not queue:
                if self._timer is not None:
                    self._timer.stop()
                self.finish(on_closed=on_finished)
                return
            pct, msg = queue.pop(0)
            self.set_progress(pct, msg)

        self._timer = QTimer(self)
        self._timer.timeout.connect(_tick)
        _tick()
        self._timer.start(max(40, int(step_ms)))

    def finish(self, on_closed: Callable[[], None] | None = None) -> None:
        if self._closing:
            return
        self._closing = True
        if self._timer is not None:
            self._timer.stop()
        callback = on_closed or self._on_closed
        self._on_closed = None

        def _done() -> None:
            self.close()
            if callable(callback):
                callback()

        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(220)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(_done)
        self._anim.start()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Space):
            self.finish()
            return
        super().keyPressEvent(event)
