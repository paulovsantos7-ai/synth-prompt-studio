"""Motor perceptual de skins: OKLCH -> sRGB (gamut clipping) -> APCA 0.0.98G-4g + WCAG 2.x -> DTCG 2025.10 -> PyQt6."""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Constantes APCA 0.0.98G-4g (Myndex / W3C Silver draft)
_APCA_TRC = 2.4
_APCA_RCO, _APCA_GCO, _APCA_BCO = 0.2126729, 0.7151522, 0.0721750
_APCA_NORM_BG, _APCA_NORM_TXT = 0.56, 0.57
_APCA_REV_TXT, _APCA_REV_BG = 0.62, 0.65
_APCA_SCALE = 1.14
_APCA_BLK_THRS, _APCA_BLK_CLMP = 0.022, 1.414
_APCA_LO_CLIP, _APCA_DELTA_Y_MIN = 0.001, 0.0005
_APCA_LO_THRESH, _APCA_LO_OFFSET, _APCA_LO_FACTOR = 0.035991, 0.027, 27.7847239587675

RGB = tuple[float, float, float]
OKLCH = tuple[float, float, float]
OKLab = tuple[float, float, float]


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def oklab_to_linear_srgb(L: float, a: float, b: float) -> RGB:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ * l_ * l_, m_ * m_ * m_, s_ * s_ * s_
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def linear_srgb_to_oklab(r: float, g: float, b: float) -> OKLab:
    l = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def _in_srgb_gamut(rgb: RGB, eps: float = 1e-6) -> bool:
    return all(-eps <= ch <= 1.0 + eps for ch in rgb)


def oklch_to_rgb_gamut(L: float, C: float, h_deg: float) -> RGB:
    """Gamut-clipping perceptual por busca binária em chroma (preserva L e hue)."""
    L = max(0.0, min(1.0, float(L)))
    C = max(0.0, float(C))
    rad = math.radians(h_deg % 360.0)
    cos_h, sin_h = math.cos(rad), math.sin(rad)

    cand = oklab_to_linear_srgb(L, C * cos_h, C * sin_h)
    if not _in_srgb_gamut(cand):
        lo, hi = 0.0, C
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            trial = oklab_to_linear_srgb(L, mid * cos_h, mid * sin_h)
            if _in_srgb_gamut(trial):
                lo = mid
                cand = trial
            else:
                hi = mid
    return tuple(_linear_to_srgb(ch) for ch in cand)  # type: ignore[return-value]


def rgb_to_hex(rgb: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(int(round(max(0.0, min(1.0, ch)) * 255)) for ch in rgb))


def hex_to_rgb(hx: str) -> RGB:
    s = str(hx).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"HEX inválido: {hx!r}")
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def hex_to_rgba_str(hx: str, alpha_0_255: int) -> str:
    r, g, b = hex_to_rgb(hx)
    a = max(0, min(255, int(alpha_0_255)))
    return f"rgba({int(round(r * 255))}, {int(round(g * 255))}, {int(round(b * 255))}, {a})"


def mix_hex(h1: str, h2: str, t: float) -> str:
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = hex_to_rgb(h1)
    r2, g2, b2 = hex_to_rgb(h2)
    return rgb_to_hex((r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t))


def oklch_hex(L: float, C: float, h_deg: float) -> str:
    return rgb_to_hex(oklch_to_rgb_gamut(L, C, h_deg))


def hex_to_oklab(hx: str) -> OKLab:
    r, g, b = hex_to_rgb(hx)
    return linear_srgb_to_oklab(_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b))


def delta_e_ok(hex1: str, hex2: str) -> float:
    l1, a1, b1 = hex_to_oklab(hex1)
    l2, a2, b2 = hex_to_oklab(hex2)
    return math.sqrt((l1 - l2) ** 2 + (a1 - a2) ** 2 + (b1 - b2) ** 2)


def _soft_clamp_y(rgb: RGB) -> float:
    y = (
        _APCA_RCO * (rgb[0] ** _APCA_TRC)
        + _APCA_GCO * (rgb[1] ** _APCA_TRC)
        + _APCA_BCO * (rgb[2] ** _APCA_TRC)
    )
    if y <= _APCA_BLK_THRS:
        y += (_APCA_BLK_THRS - y) ** _APCA_BLK_CLMP
    return y


