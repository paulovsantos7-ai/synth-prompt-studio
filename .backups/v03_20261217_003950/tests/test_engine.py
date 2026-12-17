import json
import xml.etree.ElementTree as ET
from pathlib import Path

from synth_prompt.core.engine import PromptConfig, compile_prompt, estimate_stats, load_registry
from synth_prompt.core.storage import load_presets, save_presets
from synth_prompt.system import clipboard


def test_compile_markdown_includes_brutalist_phrase_and_agents():
    cfg = PromptConfig(
        seed="Indexador vetorial CLI em Rust",
        explore_exploit=90,
        brutalism=100,
        rigor=85,
        density=90,
        agent_ids=("arquiteto", "adversario", "integrador"),
        phrase_ids=("prior_art", "brutalist_core"),
        model_name="Gemini 2.5 / 3 Pro (Markdown + Contexto Amplo)",
        theme_name="Engenharia de Software & Arquitetura",
    )
    out = compile_prompt(cfg)
    assert out.startswith("# META-PROMPT // ENGENHARIA")
    assert "Indexador vetorial CLI em Rust" in out
    assert "Arquiteto" in out
    assert "Adversário" in out
    assert "Juiz Final (Usuário)" in out
    assert "Não me dê explicações teóricas genéricas." in out


def test_compile_xml_is_valid_even_with_special_chars():
    cfg = PromptConfig(
        seed='Validar condicoes "a < b && c > d"',
        explore_exploit=20,
        brutalism=60,
        rigor=90,
        density=80,
        agent_ids=("explorador",),
        phrase_ids=("prior_art",),
        model_name="Claude 4 / Sonnet / Opus (XML Estruturado)",
        theme_name="Engenharia de Software & Arquitetura",
    )
    out = compile_prompt(cfg)
    root = ET.fromstring(out)
    assert root.tag == "meta_prompt"
    assert root.findtext("objective").strip() == 'Validar condicoes "a < b && c > d"'
    assert len(root.findall("./epistemic_agents/agent")) == 2


def test_compile_compact_spec_and_brutal_flat():
    base = dict(
        seed="Daemon leve em Go",
        explore_exploit=150,
        brutalism=-10,
        rigor=50,
        density=20,
        agent_ids=(),
        phrase_ids=(),
    )
    compact = compile_prompt(
        PromptConfig(**base, model_name="GPT / o-Series Reasoning (Objetivo + Restrições)")
    )
    assert compact.startswith("SPEC // ")
    assert "explore_exploit: 100%" in compact
    assert "brutalism: 0%" in compact
    assert "Engenheiro Sênior Único" in compact

    flat = compile_prompt(
        PromptConfig(**base, model_name="DeepSeek / Local LLM (Direto & Determinístico)")
    )
    assert flat.startswith("[TARGET] Daemon leve em Go")
    assert "[EPISTEMIC PIPELINE]" in flat
    assert "[DELIVERABLES]" in flat

    words, tokens = estimate_stats(flat)
    assert words > 20 and tokens >= words


def test_load_registry_merges_override_dict_keys(tmp_path: Path):
    override = tmp_path / "registry.json"
    override.write_text(
        json.dumps({"models": {"Custom Local": {"style": "brutal_flat", "directive": "Zero fluff."}}}),
        encoding="utf-8",
    )
    reg = load_registry(override_path=override)
    assert "Custom Local" in reg["models"]
    assert "Claude 4 / Sonnet / Opus (XML Estruturado)" in reg["models"]
    assert len(reg["agents"]) == 6


def test_storage_atomic_roundtrip_legacy_and_corrupted(tmp_path: Path):
    lib_path = tmp_path / "library.json"
    legacy_path = tmp_path / "legacy.json"
    sample = [{"name": "Test", "seed": "ok", "knobs": [50, 50, 50, 50], "agents": [], "phrases": []}]
    legacy_path.write_text(json.dumps(sample), encoding="utf-8")

    migrated = load_presets(path=lib_path, defaults=[], legacy_path=legacy_path)
    assert migrated == sample
    assert lib_path.exists()

    save_presets([], lib_path)
    assert load_presets(path=lib_path, defaults=sample) == []

    lib_path.write_text("{corrompido", encoding="utf-8")
    assert load_presets(path=lib_path, defaults=sample) == sample


def test_clipboard_prefers_xclip(monkeypatch):
    seen = {}
    monkeypatch.setattr(clipboard.shutil, "which", lambda cmd: "/usr/bin/xclip" if cmd == "xclip" else None)

    def fake_run(cmd, input, stdout, stderr, check, timeout):
        seen["cmd"] = cmd
        seen["input"] = input

    monkeypatch.setattr(clipboard.subprocess, "run", fake_run)
    fallback_called = []
    backend = clipboard.copy_text("prompt-x", qt_fallback=fallback_called.append)
    assert backend == "XCLIP"
    assert fallback_called == ["prompt-x"]
    assert seen["cmd"] == ["xclip", "-selection", "clipboard"]
    assert seen["input"] == b"prompt-x"
