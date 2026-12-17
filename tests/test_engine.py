import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

from synth_prompt.core.engine import (
    PromptConfig,
    compile_prompt,
    estimate_stats,
    generate_example_prompt,
    load_registry,
)
from synth_prompt.core.storage import load_presets, save_presets
from synth_prompt.system import clipboard


def test_registry_referential_integrity():
    reg = load_registry()
    cat_ids = {c["id"] for c in reg["role_categories"]}
    agent_ids = {a["id"] for a in reg["agents"]}
    phrase_ids = {p["id"] for p in reg["power_phrases"]}
    extra_ids = {e["id"] for e in reg["extra_blocks"]}
    impl_ids = set(reg["implementation_types"].keys())
    model_names = set(reg["models"].keys())
    theme_names = set(reg["themes"].keys())

    assert len(agent_ids) >= 18
    for ag in reg["agents"]:
        assert ag["category"] in cat_ids

    for team in reg["teams"]:
        assert team["implementation_type"] in impl_ids
        assert set(team["agents"]).issubset(agent_ids)

    for ex in reg["example_prompts"]:
        assert ex["category"] in cat_ids
        assert ex["implementation_type"] in impl_ids
        assert ex["model"] in model_names
        assert ex["theme"] in theme_names
        assert set(ex["agents"]).issubset(agent_ids)
        assert set(ex["phrases"]).issubset(phrase_ids)
        assert set(ex.get("extras", [])).issubset(extra_ids)


def test_compile_markdown_team_audit_and_extras():
    cfg = PromptConfig(
        seed="Avaliar pipeline Blender -> ARKit-52 -> Godot",
        explore_exploit=30,
        brutalism=80,
        rigor=100,
        density=90,
        agent_ids=("pesquisador", "arquiteto", "adversario"),
        phrase_ids=("prior_art", "real_assets_lock"),
        model_name="Gemini 2.5 / 3 Pro (Markdown + Contexto Amplo)",
        theme_name="Pesquisa Científica & Estado da Arte",
        implementation_type="auditoria_parecer",
        work_mode="team",
        team_mode="red_team",
        custom_roles=(("Engenheiro Vulkan", "Auditar synchronization2 e VRAM"),),
        audit_enabled=True,
        audit_depth="forense",
        extra_blocks=("diagram_spec", "bibliografia", "tldr_sequencia"),
    )
    out = compile_prompt(cfg)
    assert "CONSELHO RED-TEAM" in out
    assert "Engenheiro Vulkan" in out
    assert "PROTOCOLO DE AUDITORIA PESADA (FORENSE TOTAL" in out
    assert "FASE 1 — Descoberta Tecnológica" in out
    assert "Regra das Três Alternativas" in out
    assert "Especificação Visual / Diagramas" in out
    assert "Rigor Bibliográfico Normativo" in out
    assert "TL;DR & Sequência Lógica" in out


def test_compile_xml_valid_with_audit_and_special_chars():
    cfg = PromptConfig(
        seed='Validar "a < b && c > d" na fronteira FFI',
        explore_exploit=20,
        brutalism=70,
        rigor=95,
        density=95,
        agent_ids=("professor_magistral", "adversario"),
        phrase_ids=("no_etc_omission",),
        model_name="Claude 4 / Sonnet / Opus (XML Estruturado)",
        theme_name="Pesquisa Científica & Estado da Arte",
        implementation_type="aula_magistral",
        work_mode="team",
        team_mode="handoff",
        audit_enabled=True,
        audit_phases=("fase1_descoberta", "fase4_experimentacao"),
        audit_rules=("evidencia",),
        extra_blocks=("diagram_spec",),
    )
    out = compile_prompt(cfg)
    root = ET.fromstring(out)
    assert root.tag == "meta_prompt"
    assert root.attrib["audit"] == "on"
    assert root.findtext("objective").strip() == 'Validar "a < b && c > d" na fronteira FFI'
    assert len(root.findall("./heavy_audit/phases/phase")) == 2
    assert len(root.findall("./heavy_audit/operational_rules/rule")) == 1
    assert len(root.findall("./additional_requirements/module")) == 1


