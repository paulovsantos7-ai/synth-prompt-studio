"""Motor Generativo Multi-Engine (Flow Fields, Superformula, Cyber Lattice, Radar, Phyllotaxis, Bloom) + Gamificação + Adaptive Governor."""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

# ============================================================================
# LUT TRIGONOMÉTRICA (1024 entradas) — acelera Flow Fields em Python puro
# ============================================================================
_LUT_SIZE = 1024
_LUT_MASK = _LUT_SIZE - 1
_LUT_SCALE = _LUT_SIZE / (2.0 * math.pi)
_SIN_LUT = [math.sin((i / _LUT_SIZE) * 2.0 * math.pi) for i in range(_LUT_SIZE)]
_COS_LUT = [math.cos((i / _LUT_SIZE) * 2.0 * math.pi) for i in range(_LUT_SIZE)]


def fast_sin(rad: float) -> float:
    return _SIN_LUT[int(rad * _LUT_SCALE) & _LUT_MASK]


def fast_cos(rad: float) -> float:
    return _COS_LUT[int(rad * _LUT_SCALE) & _LUT_MASK]


# ============================================================================
# CATÁLOGO DE MOTORES, PALETAS, RARIDADES E 12 COMBOS DESBLOQUEÁVEIS
# ============================================================================
ENGINE_CATALOG: tuple[tuple[str, str], ...] = (
    ("auto", "🎲 Auto (Genoma)"),
    ("flow_field", "🌊 Flow Field (Curl)"),
    ("superformula", "💎 Superformula"),
    ("cyber_lattice", "🔷 Cyber Lattice"),
    ("redteam_radar", "🎯 Red-Team Radar"),
    ("phyllotaxis", "🌻 Phyllotaxis Spiral"),
    ("attractor_bloom", "⚛️ Harmonic Bloom"),
)

PALETTES: dict[str, tuple[str, str, str, str, str]] = {
    # (primary, secondary, accent, bg_inner, bg_outer)
    "emerald_cyber": ("#10B981", "#38BDF8", "#A7F3D0", "#081C24", "#050911"),
    "crimson_ops": ("#F43F5E", "#F59E0B", "#FECDD3", "#230B14", "#09080E"),
    "violet_prism": ("#A855F7", "#22D3EE", "#F472B6", "#1A0D2E", "#070812"),
    "solar_forge": ("#F59E0B", "#EF4444", "#FDE68A", "#221509", "#0B090C"),
    "arctic_grid": ("#38BDF8", "#818CF8", "#E0F2FE", "#0A192F", "#050B16"),
    "bio_neon": ("#22C55E", "#EAB308", "#86EFAC", "#092014", "#060B0A"),
    "magenta_singularity": ("#EC4899", "#06B6D4", "#FACC15", "#240B24", "#070712"),
    "cobalt_synth": ("#3B82F6", "#14B8A6", "#93C5FD", "#0B162C", "#060A14"),
    "obsidian_gold": ("#FBBF24", "#38BDF8", "#FEF08A", "#1C180B", "#08090D"),
    "stealth_ice": ("#94A3B8", "#38BDF8", "#F8FAFC", "#111827", "#070B12"),
}

RARITY_TIERS: tuple[tuple[int, str, str], ...] = (
    (92, "SINGULARITY", "#F472B6"),
    (80, "MYTHIC", "#FBBF24"),
    (66, "EPIC", "#A855F7"),
    (50, "RARE", "#38BDF8"),
    (34, "UNCOMMON", "#10B981"),
    (0, "COMMON", "#94A3B8"),
)

TOTAL_COMBOS = 12
GRIMOIRE_PATH = Path.home() / ".config" / "synth-prompt" / "grimoire.json"


@dataclass(frozen=True)
class GenomeProfile:
    engine_id: str
    engine_label: str
    palette_id: str
    palette: tuple[str, str, str, str, str]
    dna_code: str
    seed_int: int
    rarity: str
    rarity_color: str
    power_score: int
    combos: tuple[str, ...]
    archetype_title: str


def _load_grimoire() -> set[str]:
    try:
        if GRIMOIRE_PATH.exists():
            data = json.loads(GRIMOIRE_PATH.read_text(encoding="utf-8"))
            items = data.get("unlocked", [])
            if isinstance(items, list):
                return {str(x) for x in items}
    except Exception:
        pass
    return set()


