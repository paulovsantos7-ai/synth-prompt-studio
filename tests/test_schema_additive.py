import json
from pathlib import Path

from synth_prompt.core.engine import (
    DICT_MERGE_KEYS,
    LIST_ID_MERGE_KEYS,
    load_registry,
    validate_additive_schema,
)


def test_additive_schema_present_and_valid():
    reg = load_registry(override_path=Path("/nonexistent/synth_override.json"))
    for key in ("environments", "delivery_modes", "tech_stack", "conflict_rules"):
        assert key in reg
    assert "environments" in DICT_MERGE_KEYS
    assert "delivery_modes" in DICT_MERGE_KEYS
    assert "tech_stack" in DICT_MERGE_KEYS
    assert "conflict_rules" in LIST_ID_MERGE_KEYS
    assert validate_additive_schema(reg, require_all=True) == []


def test_override_merges_dicts_and_conflict_rules_by_id(tmp_path: Path):
    override = tmp_path / "registry.json"
    override.write_text(
        json.dumps(
            {
                "environments": {
                    "custom_freebsd": {
                        "label": "FreeBSD",
                        "shell": "sh",
                        "clipboard": "none",
                        "heredoc_syntax": "cat << 'EOF' > <arquivo>",
                        "checksum": "sha256",
                        "path_style": "posix",
                        "default_delivery": "py_atomic_patch",
                        "supports_deliveries": ["py_atomic_patch", "heredoc_sh"],
                        "directive": "Ambiente POSIX FreeBSD.",
                    }
                },
                "conflict_rules": [
                    {
                        "id": "macos_gnu_sed",
                        "when_env": ["macos_zsh"],
                        "when_delivery": ["sed_grep"],
                        "severity": "BLOCK",
                        "fix_delivery": "py_atomic_patch",
                        "msg": "Promovido para BLOCK no override.",
                    },
                    {
                        "id": "custom_no_sed_freebsd",
                        "when_env": ["custom_freebsd"],
                        "when_delivery": ["sed_grep"],
                        "severity": "WARN",
                        "msg": "Evite sed GNU em FreeBSD.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    reg = load_registry(override_path=override)
    assert "linux_wayland" in reg["environments"]
    assert "custom_freebsd" in reg["environments"]

    rules_by_id = {r["id"]: r for r in reg["conflict_rules"]}
    assert "win_posix_delivery" in rules_by_id
    assert rules_by_id["macos_gnu_sed"]["severity"] == "BLOCK"
    assert "custom_no_sed_freebsd" in rules_by_id
    assert validate_additive_schema(reg, require_all=True) == []


def test_validate_additive_schema_catches_broken_refs_and_regex():
    bad = {
        "environments": {
            "bad_env": {
                "label": "Bad",
                "shell": "bash",
                "clipboard": "wl-copy",
                "heredoc_syntax": "cat << 'EOF' > f",
                "checksum": "sha256sum",
                "path_style": "posix",
                "default_delivery": "missing_delivery",
                "supports_deliveries": ["py_atomic_patch"],
                "directive": "test",
            }
        },
        "delivery_modes": {
            "py_atomic_patch": {
                "label": "Py",
                "tier": "Z",
                "requires_backup": True,
                "hint": "x",
            }
        },
        "tech_stack": {},
        "conflict_rules": [
            {
                "id": "dup_rule",
                "when_env": ["ghost_env"],
                "when_delivery": ["ghost_deliv"],
                "when_tech": ["ghost_tech"],
                "when_text_regex": "[invalid",
                "severity": "CRITICAL",
                "fix_delivery": "ghost_fix",
                "msg": "err",
            },
            {"id": "dup_rule", "severity": "WARN", "msg": "dup"},
        ],
    }
    errors = validate_additive_schema(bad, require_all=True)
    assert any("default_delivery" in e for e in errors)
    assert any("tier" in e for e in errors)
    assert any("ghost_env" in e for e in errors)
    assert any("ghost_deliv" in e for e in errors)
    assert any("ghost_tech" in e for e in errors)
    assert any("regex inválida" in e for e in errors)
    assert any("duplicado" in e for e in errors)
    assert any("severity" in e for e in errors)


def test_registry_schema_json_is_valid_json_draft2020_12():
    schema_path = Path("src/synth_prompt/data/registry.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    for key in ("environments", "delivery_modes", "tech_stack", "conflict_rules"):
        assert key in schema["properties"]
