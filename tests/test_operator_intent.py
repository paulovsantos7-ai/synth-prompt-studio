from dataclasses import replace
import xml.etree.ElementTree as ET
import zipfile
import pytest
from synth_prompt.core.engine import PromptConfig, compile_prompt
from synth_prompt.core.synth_job import export_job, verify_job

TASK = 'Crie hello.py e imprima "Hello, World!".\nPreserve A | B & <C>.\n' + 'x' * 600
BASE = PromptConfig(seed='[ARQUÉTIPO: Analista | TÁXON: Analysta evidens] Verifique evidências.', explore_exploit=0, brutalism=0, rigor=100, density=10, agent_ids=(), phrase_ids=(), theme_name='Automático (persona)', work_mode='solo')

@pytest.mark.parametrize('style', ['xml', 'brutal_flat', 'compact_spec', 'markdown'])
def test_intent_preserved(style):
    cfg = replace(BASE, style=style)
    before = compile_prompt(cfg)
    source = compile_prompt(replace(cfg, operator_intent=TASK))
    assert compile_prompt(replace(cfg, operator_intent='')) == before
    objective = ET.fromstring(source).findtext('objective') if style == 'xml' else source
    assert TASK in objective
    assert objective.count(TASK) == 1
    assert 'TAREFA EXPLÍCITA DO OPERADOR' in objective

def test_execution_and_audit_jobs(tmp_path):
    source = compile_prompt(replace(BASE, style='xml', operator_intent=TASK))
    for target in ('llm_audit', 'llm_execute'):
        path = tmp_path / (target + '.zip')
        manifest = export_job(path, source, 'analista', target=target)
        assert manifest['target'] == target
        assert verify_job(path) == manifest
        with zipfile.ZipFile(path) as z:
            assert z.read('source.txt').decode() == source
            assert ('pedido de execução' if target == 'llm_execute' else 'pedido de auditoria') in z.read('ANALYZE.md').decode()
    with pytest.raises(ValueError):
        export_job(tmp_path / 'bad.zip', source, target='unknown')
