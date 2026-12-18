import json
import zipfile
import pytest
from synth_prompt.core.synth_job import compile_ir, export_job, verify_job

SOURCE = '<meta_prompt mode="solo"><objective>Ciência &amp; arte</objective><calibration><operator axis="rigor">90%</operator></calibration></meta_prompt>'

def test_ir_order_and_attributes():
    ir=compile_ir(SOURCE)
    assert ir['kind']=='structured_xml'
    assert ir['instructions'][0]==[1,'meta_prompt',{'mode':'solo'}]
    assert [2,'Ciência & arte'] in ir['instructions']
    assert [1,'operator',{'axis':'rigor'}] in ir['instructions']
    assert ir['instructions'][-1]==[3]

@pytest.mark.parametrize('source',['Texto puro.','<meta_prompt>quebrado','<!DOCTYPE x><meta_prompt/>','<meta_prompt><!-- note --></meta_prompt>',SOURCE+'\n--- relatório'])
def test_opaque_fallback(source):
    assert compile_ir(source)['instructions']==[[4,source]]

def test_deterministic_export(tmp_path):
    a,b=tmp_path/'a.zip',tmp_path/'b.zip'
    m=export_job(a,SOURCE,'analista')
    assert m==verify_job(a)==export_job(b,SOURCE,'analista')
    assert a.read_bytes()==b.read_bytes()
    with zipfile.ZipFile(a) as z:
        assert z.read('source.txt').decode()==SOURCE
        assert json.loads(z.read('program.ir.json'))==compile_ir(SOURCE)

def test_tampering_rejected(tmp_path):
    a,b=tmp_path/'a.zip',tmp_path/'b.zip'
    export_job(a,SOURCE)
    with zipfile.ZipFile(a) as z, zipfile.ZipFile(b,'w') as out:
        for n in z.namelist(): out.writestr(n,b'alterado' if n=='source.txt' else z.read(n))
    with pytest.raises(ValueError): verify_job(b)

def test_empty_rejected(tmp_path):
    with pytest.raises(ValueError): export_job(tmp_path/'a.zip','  ')
    assert not (tmp_path/'a.zip').exists()

def test_current_semantic_compiler(tmp_path):
    from synth_prompt.core.engine import PromptConfig, compile_prompt
    cfg=PromptConfig(seed='[ARQUÉTIPO: Analista | TÁXON: Analysta evidens] Verifique evidências.', explore_exploit=65, brutalism=70, rigor=90, density=80, agent_ids=(), phrase_ids=(), style='xml', theme_name='Automático (persona)', work_mode='solo', persona_knobs=(('rigor',90),('critica',85)))
    source=compile_prompt(cfg)
    m=export_job(tmp_path/'engine.zip',source,'analista')
    assert m['format']=='structured_xml'
    assert verify_job(tmp_path/'engine.zip')==m