def apca_lc(text_hex: str, bg_hex: str) -> float:
    """Retorna Lc assinado APCA 0.0.98G-4g (+ BoW / - WoB)."""
    y_txt = _soft_clamp_y(hex_to_rgb(text_hex))
    y_bg = _soft_clamp_y(hex_to_rgb(bg_hex))
    if abs(y_bg - y_txt) < _APCA_DELTA_Y_MIN:
        return 0.0
    if y_bg > y_txt:
        sapc = ((y_bg ** _APCA_NORM_BG) - (y_txt ** _APCA_NORM_TXT)) * _APCA_SCALE
        if sapc < _APCA_LO_CLIP:
            return 0.0
        out = (sapc - sapc * _APCA_LO_FACTOR * _APCA_LO_OFFSET) if sapc < _APCA_LO_THRESH else (sapc - _APCA_LO_OFFSET)
        return out * 100.0
    sapc = ((y_bg ** _APCA_REV_BG) - (y_txt ** _APCA_REV_TXT)) * _APCA_SCALE
    if sapc > -_APCA_LO_CLIP:
        return 0.0
    out = (sapc - sapc * _APCA_LO_FACTOR * _APCA_LO_OFFSET) if sapc > -_APCA_LO_THRESH else (sapc + _APCA_LO_OFFSET)
    return out * 100.0


def relative_luminance(hx: str) -> float:
    r, g, b = (_srgb_to_linear(ch) for ch in hex_to_rgb(hx))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag2_ratio(fg_hex: str, bg_hex: str) -> float:
    l1, l2 = relative_luminance(fg_hex), relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _pick_on_accent(accent_hex: str) -> str:
    dark_fg, light_fg = "#090B10", "#FFFFFF"
    return dark_fg if abs(apca_lc(dark_fg, accent_hex)) >= abs(apca_lc(light_fg, accent_hex)) else light_fg


def _tune_text_for_dual_gate(
    ref_bg_hex: str,
    target_hue: float,
    target_c: float,
    start_l: float,
    is_light_bg: bool,
    min_abs_lc: float,
    max_abs_lc: float,
    min_wcag: float,
) -> str:
    """Ajusta L até satisfazer APCA (sem halation) e WCAG 2.x simultaneamente."""
    L = start_l
    step = -0.012 if is_light_bg else 0.012
    best = oklch_hex(L, target_c, target_hue)
    for _ in range(60):
        cand = oklch_hex(L, target_c, target_hue)
        mag = abs(apca_lc(cand, ref_bg_hex))
        ratio = wcag2_ratio(cand, ref_bg_hex)
        best = cand
        if min_abs_lc <= mag <= max_abs_lc and ratio >= min_wcag:
            return cand
        if mag < min_abs_lc or ratio < min_wcag:
            L = max(0.05, min(0.97, L + step))
        else:
            L = max(0.05, min(0.97, L - step))
    return best


def _tune_accent_for_dual_gate(
    bg_hex: str,
    accent_oklch: OKLCH,
    is_light_bg: bool,
    min_btn_lc: float = 62.0,
    min_wcag: float = 4.65,
) -> tuple[str, str]:
    """Garante contraste APCA >= 62 e WCAG >= 4.65 em (accent/bg) e (accent_fg/accent)."""
    L, C, h = accent_oklch
    step = -0.012 if is_light_bg else 0.012
    best_acc = oklch_hex(L, C, h)
    best_fg = _pick_on_accent(best_acc)
    for _ in range(50):
        acc = oklch_hex(L, C, h)
        fg = _pick_on_accent(acc)
        best_acc, best_fg = acc, fg
        if (
            abs(apca_lc(fg, acc)) >= min_btn_lc
            and wcag2_ratio(fg, acc) >= min_wcag
            and wcag2_ratio(acc, bg_hex) >= min_wcag
        ):
            return acc, fg
        L = max(0.18, min(0.94, L + step))
    return best_acc, best_fg


@dataclass(frozen=True)
class SkinSpec:
    id: str
    name: str
    cognitive_mode: str
    polarity: str  # "dark" | "light"
    bg_oklch: OKLCH
    accent_oklch: OKLCH
    good_oklch: OKLCH
    warn_oklch: OKLCH
    danger_oklch: OKLCH
    radius_px: int = 6
    pad_v: int = 5
    pad_h: int = 9
    font_family: str = "Inter, Noto Sans, DejaVu Sans, sans-serif"