def _save_grimoire(unlocked: set[str]) -> None:
    try:
        GRIMOIRE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {"unlocked": sorted(unlocked), "total": TOTAL_COMBOS}
        GRIMOIRE_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def evaluate_prompt_genome(
    *,
    prompt_text: str,
    mode: str,
    knobs: dict[str, int],
    category: str = "",
    list_mode: str = "",
    stack_badge: str = "",
    has_image: bool = False,
    list_counts: tuple[int, int, int] = (0, 0, 0),
    engine_override: str = "auto",
) -> GenomeProfile:
    """Algoritmo determinístico que transforma escolhas em DNA visual único, raridade e combos."""
    rigor = knobs.get("rigor", 75)
    listas = knobs.get("listas", 90)
    dens = knobs.get("densidade", 50)
    crit = knobs.get("critica", 65)
    prag = knobs.get("pragmatismo", 85)
    criat = knobs.get("criatividade", 45)
    seg = knobs.get("seguranca", 70)
    prof = knobs.get("profundidade", 75)

    sig_src = f"{mode}|{category}|{list_mode}|{stack_badge}|{has_image}|{sorted(knobs.items())}|{prompt_text[:480]}"
    digest = hashlib.sha256(sig_src.encode("utf-8", errors="ignore")).digest()
    seed_int = int.from_bytes(digest[:4], "big")
    dna_code = digest[:4].hex().upper()

    # --- 1. Detecção dos 12 Combos / Sinergias ---
    combos: list[str] = []
    if rigor >= 85 and prag >= 85 and dens <= 45:
        combos.append("⚡ Arquiteto Cirúrgico")
    if crit >= 80 and seg >= 80:
        combos.append("🛡️ Demolidor STRIDE")
    if listas >= 90 and sum(list_counts) >= 4:
        combos.append("📋 Mestre das Listas")
    if criat >= 75 and prof >= 85:
        combos.append("🌌 Oráculo de Fronteira")
    if criat >= 70 and ("design" in prompt_text.lower() or "ux" in category.lower() or "design" in category.lower()):
        combos.append("🎨 Alquimista UX")
    if mode == "lazy_boy" and prag >= 85 and dens <= 35:
        combos.append("🚀 Velocista 80/20")
    if mode == "ultra_paranoid" and rigor >= 90 and seg >= 90:
        combos.append("🔒 Bastião Zero-Trust")
    if stack_badge and prag >= 75:
        combos.append("💻 Engenheiro Full-Stack")
    if has_image:
        combos.append("👁️ Visão Multimodal")
    if criat >= 80 and crit >= 75:
        combos.append("🔥 Sintetizador Caótico")
    if dens <= 30 and listas >= 85 and rigor >= 75:
        combos.append("🧘 Minimalista Zen")
    if (
        len(combos) >= 3
        and (rigor + listas + prof + prag) >= 330
    ):
        combos.append("✨ Singularidade Total")

    # --- 2. Cálculo de Potência & Raridade (premia sinergia + riqueza real) ---
    words = len(prompt_text.split())
    richness = min(22, words // 18)
    list_bonus = min(14, sum(list_counts) * 3)
    knob_spread = max(knobs.values(), default=50) - min(knobs.values(), default=50)
    balance_bonus = 12 if 15 <= knob_spread <= 75 else 6
    combo_bonus = min(38, len(combos) * 12)
    extra_bonus = (6 if stack_badge else 0) + (6 if has_image else 0) + (8 if mode == "ultra_paranoid" else 4)
    power_score = max(10, min(100, 12 + richness + list_bonus + balance_bonus + combo_bonus + extra_bonus))

    rarity, rarity_color = "COMMON", "#94A3B8"
    for threshold, r_name, r_col in RARITY_TIERS:
        if power_score >= threshold:
            rarity, rarity_color = r_name, r_col
            break

    # --- 3. Seleção Automática de Motor Visual baseada nas escolhas ---
    if engine_override != "auto" and any(e[0] == engine_override for e in ENGINE_CATALOG):
        engine_id = engine_override
    else:
        scores = {
            "flow_field": criat * 1.15 + prof * 0.65 + (18 if "Alquimista UX" in " ".join(combos) else 0),
            "redteam_radar": crit * 1.15 + seg * 1.10 + (28 if mode == "ultra_paranoid" else 0),
            "cyber_lattice": prag * 1.15 + rigor * 0.70 + (26 if stack_badge else 0),
            "phyllotaxis": listas * 1.10 + sum(list_counts) * 4.5 + (14 if "Lista" in list_mode else 0),
            "superformula": (criat + rigor + prof) * 0.58 + (24 if rarity in ("EPIC", "MYTHIC", "SINGULARITY") else 0),
            "attractor_bloom": (rigor + dens + crit) * 0.55 + (seed_int % 22),
        }
        engine_id = max(scores, key=scores.get)  # type: ignore[arg-type]

    engine_label = dict(ENGINE_CATALOG).get(engine_id, "🌊 Flow Field")

    # --- 4. Paleta reativa ao modo, raridade e DNA ---
    if rarity == "SINGULARITY":
        palette_id = "magenta_singularity"
    elif mode == "ultra_paranoid":
        palette_id = "crimson_ops" if seg >= 80 else "solar_forge"
    elif engine_id == "flow_field":
        palette_id = ("violet_prism", "emerald_cyber", "cobalt_synth")[seed_int % 3]
    elif engine_id == "cyber_lattice":
        palette_id = ("arctic_grid", "cobalt_synth", "emerald_cyber")[seed_int % 3]
    elif engine_id == "phyllotaxis":
        palette_id = ("bio_neon", "obsidian_gold", "emerald_cyber")[seed_int % 3]
    elif engine_id == "superformula":
        palette_id = ("violet_prism", "magenta_singularity", "obsidian_gold")[seed_int % 3]
    else:
        keys = list(PALETTES.keys())
        palette_id = keys[seed_int % len(keys)]

    archetype_title = combos[0] if combos else f"{engine_label} · {rarity}"

    return GenomeProfile(
        engine_id=engine_id,
        engine_label=engine_label,
        palette_id=palette_id,
        palette=PALETTES[palette_id],
        dna_code=dna_code,
        seed_int=seed_int,
        rarity=rarity,
        rarity_color=rarity_color,
        power_score=power_score,
        combos=tuple(combos),
        archetype_title=archetype_title,
    )


class GamifiedVisualCanvas(QWidget):
    """Canvas Generativo de Alta Performance (6 motores, Flow Field em buffer offscreen, Grimório e Adaptive Governor)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(340)

        self._phase: float = 0.0
        self._cleared: bool = False
        self._mode: str = "lazy_boy"
        self._engine_override: str = "auto"
        self._target_ms: int = 33  # 30 FPS fluido por padrão

        self._word_count: int = 0
        self._char_count: int = 0
        self._headline: str = "Pronto para copiar"
        self._pills: list[str] = []
        self._knobs: dict[str, int] = {
            "rigor": 75,
            "listas": 90,
            "densidade": 50,
            "critica": 65,
            "pragmatismo": 85,
            "criatividade": 45,
            "seguranca": 70,
            "profundidade": 75,
        }
        self._genome: GenomeProfile = evaluate_prompt_genome(
            prompt_text="", mode="lazy_boy", knobs=self._knobs
        )

        # Gamificação persistente (Grimório)
        self._grimoire: set[str] = _load_grimoire()
        self._new_unlock_banner: str = ""
        self._unlock_flash: float = 0.0
        self._copy_flash: float = 0.0

        # Buffer offscreen para Flow Field com rastro persistente
        self._trail_buf: QPixmap | None = None
        self._particles: list[list[float]] = []  # [x, y, life, hue_idx, speed]
        self._last_engine_drawn: str = ""

        # Adaptive Frame-Budget Governor
        self._quality: float = 1.0
        self._ewma_render_ms: float = 3.0
        self._frame_count: int = 0
        self._fps_ts: float = time.perf_counter()
        self._live_fps: int = 0

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(self._target_ms)

    def grimoire_progress(self) -> tuple[int, int]:
        return len(self._grimoire), TOTAL_COMBOS

    def set_engine_override(self, engine_id: str) -> None:
        self._engine_override = engine_id
        self._clear_trail_buffer()
        self.update()

    def set_animation_ms(self, ms: int) -> None:
        self._target_ms = max(0, int(ms))
        if self._target_ms <= 0:
            self._anim_timer.stop()
            self._live_fps = 0
        elif self.isVisible():
            self._anim_timer.start(max(16, self._target_ms))
        self.update()

    def trigger_copy_flash(self) -> None:
        self._copy_flash = 1.0
        self.update()
        if not self._anim_timer.isActive():
            QTimer.singleShot(380, self._clear_copy_flash)

    def _clear_copy_flash(self) -> None:
        self._copy_flash = 0.0
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._target_ms > 0 and not self._anim_timer.isActive():
            self._anim_timer.start(max(16, self._target_ms))

    def hideEvent(self, event) -> None:
        # 0% CPU quando o usuário está em outra aba ou minimizou a janela
        self._anim_timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._trail_buf = None
        self._particles.clear()

    def _clear_trail_buffer(self) -> None:
        self._trail_buf = None
        self._particles.clear()

    def update_state(
        self,
        *,
        prompt_text: str,
        mode: str,
        cleared: bool,
        headline: str,
        pills: list[str],
        knobs: dict[str, int] | None = None,
        category: str = "",
        list_mode: str = "",
        stack_badge: str = "",
        has_image: bool = False,
        list_counts: tuple[int, int, int] = (0, 0, 0),
    ) -> GenomeProfile:
        self._mode = mode
        self._cleared = cleared or (not prompt_text.strip())
        self._char_count = len(prompt_text)
        self._word_count = len(prompt_text.split()) if prompt_text.strip() else 0
        self._headline = headline
        self._pills = pills[:6]
        if knobs:
            self._knobs = dict(knobs)

        prev_engine = self._genome.engine_id
        self._genome = evaluate_prompt_genome(
            prompt_text=prompt_text,
            mode=mode,
            knobs=self._knobs,
            category=category,
            list_mode=list_mode,
            stack_badge=stack_badge,
            has_image=has_image,
            list_counts=list_counts,
            engine_override=self._engine_override,
        )

        # Desbloqueio de novos combos no Grimório
        if not self._cleared:
            newly = [c for c in self._genome.combos if c not in self._grimoire]
            if newly:
                self._grimoire.update(newly)
                _save_grimoire(self._grimoire)
                self._new_unlock_banner = f"🏆 COMBO DESBLOQUEADO: {newly[0]}"
                self._unlock_flash = 1.0

        if prev_engine != self._genome.engine_id or self._cleared:
            self._clear_trail_buffer()

        self.update()
        return self._genome

    def _tick(self) -> None:
        self._phase += 0.028
        if self._copy_flash > 0.0:
            self._copy_flash = max(0.0, self._copy_flash - 0.08)
        if self._unlock_flash > 0.0:
            self._unlock_flash = max(0.0, self._unlock_flash - 0.025)
            if self._unlock_flash == 0.0:
                self._new_unlock_banner = ""
        self.update()

    # ------------------------------------------------------------------
    # MOTORES GENERATIVOS (todos otimizados para < 5ms/frame)
    # ------------------------------------------------------------------
    def _ensure_flow_particles(self, w: int, h: int, target_n: int) -> None:
        if len(self._particles) == target_n:
            return
        seed = self._genome.seed_int or 1337
        rng = seed
        self._particles = []
        for i in range(target_n):
            rng = (1103515245 * rng + 12345) & 0x7FFFFFFF
            px = (rng % max(10, w - 20)) + 10.0
            rng = (1103515245 * rng + 12345) & 0x7FFFFFFF
            py = (rng % max(10, h - 140)) + 44.0
            life = 25.0 + (i % 75)
            spd = 1.4 + ((i * 7) % 10) * 0.18
            self._particles.append([px, py, life, float(i % 3), spd])

    def _paint_flow_field(self, p: QPainter, w: int, h: int, c1: QColor, c2: QColor, c3: QColor, bg_out: QColor) -> None:
        if self._trail_buf is None or self._trail_buf.width() != w or self._trail_buf.height() != h:
            self._trail_buf = QPixmap(w, h)
            self._trail_buf.fill(bg_out)
            self._particles.clear()

        target_n = int(max(70, min(260, (120 + self._genome.power_score * 1.4) * self._quality)))
        self._ensure_flow_particles(w, h, target_n)

        rigor = self._knobs.get("rigor", 75) / 100.0
        criat = self._knobs.get("criatividade", 45) / 100.0
        crit = self._knobs.get("critica", 65) / 100.0
        freq = 0.0045 + criat * 0.0065
        swirl = 1.6 + rigor * 2.2
        t = self._phase * (0.65 + crit * 0.65)
        seed_off = (self._genome.seed_int % 360) * 0.01745

        bp = QPainter(self._trail_buf)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Rastro suave persistente
        fade = QColor(bg_out)
        fade.setAlpha(18)
        bp.fillRect(0, 0, w, h, fade)

        pens = (
            QPen(QColor(c1.red(), c1.green(), c1.blue(), 190), 1.8),
            QPen(QColor(c2.red(), c2.green(), c2.blue(), 170), 1.5),
            QPen(QColor(c3.red(), c3.green(), c3.blue(), 130), 1.2),
        )

        # Quando 0Hz (estático), dá múltiplos passos de aquecimento para o desenho ficar rico na hora
        substeps = 10 if self._target_ms <= 0 else 1
        max_y = max(120.0, h - 125.0)
        for _ in range(substeps):
            for pt in self._particles:
                x, y, life, ci, spd = pt
                ang = (
                    fast_sin(x * freq + t + seed_off) * swirl
                    + fast_cos(y * freq - t * 0.8) * swirl
                    + fast_sin((x + y) * freq * 0.6 + seed_off) * 1.3
                )
                nx = x + fast_cos(ang) * spd * 1.45
                ny = y + fast_sin(ang) * spd * 1.45

                bp.setPen(pens[int(ci)])
                bp.drawLine(QPointF(x, y), QPointF(nx, ny))

                life -= 1.0
                if life <= 0.0 or nx < 8 or nx > w - 8 or ny < 42 or ny > max_y:
                    # Re-spawn determinístico perto do centro/anéis
                    ang_r = (self._phase * 3.1 + x * 0.07 + y * 0.05)
                    rad_r = (min(w, h) * 0.36) * (0.2 + 0.8 * abs(fast_sin(ang_r * 1.7)))
                    pt[0] = (w * 0.5) + fast_cos(ang_r) * rad_r
                    pt[1] = (h * 0.39) + fast_sin(ang_r) * rad_r * 0.72
                    pt[2] = 45.0 + (int(x + y) % 65)
                else:
                    pt[0], pt[1], pt[2] = nx, ny, life
        bp.end()
        p.drawPixmap(0, 0, self._trail_buf)

    def _paint_superformula(self, p: QPainter, cx: float, cy: float, max_r: float, c1: QColor, c2: QColor, c3: QColor) -> None:
        m = 3 + (self._knobs.get("listas", 90) // 14)
        n1 = 0.45 + (self._knobs.get("rigor", 75) / 100.0) * 1.9
        n2 = 0.6 + (self._knobs.get("criatividade", 45) / 100.0) * 2.4
        n3 = 0.6 + (self._knobs.get("critica", 65) / 100.0) * 2.2
        steps = int(180 * max(0.55, self._quality))

        for layer, (col, scale, lw, alpha) in enumerate(
            ((c1, 1.0, 2.4, 210), (c2, 0.78, 1.8, 165), (c3, 0.56, 1.3, 125), (c1, 0.35, 1.0, 95))
        ):
            path = QPainterPath()
            rot = self._phase * (0.45 if layer % 2 == 0 else -0.35) + layer * 0.5
            for i in range(steps + 1):
                theta = (i / steps) * (2.0 * math.pi)
                t1 = abs(fast_cos(m * theta * 0.25)) ** n2
                t2 = abs(fast_sin(m * theta * 0.25)) ** n3
                denom = (t1 + t2) ** (1.0 / max(0.25, n1))
                r = (max_r * scale * 0.85) / max(0.35, denom)
                r = min(max_r * 1.08, r)
                x = cx + fast_cos(theta + rot) * r
                y = cy + fast_sin(theta + rot) * r
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            col_l = QColor(col)
            col_l.setAlpha(alpha)
            p.setPen(QPen(col_l, lw))
            p.drawPath(path)

    def _paint_cyber_lattice(self, p: QPainter, w: float, h: float, cx: float, cy: float, max_r: float, c1: QColor, c2: QColor, c3: QColor) -> None:
        step = max(38.0, 56.0 / max(0.65, self._quality))
        dy = step * 0.866
        cols = int(w / step) + 2
        rows = int((h - 110) / dy) + 1
        wave_speed = self._phase * 2.2

        for r_idx in range(rows):
            y = 46.0 + r_idx * dy
            x_off = (step * 0.5) if (r_idx % 2 == 1) else 0.0
            for c_idx in range(cols):
                x = c_idx * step + x_off
                dist = math.hypot(x - cx, y - cy)
                if dist > max_r * 2.35:
                    continue
                pulse = 0.5 + 0.5 * fast_sin(dist * 0.032 - wave_speed)
                alpha = int(28 + 165 * (pulse ** 2) * max(0.15, 1.0 - dist / (max_r * 2.4)))
                col = c1 if pulse > 0.55 else c2
                col_n = QColor(col.red(), col.green(), col.blue(), min(230, alpha))

                # Aresta horizontal e diagonal para sensação de circuito
                if c_idx + 1 < cols:
                    p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), alpha // 2), 1.0))
                    p.drawLine(QPointF(x, y), QPointF(x + step, y))
                if pulse > 0.65:
                    p.setBrush(col_n)
                    p.setPen(Qt.PenStyle.NoPen)
                    rad = 2.0 + pulse * 3.2
                    p.drawEllipse(QPointF(x, y), rad, rad)
                elif pulse > 0.42:
                    p.setBrush(QColor(c3.red(), c3.green(), c3.blue(), alpha // 2))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawEllipse(QPointF(x, y), 1.6, 1.6)

    def _paint_redteam_radar(self, p: QPainter, cx: float, cy: float, max_r: float, c1: QColor, c2: QColor, c3: QColor) -> None:
        # Anéis de interferência tática
        for i in range(1, 6):
            r = max_r * (i / 5.0)
            pulse_r = r + fast_sin(self._phase * 2.0 - i * 0.8) * 4.0
            c = QColor(c1.red(), c1.green(), c1.blue(), 45 + i * 22)
            p.setPen(QPen(c, 1.3, Qt.PenStyle.DashLine if i % 2 == 0 else Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), pulse_r, pulse_r)

        # Varredura de radar
        sweep = self._phase * 1.4
        for trail in range(14):
            a = sweep - trail * 0.055
            alpha = int(170 * (1.0 - trail / 14.0))
            p.setPen(QPen(QColor(c1.red(), c1.green(), c1.blue(), alpha), 2.2 if trail == 0 else 1.2))
            p.drawLine(QPointF(cx, cy), QPointF(cx + fast_cos(a) * max_r, cy + fast_sin(a) * max_r))

        # Vetores de travamento (8 Knobs como alvos)
        for idx, (k_name, k_val) in enumerate(self._knobs.items()):
            ang = (idx / 8.0) * 2.0 * math.pi + (self._genome.seed_int % 10) * 0.1
            r = max_r * (0.28 + 0.68 * (k_val / 100.0))
            tx = cx + fast_cos(ang) * r
            ty = cy + fast_sin(ang) * r
            col = c2 if k_val >= 80 else c3
            p.setPen(QPen(col, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(tx - 6, ty - 6, 12, 12))
            p.setBrush(col)
            p.drawEllipse(QPointF(tx, ty), 2.5, 2.5)

    def _paint_phyllotaxis(self, p: QPainter, cx: float, cy: float, max_r: float, c1: QColor, c2: QColor, c3: QColor) -> None:
        golden = 2.399963229728653  # 137.5077 deg em radianos
        count = int(max(85, min(210, (110 + self._knobs.get("listas", 90)) * self._quality)))
        scale = max_r / math.sqrt(count)

        prev_pts: list[tuple[float, float]] = []
        for i in range(1, count + 1):
            wave = 1.0 + 0.08 * fast_sin(self._phase * 1.8 - i * 0.12)
            r = scale * math.sqrt(i) * wave
            theta = i * golden + self._phase * 0.15
            x = cx + fast_cos(theta) * r
            y = cy + fast_sin(theta) * r
            prev_pts.append((x, y))

            ratio = i / count
            col = c1 if ratio < 0.45 else (c2 if ratio < 0.8 else c3)
            dot_c = QColor(col.red(), col.green(), col.blue(), int(90 + 155 * (1.0 - ratio * 0.35)))
            p.setBrush(dot_c)
            p.setPen(Qt.PenStyle.NoPen)
            rad = 2.2 + (1.0 - ratio * 0.4) * 2.8
            p.drawEllipse(QPointF(x, y), rad, rad)

            # Conexões Fibonacci (salto de 13) para evocar listas hierárquicas
            if i > 13 and i % 2 == 0:
                px, py = prev_pts[i - 14]
                p.setPen(QPen(QColor(c2.red(), c2.green(), c2.blue(), 42), 1.0))
                p.drawLine(QPointF(px, py), QPointF(x, y))

    def _paint_attractor_bloom(self, p: QPainter, cx: float, cy: float, max_r: float, c1: QColor, c2: QColor, c3: QColor) -> None:
        rigor = self._knobs.get("rigor", 75) / 100.0
        listas = self._knobs.get("listas", 90) / 100.0
        crit = self._knobs.get("critica", 65) / 100.0
        criat = self._knobs.get("criatividade", 45) / 100.0
        petals = 3 + int(round(listas * 5))
        freq_b = 2 + int(round(rigor * 4)) + (self._genome.seed_int % 3)
        amp = max_r * (0.58 + 0.30 * crit)
        drift = self._phase + ((self._genome.seed_int % 360) * 0.01745)
        steps = int(200 * max(0.55, self._quality))

        for layer, (alpha, lw, col) in enumerate(((195, 2.2, c1), (145, 1.6, c2), (90, 1.2, c3))):
            path = QPainterPath()
            l_shift = drift + layer * 0.42
            l_scale = 1.0 - layer * 0.14
            for i in range(steps + 1):
                t = (i / steps) * (2.0 * math.pi)
                mod = 0.72 + 0.28 * fast_cos(petals * t + l_shift)
                x = cx + fast_cos(t + l_shift * 0.25) * amp * mod * l_scale
                y = cy + fast_sin(t * (1.0 + criat * 0.18) + l_shift * 0.2) * amp * mod * l_scale
                x += fast_sin(freq_b * t - l_shift) * (max_r * 0.11 * crit)
                y += fast_cos(freq_b * t + l_shift) * (max_r * 0.11 * criat)
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            c_l = QColor(col)
            c_l.setAlpha(alpha)
            p.setPen(QPen(c_l, lw))
            p.drawPath(path)

    def paintEvent(self, _event) -> None:
        t0 = time.perf_counter()
        w_i, h_i = self.width(), self.height()
        if w_i < 40 or h_i < 40:
            return
        w, h = float(w_i), float(h_i)
        cx, cy = w * 0.5, h * 0.40
        max_r = min(w, h - 115.0) * 0.38

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)
        p.setClipPath(clip)

        if self._cleared:
            c1, c2, c3 = QColor("#64748B"), QColor("#475569"), QColor("#94A3B8")
            bg_in, bg_out = QColor("#111827"), QColor("#080C15")
        else:
            p1, p2, p3, bi, bo = self._genome.palette
            c1, c2, c3, bg_in, bg_out = QColor(p1), QColor(p2), QColor(p3), QColor(bi), QColor(bo)

        # Fundo base ou Flow Field em buffer offscreen
        if self._cleared:
            grad = QRadialGradient(cx, cy, max(w, h) * 0.65)
            grad.setColorAt(0.0, bg_in)
            grad.setColorAt(1.0, bg_out)
            p.fillRect(self.rect(), grad)
            p.setPen(QPen(QColor(148, 163, 184, 85), 1.6, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(cx, cy), max_r * 0.58, max_r * 0.58)
        elif self._genome.engine_id == "flow_field":
            self._paint_flow_field(p, w_i, h_i, c1, c2, c3, bg_out)
        else:
            grad = QRadialGradient(cx, cy, max(w, h) * 0.65)
            grad.setColorAt(0.0, bg_in)
            grad.setColorAt(1.0, bg_out)
            p.fillRect(self.rect(), grad)

            # Grade polar discreta
            p.setPen(QPen(QColor(148, 163, 184, 24), 1.0))
            for mult in (0.45, 0.82):
                p.drawEllipse(QPointF(cx, cy), max_r * mult, max_r * mult)

            eng = self._genome.engine_id
            if eng == "superformula":
                self._paint_superformula(p, cx, cy, max_r, c1, c2, c3)
            elif eng == "cyber_lattice":
                self._paint_cyber_lattice(p, w, h, cx, cy, max_r, c1, c2, c3)
            elif eng == "redteam_radar":
                self._paint_redteam_radar(p, cx, cy, max_r, c1, c2, c3)
            elif eng == "phyllotaxis":
                self._paint_phyllotaxis(p, cx, cy, max_r, c1, c2, c3)
            else:
                self._paint_attractor_bloom(p, cx, cy, max_r, c1, c2, c3)

        # Aura de raridade (EPIC / MYTHIC / SINGULARITY)
        if not self._cleared and self._genome.rarity in ("EPIC", "MYTHIC", "SINGULARITY"):
            rc = QColor(self._genome.rarity_color)
            rc.setAlpha(60 + int(35 * abs(fast_sin(self._phase * 1.5))))
            p.setPen(QPen(rc, 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), max_r * 1.04, max_r * 1.04)

        # Flash de cópia ou desbloqueio de combo
        if self._copy_flash > 0.0:
            fc = QColor(c1)
            fc.setAlpha(int(75 * self._copy_flash))
            p.fillRect(self.rect(), fc)

        # --- HUD SUPERIOR DE ALTO CONTRASTE ---
        p.setBrush(QColor(8, 12, 22, 222))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(2, 2, w - 4, 42))

        f_hud = QFont("DejaVu Sans", 10)
        f_hud.setBold(True)
        p.setFont(f_hud)

        if self._cleared:
            p.setPen(QColor("#94A3B8"))
            p.drawText(QRectF(16, 10, w * 0.55, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "● PALCO LIMPO")
        else:
            r_col = QColor(self._genome.rarity_color)
            p.setPen(r_col)
            left_hud = (
                f"◈ {self._genome.rarity} ({self._genome.power_score} PWR)  ·  "
                f"{self._genome.engine_label}  ·  DNA #{self._genome.dna_code}"
            )
            p.drawText(QRectF(16, 10, w * 0.64, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, left_hud)

        est_tokens = int(self._word_count * 1.32) if self._word_count else 0
        fps_str = f"{self._live_fps} FPS" if self._target_ms > 0 else "0 Hz"
        g_done, g_tot = self.grimoire_progress()
        right_hud = (
            f"🏆 {g_done}/{g_tot}  ·  {self._word_count} pal. (~{est_tokens} tok)  ·  {fps_str}"
            if not self._cleared
            else f"🏆 Grimório {g_done}/{g_tot}  ·  {fps_str}"
        )
        p.setPen(QColor("#E2E8F0"))
        p.drawText(QRectF(w * 0.52, 10, w * 0.48 - 16, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, right_hud)

        # Banner de combo recém-desbloqueado
        if self._unlock_flash > 0.0 and self._new_unlock_banner:
            alpha_b = int(min(240, 255 * self._unlock_flash * 1.6))
            p.setBrush(QColor(245, 158, 11, alpha_b))
            p.setPen(Qt.PenStyle.NoPen)
            bw = min(460.0, w - 40.0)
            p.drawRoundedRect(QRectF(cx - bw * 0.5, 52, bw, 32), 8, 8)
            p.setPen(QColor("#0F172A"))
            p.setFont(f_hud)
            p.drawText(QRectF(cx - bw * 0.5, 52, bw, 32), Qt.AlignmentFlag.AlignCenter, self._new_unlock_banner)

        # --- CARTÃO INFERIOR TRANSLÚCIDO (LEITURA LIMPA) ---
        card_h = 114.0
        card_rect = QRectF(16, h - card_h - 12, w - 32, card_h)
        p.setBrush(QColor(10, 15, 28, 234))
        border_col = QColor(self._genome.rarity_color if not self._cleared else "#475569")
        border_col.setAlpha(175)
        p.setPen(QPen(border_col, 1.5))
        p.drawRoundedRect(card_rect, 10, 10)

        f_title = QFont("DejaVu Sans", 14)
        f_title.setBold(True)
        p.setFont(f_title)
        p.setPen(QColor("#FFFFFF"))
        title_txt = (
            "Palco limpo — selecione um eixo, knob ou microseed"
            if self._cleared
            else self._headline
        )
        p.drawText(QRectF(28, h - card_h - 4, w - 56, 32), Qt.AlignmentFlag.AlignCenter, title_txt)

        # Linha 2 do cartão: Combos ativos (se houver) ou Pílulas de contexto
        f_sub = QFont("DejaVu Sans", 10)
        f_sub.setBold(True)
        p.setFont(f_sub)
        if not self._cleared:
            if self._genome.combos:
                p.setPen(QColor(self._genome.rarity_color))
                p.drawText(
                    QRectF(28, h - card_h + 32, w - 56, 26),
                    Qt.AlignmentFlag.AlignCenter,
                    "   ✦   ".join(self._genome.combos[:4]),
                )
            elif self._pills:
                p.setPen(QColor("#CBD5E1"))
                p.drawText(
                    QRectF(28, h - card_h + 32, w - 56, 26),
                    Qt.AlignmentFlag.AlignCenter,
                    "   •   ".join(self._pills[:4]),
                )

        f_hint = QFont("DejaVu Sans", 9)
        p.setFont(f_hint)
        p.setPen(QColor("#CBD5E1"))
        hint_txt = (
            "Gire os Knobs ou combine listas/stack para desbloquear arquétipos e efeitos generativos."
            if self._cleared
            else f"Arquétipo: {self._genome.archetype_title}  ·  Clique em COPIAR PROMPT (Ctrl+Enter) ou veja Cartão Limpo."
        )
        p.drawText(QRectF(28, h - 42, w - 56, 24), Qt.AlignmentFlag.AlignCenter, hint_txt)

        # Moldura externa
        outer_pen = QColor(self._genome.rarity_color if not self._cleared else "#334155")
        outer_pen.setAlpha(135)
        p.setPen(QPen(outer_pen, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)
        p.end()

        # --- ADAPTIVE FRAME-BUDGET GOVERNOR ---
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self._ewma_render_ms = self._ewma_render_ms * 0.85 + dt_ms * 0.15
        if self._ewma_render_ms > 14.5 and self._quality > 0.40:
            self._quality = max(0.40, self._quality - 0.08)
        elif self._ewma_render_ms < 6.0 and self._quality < 1.0:
            self._quality = min(1.0, self._quality + 0.03)

        self._frame_count += 1
        now = time.perf_counter()
        if now - self._fps_ts >= 0.75:
            self._live_fps = int(round(self._frame_count / (now - self._fps_ts)))
            self._frame_count = 0
            self._fps_ts = now