def test_compile_solo_mode_compact_and_brutal_flat():
    base = dict(
        seed="Shader FBM em GLSL",
        explore_exploit=150,
        brutalism=-5,
        rigor=60,
        density=20,
        agent_ids=("graphics_webgl", "diretor_cinema"),
        phrase_ids=(),
        work_mode="solo",
    )
    compact = compile_prompt(
        PromptConfig(**base, model_name="GPT / o-Series Reasoning (Objetivo + Restrições)")
    )
    assert compact.startswith("SPEC // ")
    assert "COORDINATION: SOLO" in compact
    assert "Graphics Programmer WebGL" in compact
    assert "Diretor de Cinema" not in compact

    flat = compile_prompt(
        PromptConfig(**base, model_name="DeepSeek / Local LLM (Direto & Determinístico)")
    )
    assert flat.startswith("[TARGET] Shader FBM em GLSL")
    assert "[ATUAÇÃO PRINCIPAL (MODO SOLO)]" in flat

    words, tokens = estimate_stats(flat)
    assert words > 20 and tokens >= words


def test_generate_example_prompt_filters_and_forces_audit():
    reg = load_registry()
    ex, cfg = generate_example_prompt(
        reg,
        category="direcao",
        seed_override="Minha ilha ao entardecer",
        force_audit=True,
        rng=random.Random(42),
    )
    assert ex["category"] == "direcao"
    assert cfg.seed == "Minha ilha ao entardecer"
    assert cfg.audit_enabled is True
    assert len(cfg.audit_phases) == 5
    assert len(cfg.audit_rules) == 5


def test_load_registry_merges_override_dict_keys(tmp_path: Path):
    override = tmp_path / "registry.json"
    override.write_text(
        json.dumps(
            {"models": {"Custom Local": {"style": "brutal_flat", "directive": "Zero fluff."}}}
        ),
        encoding="utf-8",
    )
    reg = load_registry(override_path=override)
    assert "Custom Local" in reg["models"]
    assert "Claude 4 / Sonnet / Opus (XML Estruturado)" in reg["models"]


def test_storage_atomic_roundtrip_legacy_and_corrupted(tmp_path: Path):
    lib_path = tmp_path / "library.json"
    legacy_path = tmp_path / "legacy.json"
    sample = [{"name": "Test", "seed": "ok", "knobs": [50, 50, 50, 50], "agents": [], "phrases": []}]
    legacy_path.write_text(json.dumps(sample), encoding="utf-8")

    assert load_presets(path=lib_path, defaults=[], legacy_path=legacy_path) == sample
    assert lib_path.exists()

    save_presets([], lib_path)
    assert load_presets(path=lib_path, defaults=sample) == []

    lib_path.write_text("{corrompido", encoding="utf-8")
    assert load_presets(path=lib_path, defaults=sample) == sample


def test_clipboard_prefers_qt(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        clipboard.shutil, "which", lambda cmd: "/usr/bin/xclip" if cmd == "xclip" else None
    )

    def fake_run(cmd, input, stdout, stderr, check, timeout):
        seen["cmd"] = cmd
        seen["input"] = input

    monkeypatch.setattr(clipboard.subprocess, "run", fake_run)
    fallback_called = []
    backend = clipboard.copy_text("prompt-x", qt_fallback=fallback_called.append)
    assert backend == "QT-CLIPBOARD"
    assert fallback_called == ["prompt-x"]
    assert not seen
    assert clipboard.copy_text("prompt-x") == "XCLIP"
    assert seen["cmd"] == ["xclip", "-selection", "clipboard"]
    assert seen["input"] == b"prompt-x"


def test_persona_calibration_overrides_legacy():
    from synth_prompt.core.engine import _calibration_rules
    cfg = PromptConfig(seed='test', explore_exploit=65, brutalism=85, rigor=75, density=80,
                       agent_ids=(), phrase_ids=(), style='xml',
                       persona_knobs=(('rigor', 95), ('densidade', 65)))
    output = compile_prompt(cfg)
    assert 'RIGOR CRÍTICO ELEVADO (95%)' in output
    assert 'DENSIDADE MODULAR (65%)' in output
    assert 'concentre 65%' in _calibration_rules(65, 85, 95, 65)[0]