BUILTIN_SKINS: dict[str, SkinSpec] = {
    "nocturne_calm": SkinSpec(
        id="nocturne_calm",
        name="🌙 Nocturne Calm (Foco Profundo)",
        cognitive_mode="calm_deep_focus",
        polarity="dark",
        bg_oklch=(0.16, 0.032, 255.0),
        accent_oklch=(0.79, 0.125, 220.0),
        good_oklch=(0.76, 0.125, 155.0),
        warn_oklch=(0.82, 0.130, 85.0),
        danger_oklch=(0.68, 0.175, 24.0),
        radius_px=6,
        pad_v=5,
        pad_h=9,
    ),
    "paper_daylight": SkinSpec(
        id="paper_daylight",
        name="📄 E-Ink Paper (Leitura Diurna)",
        cognitive_mode="daylight_zero_glare",
        polarity="light",
        bg_oklch=(0.955, 0.016, 85.0),
        accent_oklch=(0.48, 0.150, 30.0),
        good_oklch=(0.46, 0.120, 150.0),
        warn_oklch=(0.54, 0.135, 70.0),
        danger_oklch=(0.46, 0.175, 22.0),
        radius_px=4,
        pad_v=5,
        pad_h=9,
    ),
    "atelier_amber": SkinSpec(
        id="atelier_amber",
        name="🕯️ Circadian Amber (Noite / Baixa Luz Azul)",
        cognitive_mode="circadian_low_blue",
        polarity="dark",
        bg_oklch=(0.19, 0.040, 68.0),
        accent_oklch=(0.83, 0.145, 82.0),
        good_oklch=(0.76, 0.110, 132.0),
        warn_oklch=(0.82, 0.140, 62.0),
        danger_oklch=(0.68, 0.175, 25.0),
        radius_px=7,
        pad_v=6,
        pad_h=10,
    ),
    "sage_neuro": SkinSpec(
        id="sage_neuro",
        name="🌿 Sage Neuro (TDAH / Baixo Ruído)",
        cognitive_mode="neurodivergent_low_noise",
        polarity="dark",
        bg_oklch=(0.22, 0.036, 162.0),
        accent_oklch=(0.81, 0.095, 185.0),
        good_oklch=(0.76, 0.105, 145.0),
        warn_oklch=(0.82, 0.110, 92.0),
        danger_oklch=(0.68, 0.155, 26.0),
        radius_px=10,
        pad_v=7,
        pad_h=12,
    ),
    "brutalist_mono": SkinSpec(
        id="brutalist_mono",
        name="⬛ Brutalist Terminal (Mono Zero-Ornamento)",
        cognitive_mode="brutalist_high_velocity",
        polarity="dark",
        bg_oklch=(0.105, 0.000, 0.0),
        accent_oklch=(0.92, 0.000, 0.0),
        good_oklch=(0.78, 0.145, 142.0),
        warn_oklch=(0.85, 0.155, 92.0),
        danger_oklch=(0.68, 0.195, 25.0),
        radius_px=0,
        pad_v=4,
        pad_h=7,
        font_family="JetBrains Mono, Fira Code, DejaVu Sans Mono, monospace",
    ),
    "crimson_audit": SkinSpec(
        id="crimson_audit",
        name="🛡️ Zero-Trust Red-Team (Auditoria / Alerta)",
        cognitive_mode="adversarial_audit",
        polarity="dark",
        bg_oklch=(0.135, 0.044, 352.0),
        accent_oklch=(0.74, 0.175, 26.0),
        good_oklch=(0.76, 0.115, 172.0),
        warn_oklch=(0.82, 0.145, 78.0),
        danger_oklch=(0.68, 0.205, 22.0),
        radius_px=2,
        pad_v=4,
        pad_h=8,
    ),
}


