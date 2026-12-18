from dataclasses import replace
import xml.etree.ElementTree as ET
import zipfile
import pytest
from synth_prompt.core.engine import PromptConfig, compile_prompt
from synth_prompt.core.output_policy import XCLIP_DIRECTIVE
from synth_prompt.core.synth_job import export_job, verify_job

BASE = PromptConfig(seed="Investigue uma falha.", explore_exploit=65, brutalism=70,
    rigor=90, density=80, agent_ids=(), phrase_ids=(), theme_name="Automático (persona)", work_mode="solo")

@pytest.mark.parametrize("style", ["xml", "brutal_flat", "compact_spec", "markdown"])
def test_operator_policy(style):
    cfg = replace(BASE, style=style)
    off = compile_prompt(cfg)
    on = compile_prompt(replace(cfg, xclip_diagnostics=True))
    assert XCLIP_DIRECTIVE not in off
    text = "".join(ET.fromstring(on).itertext()) if style == "xml" else on
    assert text.count(XCLIP_DIRECTIVE) == 1
    assert compile_prompt(replace(cfg, xclip_diagnostics=False)) == off
    assert "xclip -selection clipboard -i" in on
    if style == "xml":
        root = ET.fromstring(on)
        assert XCLIP_DIRECTIVE in root.findtext("output_contract/hard_constraints")

def test_export_keeps_policy(tmp_path):
    source = compile_prompt(replace(BASE, style="xml", xclip_diagnostics=True))
    path = tmp_path / "job.zip"
    assert export_job(path, source) == verify_job(path)
    with zipfile.ZipFile(path) as z:
        assert z.read("source.txt").decode() == source
        assert b"xclip -selection clipboard -i" in z.read("program.ir.json")
