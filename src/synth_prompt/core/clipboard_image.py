"""Suporte a Ctrl+C / Ctrl+V de imagens (raw, Nemo file URLs ou caminho) em PyQt6."""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QObject, pyqtSignal
from PyQt6.QtGui import QImage, QKeySequence
from PyQt6.QtWidgets import QApplication, QWidget

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


class ImageClipboardFilter(QObject):
    """Intercepta Ctrl+V (imagem/arquivo) e Ctrl+C (copiar imagem carregada) sem quebrar texto."""

    image_pasted = pyqtSignal(QImage, str)
    image_copied = pyqtSignal(str)

    def __init__(
        self,
        owner: QWidget,
        get_current_image: Callable[[], QImage | None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._owner = owner
        self._get_current_image = get_current_image

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            if not self._owner.isActiveWindow():
                return False
            focus = QApplication.focusWidget()
            if focus is not None:
                if watched is not focus:
                    return False
            elif watched is not self._owner:
                return False

            if event.matches(QKeySequence.StandardKey.Paste):
                if self.try_paste_image():
                    return True
            elif event.matches(QKeySequence.StandardKey.Copy):
                if not self._has_selected_text(watched) and self.try_copy_current_image():
                    return True
        return super().eventFilter(watched, event)

    @staticmethod
    def _has_selected_text(widget) -> bool:
        if hasattr(widget, "textCursor"):
            try:
                return bool(widget.textCursor().hasSelection())
            except Exception:
                return False
        if hasattr(widget, "hasSelectedText"):
            try:
                return bool(widget.hasSelectedText())
            except Exception:
                return False
        return False

    def try_copy_current_image(self) -> bool:
        img = self._get_current_image()
        if img is not None and not img.isNull():
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setImage(img)
                self.image_copied.emit(f"{img.width()}x{img.height()}")
                return True
        return False

    def try_paste_image(self) -> bool:
        cb = QApplication.clipboard()
        if cb is None:
            return False
        mime = cb.mimeData()
        if mime is None:
            return False

        # 1. Print, navegador ou editor de imagem
        if mime.hasImage():
            image = cb.image()
            if not image.isNull():
                self.image_pasted.emit(image, "clipboard")
                return True

        # 2. Arquivo de imagem copiado com Ctrl+C no Nemo / gerenciador de arquivos
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file():
                        image = QImage(str(path))
                        if not image.isNull():
                            self.image_pasted.emit(image, str(path))
                            return True

        # 3. Caminho local de imagem colado como texto
        if mime.hasText():
            raw = mime.text().strip().strip("'\"")
            if raw.startswith("file://"):
                raw = raw.removeprefix("file://")
            if raw and "\n" not in raw:
                path = Path(raw)
                if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file():
                    image = QImage(str(path))
                    if not image.isNull():
                        self.image_pasted.emit(image, str(path))
                        return True

        return False


def qimage_to_base64_png(image: QImage) -> str:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    return base64.b64encode(bytes(ba)).decode("ascii")
