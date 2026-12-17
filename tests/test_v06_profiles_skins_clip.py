"""Testes headless v0.6: perfis (padrão lazy_boy), skins WCAG AA, .wsz, DualClipboardRing e ícones."""
from __future__ import annotations

import struct
import time
import zipfile
from pathlib import Path

from synth_prompt.core.profiles import (
    DEFAULT_APP_MODE,
    EXPERIMENTAL_RISK_PHRASE,
    EXPERIMENTAL_RISK_SHA256,
    MODE_SPECS,
    PERF_PROFILES,
    RuntimeSettings,
    load_runtime_settings,
    save_runtime_settings,
    verify_risk_ack,
)
from synth_prompt.system.dual_clipboard import DualClipboardRing
from synth_prompt.system.icon_gen import SIZES, generate_icon_bundle
from synth_prompt.ui.launcher import parse_cli_args
from synth_prompt.ui.skin_manager import (
    list_skins,
    load_skin_qss,
    parse_wsz_archive,
    validate_skin_wcag_aa,
)


def test_default_mode_is_lazy_boy_and_specs_consistent():
    assert DEFAULT_APP_MODE == "lazy_boy"
    s = RuntimeSettings()
    assert s.mode == "lazy_boy"
    assert s.perf_profile == "ultra_leve"
    assert MODE_SPECS["lazy_boy"].auto_copy_default is True
    assert MODE_SPECS["ultra_paranoid"].auto_copy_default is False
    assert MODE_SPECS["ultra_paranoid"].sqlite_sync == "FULL"
    assert PERF_PROFILES["ultra_leve"]["timer_ms"] == 0
    assert PERF_PROFILES["alta_perf"]["timer_ms"] == 16


def test_runtime_settings_atomic_roundtrip_and_risk_gate(tmp_path: Path):
    cfg_path = tmp_path / "runtime.json"
    s = RuntimeSettings(mode="lazy_boy", perf_profile="alta_perf", skin="winamp_classic_98")
    s.experimental.ultra_copy_cat = True
    s.experimental.risk_ack_sha256 = "hash-invalido"
    save_runtime_settings(s, cfg_path)
    assert load_runtime_settings(cfg_path).experimental.is_armed() is False

    assert verify_risk_ack(EXPERIMENTAL_RISK_PHRASE) is True
    s.experimental.risk_ack_sha256 = EXPERIMENTAL_RISK_SHA256
    save_runtime_settings(s, cfg_path)
    loaded = load_runtime_settings(cfg_path)
    assert loaded.experimental.is_armed() is True
    assert loaded.skin == "winamp_classic_98"


def test_all_builtin_skins_pass_wcag_aa_and_load_qss():
    skins = list_skins()
    for required in ("cyber_glass", "winamp_classic_98", "phosphor_crt", "high_contrast_flat"):
        assert required in skins
        assert validate_skin_wcag_aa(skins[required], min_ratio=4.5) == []
        desc, qss = load_skin_qss(required)
        assert desc is not None and f"SKIN OVERRIDE: {required}" in qss


def test_wsz_winamp_parser(tmp_path: Path):
    wsz = tmp_path / "retro.wsz"
    with zipfile.ZipFile(wsz, "w") as zf:
        zf.writestr("main.bmp", b"BM\x00\x00")
        zf.writestr("pledit.txt", "[Text]\nNormal=#00FF00\nNormalBG=#000000\n")
        zf.writestr("viscolor.txt", "0,0,0 // bg\n24,24,41\n255,215,0\n")
    parsed = parse_wsz_archive(wsz)
    assert parsed["has_main_bmp"] is True
    assert parsed["pledit"]["normal"] == "#00FF00"
    assert parsed["viscolor_rgb"][:3] == [(0, 0, 0), (24, 24, 41), (255, 215, 0)]


def test_dual_clipboard_ring_dedupe_suppress_swap_cap_and_cache(tmp_path: Path):
    cache = tmp_path / "slots.json"
    ring = DualClipboardRing(cache_file=cache)
    assert ring.ingest("bloco_1") is not None
    assert ring.ingest("bloco_1") is None
    time.sleep(0.09)
    assert ring.ingest("bloco_2") is not None
    assert ring.get(1) == "bloco_2" and ring.get(2) == "bloco_1"
    assert ring.ingest("senha", is_secret=True) is None
    assert ring.ingest("A" * (DualClipboardRing.MAX_BYTES + 1)) is None
    ring.suppress_next("bloco_1", ttl_s=0.35)
    time.sleep(0.09)
    assert ring.ingest("bloco_1") is None
    ring.swap()
    assert ring.get(1) == "bloco_1" and ring.get(2) == "bloco_2"
    ring.clear()
    assert ring.get(1) is None and DualClipboardRing.load_cached_slot(1, cache) is None


def test_stdlib_icon_bundle_headers(tmp_path: Path):
    written = generate_icon_bundle(tmp_path)
    assert len(written) == len(SIZES) + 2
    for sz in SIZES:
        raw = (tmp_path / f"synth_{sz}.png").read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", raw[16:24]) == (sz, sz)
    ico = (tmp_path / "synth-prompt.ico").read_bytes()
    assert struct.unpack("<HHH", ico[:6]) == (0, 1, len(SIZES))


def test_cli_args_parser():
    ns = parse_cli_args(["--mode", "lazy_boy", "--perf", "ultra_leve", "--skin", "winamp_classic_98"])
    assert (ns.mode, ns.perf, ns.skin) == ("lazy_boy", "ultra_leve", "winamp_classic_98")
