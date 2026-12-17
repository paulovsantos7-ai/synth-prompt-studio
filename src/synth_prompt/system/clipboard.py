import shutil
import subprocess
from collections.abc import Callable


def copy_text(text: str, qt_fallback: Callable[[str], None] | None = None) -> str:
    if qt_fallback is not None:
        qt_fallback(text)
        return "QT-CLIPBOARD"

    backends = (
        ("XCLIP", ["xclip", "-selection", "clipboard"]),
        ("WL-COPY", ["wl-copy"]),
        ("XSEL", ["xsel", "--clipboard", "--input"]),
    )
    payload = text.encode("utf-8")
    for name, cmd in backends:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(
                    cmd,
                    input=payload,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=1.5,
                )
                return name
            except Exception:
                continue
    raise RuntimeError("Nenhum backend de clipboard disponível")