def resolve_skin(
    skin_id: str,
    *,
    scale_pct: int = 100,
    high_contrast: bool = False,
    opacity_pct: int = 96,
) -> dict[str, Any]:
    spec = BUILTIN_SKINS.get(skin_id) or BUILTIN_SKINS["nocturne_calm"]
    L0, C0, h0 = spec.bg_oklch
    is_light = spec.polarity == "light"

    step = -0.045 if is_light else 0.048
    bg_deep = oklch_hex(L0, C0, h0)
    bg_panel = oklch_hex(L0 + step, C0 * 0.95, h0)
    surface = oklch_hex(L0 + step * 1.9, C0 * 0.90, h0)
    surface_alt = oklch_hex(L0 + step * 2.7, C0 * 0.85, h0)
    border = oklch_hex(L0 + step * 3.8, C0 * 0.80, h0)

    text = _tune_text_for_dual_gate(
        surface, h0, min(C0 * 0.35, 0.012), 0.22 if is_light else 0.91, is_light, 74.0, 93.0, 7.2
    )
    muted = _tune_text_for_dual_gate(
        surface, h0, min(C0 * 0.50, 0.020), 0.42 if is_light else 0.74, is_light, 46.0, 70.0, 4.7
    )
    accent, accent_fg = _tune_accent_for_dual_gate(bg_deep, spec.accent_oklch, is_light)
    accent2 = oklch_hex(
        max(0.25, min(0.92, spec.accent_oklch[0] + (-0.06 if is_light else 0.05))),
        spec.accent_oklch[1] * 0.85,
        (spec.accent_oklch[2] + 24.0) % 360.0,
    )
    good = oklch_hex(*spec.good_oklch)
    warn = oklch_hex(*spec.warn_oklch)
    danger = oklch_hex(*spec.danger_oklch)

    if high_contrast:
        text = "#000000" if is_light else "#FFFFFF"
        border = accent

    alpha_panel = max(170, min(255, int(round((opacity_pct / 100.0) * 244))))
    alpha_card = max(185, min(255, int(round((opacity_pct / 100.0) * 250))))
    font_px = max(10, min(18, int(round(13 * scale_pct / 100.0))))
    title_px = max(13, min(24, int(round(16 * scale_pct / 100.0))))

    return {
        "id": spec.id,
        "name": spec.name,
        "cognitive_mode": spec.cognitive_mode,
        "is_light": is_light,
        "bg": bg_deep,
        "bg_deep": bg_deep,
        "bg_panel": bg_panel,
        "panel": bg_panel,
        "panel_rgba": hex_to_rgba_str(bg_panel, alpha_panel),
        "card_rgba": hex_to_rgba_str(surface, alpha_card),
        "surface": surface,
        "surface_alt": surface_alt,
        "border": border,
        "text": text,
        "fg": text,
        "muted": muted,
        "accent": accent,
        "accent2": accent2,
        "accent_fg": accent_fg,
        "sel_bg": accent,
        "sel_text": accent_fg,
        "good": good,
        "warn": warn,
        "danger": danger,
        "radius_px": spec.radius_px,
        "pad_v": spec.pad_v,
        "pad_h": spec.pad_h,
        "font_px": font_px,
        "title_px": title_px,
        "font_family": spec.font_family,
        "oklch_meta": {
            "bg": spec.bg_oklch,
            "accent": spec.accent_oklch,
            "good": spec.good_oklch,
            "warn": spec.warn_oklch,
            "danger": spec.danger_oklch,
        },
    }


