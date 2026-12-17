import json
import re
import sqlite3
from pathlib import Path

import pytest

from synth_prompt.core.audit_store import (
    export_library_json,
    open_db,
    search_fts,
    sync_library_snapshot,
    sync_registry_file,
    verify_integrity,
)


def test_sync_idempotency_update_deprecate_restore(tmp_path: Path):
    conn = open_db(tmp_path / "library.db")
    try:
        v1 = [
            {"name": "Brutalista — Arquitetura", "seed": "Corte fluff", "knobs": [65, 85, 75, 80]},
            {"name": "Exploração SOTA — Pesquisa", "seed": "Compare hipóteses", "knobs": [30, 60, 90, 85]},
        ]
        assert sync_library_snapshot(conn, v1)["created"] == 2
        assert sync_library_snapshot(conn, v1)["unchanged"] == 2

        v2 = [
            {"name": "Brutalista — Arquitetura", "seed": "Corte fluff", "knobs": [70, 90, 80, 85]},
        ]
        st = sync_library_snapshot(conn, v2)
        assert st["updated"] == 1
        assert st["deprecated"] == 1

        st2 = sync_library_snapshot(conn, v1)
        assert st2["restored"] == 1

        ver = verify_integrity(conn)
        assert ver["ok"] is True
        assert ver["audit_events"] == 6
    finally:
        conn.close()


def test_fts5_portuguese_accent_insensitive_and_update(tmp_path: Path):
    conn = open_db(tmp_path / "fts.db")
    try:
        entries = [
            {"id": "p1", "name": "Exploração SOTA", "seed": "Analise arquitetura com evidência"},
        ]
        sync_library_snapshot(conn, entries)
        hits = search_fts(conn, "exploracao evidencia", source="library")
        assert len(hits) == 1 and hits[0]["id"] == "p1"

        sync_library_snapshot(conn, [{"id": "p1", "name": "Síntese Cirúrgica", "seed": "Somente patch"}])
        assert search_fts(conn, "exploracao", source="library") == []
        assert search_fts(conn, "cirurgica", source="library")[0]["id"] == "p1"
    finally:
        conn.close()


def test_audit_events_append_only_and_tamper_detection(tmp_path: Path):
    conn = open_db(tmp_path / "audit.db")
    try:
        sync_library_snapshot(conn, [{"id": "p1", "name": "Base", "seed": "ok"}])

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_events WHERE seq = 1")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE audit_events SET reason = 'fraud' WHERE seq = 1")

        # Adulteração fora da trilha deve quebrar verify_integrity
        conn.execute("UPDATE items SET raw_json = '{\"tampered\":true}' WHERE source='library' AND id='p1'")
        ver = verify_integrity(conn)
        assert ver["ok"] is False
        assert any("Hash divergente" in e for e in ver["errors"])
    finally:
        conn.close()


def test_registry_and_library_no_id_collision_and_export(tmp_path: Path):
    reg_path = tmp_path / "registry.json"
    reg_path.write_text(json.dumps({"agents": [{"id": "shared", "name": "Agente Reg"}]}), encoding="utf-8")

    conn = open_db(tmp_path / "multi.db")
    try:
        sync_registry_file(conn, reg_path)
        sync_library_snapshot(conn, [{"id": "agents:shared", "name": "Preset Lib", "seed": "x"}])

        reg_hits = search_fts(conn, "agente", source="registry")
        lib_hits = search_fts(conn, "preset", source="library")
        assert len(reg_hits) == 1 and len(lib_hits) == 1

        out_json = tmp_path / "library.rollback.json"
        assert export_library_json(conn, out_json, source="library") == 1
        data = json.loads(out_json.read_text(encoding="utf-8"))
        assert data == [{"id": "agents:shared", "name": "Preset Lib", "seed": "x"}]
    finally:
        conn.close()


def _rel_lum(rgb: tuple[float, float, float]) -> float:
    def lin(c: float) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])


def _contrast(fg: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
    l1, l2 = _rel_lum(fg), _rel_lum(bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def _blend(fg: tuple[float, float, float], alpha: float, bg: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        fg[0] * alpha + bg[0] * (1.0 - alpha),
        fg[1] * alpha + bg[1] * (1.0 - alpha),
        fg[2] * alpha + bg[2] * (1.0 - alpha),
    )


def _hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (float(int(h[0:2], 16)), float(int(h[2:4], 16)), float(int(h[4:6], 16)))


def test_qss_glass_contrast_wcag_aa():
    qss = Path("src/synth_prompt/ui/styles.qss").read_text(encoding="utf-8")
    mw = Path("src/synth_prompt/ui/main_window.py").read_text(encoding="utf-8")

    m_range = re.search(r"opacity_slider\.setRange\((\d+),\s*(\d+)\)", mw)
    assert m_range is not None
    min_win_alpha = max(220, int(m_range.group(1)) - 4) / 255.0

    m_card = re.search(r"#glassCard\s*\{[^}]*rgba\((\d+),\s*(\d+),\s*(\d+),\s*([0-9.]+)\)", qss, re.S)
    assert m_card is not None
    card_rgb = (float(m_card.group(1)), float(m_card.group(2)), float(m_card.group(3)))
    card_alpha = float(m_card.group(4))

    m_muted = re.search(r"#mutedNote\s*\{[^}]*color:\s*(#[0-9a-fA-F]{6})", qss, re.S)
    assert m_muted is not None
    muted_rgb = _hex_rgb(m_muted.group(1))

    # Pior caso: janela translúcida sobre terminal totalmente branco (#FFFFFF)
    eff_win = _blend((15.0, 22.0, 38.0), min_win_alpha, (255.0, 255.0, 255.0))
    eff_card = _blend(card_rgb, card_alpha, eff_win)
    assert _contrast(muted_rgb, eff_win) >= 4.5
    assert _contrast(muted_rgb, eff_card) >= 4.5
