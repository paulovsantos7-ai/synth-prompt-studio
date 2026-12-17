"""Gerenciador de skins estilo Winamp (.qss + .json + importador .wsz) com WCAG AA."""
from __future__ import annotations

import configparser
import json
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from synth_prompt.config import UI_DIR


@dataclass(frozen=True)
class SkinDescriptor:
    skin_id: str
    name: str
    category: str
    bg: str
    surface: str
    fg: str
    muted: str
    accent: str
    accent_fg: str
    border: str
    bg_alpha_default: int
    font_family: str
    font_pt: int
    anim_wave_enabled: bool
    qss_path: Path | None = None


def resolve_skins_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        cand = meipass / "synth_prompt" / "ui" / "skins"
        if cand.is_dir():
            return cand
    return UI_DIR / "skins"


def resolve_icons_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        cand = meipass / "assets" / "icons"
        if cand.is_dir():
            return cand
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "assets" / "icons"
        if cand.is_dir():
            return cand
    return Path("assets/icons")


def _srgb_to_linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Cor hex inválida: {hex_color!r}")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return 0.2126 * _srgb_to_linear(r) + 0.7152 * _srgb_to_linear(g) + 0.0722 * _srgb_to_linear(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1, l2 = sorted((relative_luminance(fg_hex), relative_luminance(bg_hex)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def validate_skin_wcag_aa(skin: SkinDescriptor, min_ratio: float = 4.5) -> list[str]:
    checks = [
        ("fg/bg", skin.fg, skin.bg),
        ("fg/surface", skin.fg, skin.surface),
        ("muted/bg", skin.muted, skin.bg),
        ("muted/surface", skin.muted, skin.surface),
        ("accent/bg", skin.accent, skin.bg),
        ("accent_fg/accent", skin.accent_fg, skin.accent),
    ]
    errors: list[str] = []
    for label, fg, bg in checks:
        ratio = contrast_ratio(fg, bg)
        if ratio < min_ratio:
            errors.append(f"{skin.skin_id}:{label} {fg}/{bg} = {ratio:.2f}:1 (< {min_ratio}:1)")
    return errors


def list_skins(skins_dir: Path | None = None) -> dict[str, SkinDescriptor]:
    sdir = resolve_skins_dir() if skins_dir is None else skins_dir
    out: dict[str, SkinDescriptor] = {}
    if not sdir.is_dir():
        return out
    for meta_path in sorted(sdir.glob("*.json")):
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        skin_id = str(raw.get("id") or meta_path.stem)
        qss_cand = meta_path.with_suffix(".qss")
        out[skin_id] = SkinDescriptor(
            skin_id=skin_id,
            name=str(raw.get("name", skin_id)),
            category=str(raw.get("category", "built-in")),
            bg=str(raw["bg"]),
            surface=str(raw["surface"]),
            fg=str(raw["fg"]),
            muted=str(raw["muted"]),
            accent=str(raw["accent"]),
            accent_fg=str(raw["accent_fg"]),
            border=str(raw.get("border", raw["accent"])),
            bg_alpha_default=int(raw.get("bg_alpha_default", 232)),
            font_family=str(raw.get("font_family", "JetBrains Mono")),
            font_pt=int(raw.get("font_pt", 10)),
            anim_wave_enabled=bool(raw.get("anim_wave_enabled", True)),
            qss_path=qss_cand if qss_cand.exists() else None,
        )
    return out


def load_skin_qss(skin_id: str, skins_dir: Path | None = None) -> tuple[SkinDescriptor | None, str]:
    skins = list_skins(skins_dir)
    skin = skins.get(skin_id) or skins.get("cyber_glass")
    base_qss = ""
    base_path = UI_DIR / "styles.qss"
    if getattr(sys, "frozen", False):
        cand = Path(getattr(sys, "_MEIPASS", "")) / "synth_prompt" / "ui" / "styles.qss"
        if cand.exists():
            base_path = cand
    if base_path.exists():
        base_qss = base_path.read_text(encoding="utf-8")
    if skin is None:
        return None, base_qss
    override_qss = ""
    if skin.qss_path and skin.qss_path.exists():
        override_qss = skin.qss_path.read_text(encoding="utf-8")
    return skin, f"{base_qss}\n\n/* === SKIN OVERRIDE: {skin.skin_id} === */\n{override_qss}"


def parse_wsz_archive(wsz_path: Path) -> dict[str, Any]:
    """Extrai paleta de um pacote .wsz (ZIP Winamp): pledit.txt + viscolor.txt."""
    result: dict[str, Any] = {
        "source": str(wsz_path),
        "pledit": {},
        "viscolor_rgb": [],
        "has_main_bmp": False,
    }
    with zipfile.ZipFile(wsz_path, "r") as zf:
        by_lower = {name.lower().rsplit("/", 1)[-1]: name for name in zf.namelist()}
        result["has_main_bmp"] = "main.bmp" in by_lower

        if "pledit.txt" in by_lower:
            raw_txt = zf.read(by_lower["pledit.txt"]).decode("latin-1", errors="replace")
            cp = configparser.ConfigParser()
            cp.read_string(raw_txt)
            if cp.has_section("Text"):
                for key in ("normal", "current", "normalbg", "selectedbg", "font"):
                    if cp.has_option("Text", key):
                        result["pledit"][key] = cp.get("Text", key).strip()

        if "viscolor.txt" in by_lower:
            raw_vis = zf.read(by_lower["viscolor.txt"]).decode("latin-1", errors="replace")
            rgb_list: list[tuple[int, int, int]] = []
            for line in raw_vis.splitlines():
                clean = line.split("//", 1)[0].strip()
                if not clean:
                    continue
                parts = [p.strip() for p in clean.split(",")[:3]]
                if len(parts) == 3 and all(p.isdigit() for p in parts):
                    r, g, b = (max(0, min(255, int(p))) for p in parts)
                    rgb_list.append((r, g, b))
            result["viscolor_rgb"] = rgb_list[:24]

    return result