def resolve_from_descriptor(
    desc: Any,
    *,
    scale_pct: int = 100,
    high_contrast: bool = False,
    opacity_pct: int = 96,
) -> dict[str, Any]:
    """Constrói tokens autoritativos direto de um SkinDescriptor (.json / .wsz) preservando sua paleta real."""
    sid = str(getattr(desc, "skin_id", "custom"))
    if sid in BUILTIN_SKINS:
        return resolve_skin(sid, scale_pct=scale_pct, high_contrast=high_contrast, opacity_pct=opacity_pct)

    bg_deep = str(getattr(desc, "bg", "#0F172A"))
    surface = str(getattr(desc, "surface", "#162033"))
    text = str(getattr(desc, "fg", "#F1F5F9"))
    muted = str(getattr(desc, "muted", "#94A3B8"))
    accent = str(getattr(desc, "accent", "#38BDF8"))
    accent_fg = str(getattr(desc, "accent_fg", "") or _pick_on_accent(accent))
    border = str(getattr(desc, "border", accent))
    is_light = relative_luminance(bg_deep) > 0.42

    bg_panel = mix_hex(bg_deep, surface, 0.55)
    surface_alt = mix_hex(surface, "#000000" if is_light else "#FFFFFF", 0.12)
    accent2 = mix_hex(accent, "#000000" if is_light else "#FFFFFF", 0.22)

    if high_contrast:
        text = "#000000" if is_light else "#FFFFFF"
        border = accent

    # Garante legibilidade do texto sobre o botão accent
    if wcag2_ratio(accent_fg, accent) < 4.5:
        accent_fg = _pick_on_accent(accent)

    font_raw = str(getattr(desc, "font_family", "Inter"))
    font_family = f"{font_raw}, Noto Sans, DejaVu Sans, sans-serif" if "," not in font_raw else font_raw
    radius_px = 0 if ("flat" in sid or "98" in sid or "crt" in sid) else 6
    alpha_panel = max(170, min(255, int(round((opacity_pct / 100.0) * 244))))
    alpha_card = max(185, min(255, int(round((opacity_pct / 100.0) * 250))))
    base_pt = int(getattr(desc, "font_pt", 10) or 10)
    font_px = max(10, min(18, int(round((base_pt + 2) * scale_pct / 100.0))))
    title_px = max(13, min(24, int(round((base_pt + 6) * scale_pct / 100.0))))

    return {
        "id": sid,
        "name": str(getattr(desc, "name", sid)),
        "cognitive_mode": "legacy_descriptor",
        "is_light": is_light,
        "bg": bg_deep,
        "bg_deep": bg_deep,
        "bg_panel": bg_panel,
        "panel": bg_panel,
        "panel_rgba": hex_to_rgba_str(bg_panel, alpha_panel),
        "card_rgba": hex_to_rgba_str(surface, alpha_card),
        "surface": surface,
        "surface_alt": surface_alt,
        "border": border,
        "text": text,
        "fg": text,
        "muted": muted,
        "accent": accent,
        "accent2": accent2,
        "accent_fg": accent_fg,
        "sel_bg": accent,
        "sel_text": accent_fg,
        "good": "#059669" if is_light else "#34D399",
        "warn": "#D97706" if is_light else "#FBBF24",
        "danger": "#DC2626" if is_light else "#FB7185",
        "radius_px": radius_px,
        "pad_v": 5,
        "pad_h": 9,
        "font_px": font_px,
        "title_px": title_px,
        "font_family": font_family,
    }


def audit_skin(skin_id: str) -> dict[str, Any]:
    t = resolve_skin(skin_id)
    lc_body = apca_lc(t["text"], t["bg_panel"])
    lc_muted = apca_lc(t["muted"], t["surface"])
    lc_acc_fg = apca_lc(t["accent_fg"], t["accent"])
    wcag_body = wcag2_ratio(t["text"], t["surface"])
    wcag_muted = wcag2_ratio(t["muted"], t["surface"])
    wcag_acc_bg = wcag2_ratio(t["accent"], t["bg_deep"])
    wcag_acc_fg = wcag2_ratio(t["accent_fg"], t["accent"])
    passed = (
        (72.0 <= abs(lc_body) <= 98.0)
        and (abs(lc_muted) >= 44.0)
        and (abs(lc_acc_fg) >= 60.0)
        and (wcag_body >= 7.0)
        and (wcag_muted >= 4.5)
        and (wcag_acc_bg >= 4.5)
        and (wcag_acc_fg >= 4.5)
    )
    return {
        "id": t["id"],
        "polarity": "light" if t["is_light"] else "dark",
        "bg_panel": t["bg_panel"],
        "accent": t["accent"],
        "apca_body_lc": round(lc_body, 1),
        "apca_muted_lc": round(lc_muted, 1),
        "apca_accent_btn_lc": round(lc_acc_fg, 1),
        "wcag_body": round(wcag_body, 2),
        "wcag_muted": round(wcag_muted, 2),
        "wcag_acc_bg": round(wcag_acc_bg, 2),
        "pass_gate": passed,
    }


def pairwise_delta_e() -> list[tuple[str, str, float, float]]:
    ids = list(BUILTIN_SKINS.keys())
    out: list[tuple[str, str, float, float]] = []
    toks = {sid: resolve_skin(sid) for sid in ids}
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            d_bg = delta_e_ok(toks[a]["bg_panel"], toks[b]["bg_panel"])
            d_acc = delta_e_ok(toks[a]["accent"], toks[b]["accent"])
            out.append((a, b, round(d_bg, 3), round(d_acc, 3)))
    return out


