import dataclasses
import json

from synth_prompt import __main__ as entrypoint
from synth_prompt.core import custom_personas, taxonomy_engine
from synth_prompt.ui.launcher import parse_cli_args


def test_entrypoint(monkeypatch):
    calls = []
    monkeypatch.setattr(entrypoint, "launch_app", lambda: calls.append(True))
    entrypoint.main()
    assert calls == [True]


def test_legacy_modes():
    assert parse_cli_args(["--mode", "ultra_paranoid"]).mode == "ultra_paranoid"
    assert parse_cli_args([]).mode is None


def test_persona_registry_reload(tmp_path, monkeypatch):
    monkeypatch.setattr(custom_personas, "resolve_store_path", lambda: tmp_path / "custom.json")
    monkeypatch.setattr(taxonomy_engine, "MODULES_DIR", tmp_path / "modules")
    persona = dataclasses.replace(taxonomy_engine.BUILTIN_TAXA[0], id="test_recovery_persona")
    custom_personas.save_custom_persona(persona)
    registry = taxonomy_engine.TaxonRegistry(taxonomy_engine.StudioV1Prefs())
    assert registry.get(persona.id) == persona
    assert custom_personas.delete_custom_persona(persona.id)
    registry.reload_all()
    assert registry.get(persona.id) is None