def test_persona_automatic_contract_is_not_software_default():
    from synth_prompt.core.engine import PromptConfig, compile_prompt
    from dataclasses import replace
    base = PromptConfig(seed='Componha uma sinfonia.', explore_exploit=50,
                        brutalism=50, rigor=50, density=50, agent_ids=(), phrase_ids=(),
                        theme_name='Automático (persona)', implementation_type='__persona__',
                        work_mode='solo', persona_knobs=(('rigor', 30), ('densidade', 40)))
    for style in ('markdown', 'xml'):
        a = compile_prompt(replace(base, style=style))
        b = compile_prompt(replace(base, style=style, seed='Analise evidências.',
                                   persona_knobs=(('rigor', 90), ('densidade', 65))))
        assert 'Componha uma sinfonia.' in a and 'Analise evidências.' in b
        assert 'contratos de API' not in a and 'Engenheiro Sênior Único' not in a
        assert '30%' in a and '40%' in a and '90%' in b and '65%' in b


def test_semantic_operators_all_renderers():
    from dataclasses import replace
    from xml.etree import ElementTree as ET
    axes = ('rigor', 'listas', 'densidade', 'critica', 'pragmatismo',
            'criatividade', 'seguranca', 'profundidade')
    cfg = PromptConfig(seed='Extraia texto de uma imagem.', explore_exploit=65,
                       brutalism=85, rigor=75, density=80, agent_ids=(), phrase_ids=(),
                       theme_name='Automático (persona)', implementation_type='__persona__',
                       work_mode='solo', persona_knobs=tuple((k, 95) for k in axes))
    for style in ('xml', 'markdown', 'brutal_flat', 'compact_spec'):
        high = compile_prompt(replace(cfg, style=style))
        low = compile_prompt(replace(cfg, style=style, persona_knobs=tuple((k, 5) for k in axes)))
        assert 'falsos positivos' in high and 'falsos positivos' not in low
        assert 'código apenas se solicitado' in high
        assert all(k in high for k in axes if k not in ('rigor', 'densidade'))
        if style == 'xml':
            assert len(ET.fromstring(high).findall('./calibration/operator')) == 6


def test_semantic_resolver_precedence_and_specialization():
    from dataclasses import replace
    from xml.etree import ElementTree as ET
    from synth_prompt.core.engine import resolve_persona
    cfg = PromptConfig(seed='[ARQUÉTIPO: O ANALISTA | TÁXON: Analysta evidens] Analise. | KNOBS[RIGOR=90%] | CONTEXTO CLIPBOARD: preserve',
                       explore_exploit=65, brutalism=85, rigor=75, density=80,
                       agent_ids=(), phrase_ids=(), theme_name='Automático (persona)',
                       implementation_type='__persona__', work_mode='solo',
                       persona_knobs=(('rigor', 90), ('densidade', 65), ('critica', 90)))
    ir = resolve_persona(cfg, cfg.seed)
    assert ir.taxon == 'Analysta evidens'
    assert 'KNOBS[' not in ir.objective and 'CONTEXTO CLIPBOARD: preserve' in ir.objective
    for style in ('xml', 'markdown', 'brutal_flat', 'compact_spec'):
        out = compile_prompt(replace(cfg, style=style))
        assert 'KNOBS[' not in out and 'vieses de confirmação' in out
        assert 'Veredito na primeira linha' in out and 'prevalecem' in out
        assert 'Corte 100%' not in out
        if style == 'xml':
            ET.fromstring(out)
        if style == 'compact_spec':
            assert 'rigor: 90%' in out and 'density: 65%' in out
    low = compile_prompt(replace(cfg, persona_knobs=(('critica', 0),)))
    assert 'vieses de confirmação' not in low
    for taxon, expected in [('Extractor imaginis & nominum', 'ambiguidades de OCR'),
                            ('Destructor mundorum', 'independência das fontes'),
                            ('Desconhecido', 'falsos positivos')]:
        out = compile_prompt(replace(cfg, seed=f'[ARQUÉTIPO: X | TÁXON: {taxon}] Tarefa.'))
        assert expected in out