def export_dtcg_tokens(skin_id: str, out_path: Path) -> Path:
    t = resolve_skin(skin_id)

    def _tok(hx: str, oklch: OKLCH | None = None) -> dict[str, Any]:
        if oklch is not None:
            return {"$type": "color", "$value": {"colorSpace": "oklch", "components": list(oklch), "hex": hx}}
        return {"$type": "color", "$value": {"colorSpace": "srgb", "components": [round(c, 4) for c in hex_to_rgb(hx)], "hex": hx}}

    payload = {
        "$description": f"SYNTH-PROMPT DTCG 2025.10 skin — {t['name']}",
        "meta": {"id": t["id"], "cognitiveMode": t["cognitive_mode"], "polarity": "light" if t["is_light"] else "dark"},
        "color": {
            "bgDeep": _tok(t["bg_deep"], t["oklch_meta"]["bg"]),
            "bgPanel": _tok(t["bg_panel"]),
            "surface": _tok(t["surface"]),
            "border": _tok(t["border"]),
            "text": _tok(t["text"]),
            "muted": _tok(t["muted"]),
            "accent": _tok(t["accent"], t["oklch_meta"]["accent"]),
            "good": _tok(t["good"], t["oklch_meta"]["good"]),
            "warn": _tok(t["warn"], t["oklch_meta"]["warn"]),
            "danger": _tok(t["danger"], t["oklch_meta"]["danger"]),
        },
        "dimension": {
            "radius": {"$type": "dimension", "$value": f"{t['radius_px']}px"},
            "padV": {"$type": "dimension", "$value": f"{t['pad_v']}px"},
            "padH": {"$type": "dimension", "$value": f"{t['pad_h']}px"},
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def sync_skins_dir(skins_dir: Path) -> list[Path]:
    """Grava os 6 temas neuroergonômicos como pares .json/.qss compatíveis com skin_manager.list_skins()."""
    skins_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for sid, spec in BUILTIN_SKINS.items():
        t = resolve_skin(sid)
        meta = {
            "id": sid,
            "name": spec.name,
            "category": f"neuro-{spec.polarity}",
            "bg": t["bg_deep"],
            "surface": t["surface"],
            "fg": t["text"],
            "muted": t["muted"],
            "accent": t["accent"],
            "accent_fg": t["accent_fg"],
            "border": t["border"],
            "bg_alpha_default": 240,
            "font_family": spec.font_family.split(",", 1)[0].strip(),
            "font_pt": 10,
            "anim_wave_enabled": sid not in ("paper_daylight", "sage_neuro", "brutalist_mono"),
            "cognitive_mode": spec.cognitive_mode,
        }
        jp = skins_dir / f"{sid}.json"
        qp = skins_dir / f"{sid}.qss"
        jp.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        qp.write_text(
            f"/* OKLCH/APCA neuroergonomic skin: {sid} ({spec.cognitive_mode}) */\n"
            f"QWidget#launcherPage {{ background-color: {t['bg_deep']}; color: {t['text']}; }}\n",
            encoding="utf-8",
        )
        written.extend([jp, qp])
    return written


def build_global_qss(t: dict[str, Any]) -> str:
    r = int(t.get("radius_px", 6))
    pv = int(t.get("pad_v", 5))
    ph = int(t.get("pad_h", 9))
    font_px = int(t.get("font_px", 13))
    title_px = int(t.get("title_px", 16))
    font_family = str(t.get("font_family", "Inter, Noto Sans, DejaVu Sans, sans-serif"))
    bg_deep = str(t.get("bg_deep") or t.get("bg", "#0F172A"))
    bg_panel = str(t.get("panel_rgba") or t.get("bg_panel") or t.get("surface", "#162033"))
    card_bg = str(t.get("card_rgba") or t.get("surface", "#162033"))
    surface = str(t.get("surface", "#162033"))
    surface_alt = str(t.get("surface_alt", surface))
    border = str(t.get("border", "#38BDF8"))
    text = str(t.get("text") or t.get("fg", "#F1F5F9"))
    muted = str(t.get("muted", "#94A3B8"))
    accent = str(t.get("accent", "#38BDF8"))
    accent_fg = str(t.get("accent_fg") or t.get("sel_text", "#090B10"))
    panel_r = r + 2 if r else 0
    card_r = r + 1 if r else 0

    return f"""
QWidget {{
    background-color: {bg_deep};
    color: {text};
    font-family: {font_family};
    font-size: {font_px}px;
    selection-background-color: {accent};
    selection-color: {accent_fg};
}}
QMainWindow, QDialog, QWidget#launcherPage {{
    background-color: {bg_deep};
}}
QFrame#blueGlassPanel, QFrame#motorCard {{
    background-color: {bg_panel};
    border: 1px solid {border};
    border-radius: {panel_r}px;
}}
QFrame#blueGlassCard {{
    background-color: {card_bg};
    border: 1px solid {border};
    border-radius: {card_r}px;
}}
QLabel {{
    background-color: transparent;
    color: {text};
}}
QLabel#launcherTitle {{
    font-size: {title_px}px;
    font-weight: 800;
    color: {text};
}}
QLabel#launcherAccent {{
    color: {accent};
    font-weight: 700;
}}
QLabel#launcherMuted {{
    color: {muted};
}}
QCheckBox, QRadioButton {{
    background-color: transparent;
    color: {text};
    spacing: 6px;
}}
QPushButton {{
    background-color: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: {r}px;
    padding: {pv}px {ph}px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {surface_alt};
    border-color: {accent};
}}
QPushButton:checked, QPushButton#articulateBtn {{
    background-color: {accent};
    color: {accent_fg};
    border: 1px solid {accent};
    font-weight: 800;
}}
QPushButton:disabled {{
    color: {muted};
    background-color: {bg_deep};
    border-color: {surface};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background-color: {bg_deep};
    color: {text};
    border: 1px solid {border};
    border-radius: {r}px;
    padding: {max(3, pv - 1)}px {max(6, ph - 2)}px;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 1px solid {accent};
}}
QComboBox QAbstractItemView, QMenu {{
    background-color: {surface};
    color: {text};
    border: 1px solid {accent};
    selection-background-color: {accent};
    selection-color: {accent_fg};
}}
QMenu::item:selected {{
    background-color: {accent};
    color: {accent_fg};
}}
QHeaderView::section {{
    background-color: {surface};
    color: {muted};
    border: 1px solid {border};
    padding: {max(2, pv - 2)}px {ph}px;
}}
QListWidget, QListWidget#taxList, QTreeWidget, QTableWidget {{
    background-color: {bg_deep};
    alternate-background-color: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: {r}px;
    outline: 0;
}}
QListWidget::item, QTreeWidget::item {{
    padding: {max(3, pv - 1)}px {max(5, ph - 3)}px;
    border-radius: {max(0, r - 2)}px;
}}
QListWidget::item:selected, QTreeWidget::item:selected {{
    background-color: {accent};
    color: {accent_fg};
    font-weight: 700;
}}
QListWidget::item:hover:!selected, QTreeWidget::item:hover:!selected {{
    background-color: {surface_alt};
}}
QTabWidget::pane {{
    background-color: {bg_panel};
    border: 1px solid {border};
    border-radius: {r}px;
}}
QTabBar::tab {{
    background-color: {surface};
    color: {muted};
    border: 1px solid {border};
    border-bottom: none;
    padding: {pv}px {ph + 2}px;
    margin-right: 2px;
    border-top-left-radius: {r}px;
    border-top-right-radius: {r}px;
}}
QTabBar::tab:selected {{
    background-color: {bg_panel};
    color: {accent};
    border-color: {accent};
    font-weight: 700;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {surface_alt};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px;
    margin: -5px 0;
    border-radius: {7 if r else 0}px;
    background: {accent};
    border: 1px solid {bg_deep};
}}
QSplitter::handle {{
    background-color: {border};
}}
QScrollBar:vertical {{
    background: {bg_deep};
    width: 10px;
}}
QScrollBar::handle:vertical {{
    background: {surface_alt};
    min-height: 24px;
    border-radius: {min(4, r)}px;
}}
QScrollBar::handle:vertical:hover {{
    background: {accent};
}}
QToolTip {{
    background-color: {surface_alt};
    color: {text};
    border: 1px solid {accent};
    padding: 4px 6px;
}}
"""


def build_qpalette(t: dict[str, Any]):
    from PyQt6.QtGui import QColor, QPalette

    bg_deep = str(t.get("bg_deep") or t.get("bg", "#0F172A"))
    bg_panel = str(t.get("bg_panel") or t.get("surface", "#162033"))
    surface = str(t.get("surface", "#162033"))
    surface_alt = str(t.get("surface_alt", surface))
    text = str(t.get("text") or t.get("fg", "#F1F5F9"))
    muted = str(t.get("muted", "#94A3B8"))
    accent = str(t.get("accent", "#38BDF8"))
    accent_fg = str(t.get("accent_fg") or t.get("sel_text", "#090B10"))
    danger = str(t.get("danger", "#FB7185"))

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(bg_deep))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(text))
    pal.setColor(QPalette.ColorRole.Base, QColor(bg_deep))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(bg_panel))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(surface_alt))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(text))
    pal.setColor(QPalette.ColorRole.Text, QColor(text))
    pal.setColor(QPalette.ColorRole.Button, QColor(surface))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(text))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(accent))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(accent_fg))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(muted))
    pal.setColor(QPalette.ColorRole.BrightText, QColor(danger))
    pal.setColor(QPalette.ColorRole.Link, QColor(accent))
    return pal


def repolish_tree(root, *, clear_inline: bool = False) -> int:
    """Executa unpolish/polish O(N) em toda a subárvore de widgets."""
    from PyQt6.QtWidgets import QWidget

    widgets = [root, *root.findChildren(QWidget)]
    cleared = 0
    for w in widgets:
        if clear_inline and w.styleSheet() and not bool(w.property("skinLock")):
            w.setStyleSheet("")
            cleared += 1
        st = w.style()
        if st is not None:
            st.unpolish(w)
            st.polish(w)
        w.update()
    return cleared


def apply_skin_to_app(app, root, skin_id: str, *, clear_inline: bool = False) -> dict[str, Any]:
    tokens = resolve_skin(skin_id)
    if app.style() is None or app.style().objectName().lower() != "fusion":
        app.setStyle("Fusion")
    app.setPalette(build_qpalette(tokens))
    app.setStyleSheet(build_global_qss(tokens))
    cleared = 0
    if root is not None:
        cleared = repolish_tree(root, clear_inline=clear_inline)
        for w in [root, *root.findChildren(object)]:
            fn = getattr(w, "apply_skin_tokens", None)
            if callable(fn):
                try:
                    fn(tokens)
                except TypeError:
                    fn(tokens, skin_id)
    tokens["cleared_inline_overrides"] = cleared
    return tokens


def main() -> int:
    parser = argparse.ArgumentParser(description="Motor de Skins OKLCH/APCA/DTCG para PyQt6")
    parser.add_argument("--audit", action="store_true", help="Executa auditoria APCA, WCAG e delta_E_OK")
    parser.add_argument("--export-dtcg", type=Path, default=None, help="Diretório destino para JSONs DTCG 2025.10")
    args = parser.parse_args()

    failed = False
    for sid in BUILTIN_SKINS:
        r = audit_skin(sid)
        status = "PASS" if r["pass_gate"] else "FAIL"
        if not r["pass_gate"]:
            failed = True
        print(
            f"[{status}] {r['id']:16s} | {r['polarity']:5s} | bg={r['bg_panel']} | acc={r['accent']} | "
            f"Lc={r['apca_body_lc']:>6} | muted={r['apca_muted_lc']:>6} | btn={r['apca_accent_btn_lc']:>6} | "
            f"WCAG={r['wcag_body']:>5}:1 | acc/bg={r['wcag_acc_bg']:>4}:1"
        )
    pairs = pairwise_delta_e()
    min_bg = min(pairs, key=lambda x: x[2])
    min_acc = min(pairs, key=lambda x: x[3])
    print(f"[DIST] menor ΔE_OK bg={min_bg[2]} ({min_bg[0]} vs {min_bg[1]}) | menor ΔE_OK acc={min_acc[3]} ({min_acc[0]} vs {min_acc[1]})")

    if args.export_dtcg is not None:
        for sid in BUILTIN_SKINS:
            p = export_dtcg_tokens(sid, args.export_dtcg / f"{sid}.tokens.json")
            print(f"[DTCG] {p}")
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
