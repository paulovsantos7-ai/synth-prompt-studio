import pytest
from synth_prompt.core.synth_job import export_text_job, verify_text_job, export_job

@pytest.mark.parametrize('target', ['llm_execute', 'llm_audit'])
def test_portable_job(tmp_path, target):
    source = '<meta_prompt><objective>Olá, mundo!\nFILE source.txt 999\n</objective></meta_prompt>'
    txt = tmp_path / 'job.txt'
    m = export_text_job(txt, source, 'test', target=target)
    assert verify_text_job(txt) == m
    assert export_job(tmp_path / 'job.zip', source, 'test', target=target) == m
    assert source.encode() in txt.read_bytes()
    txt.write_bytes(txt.read_bytes().replace('Olá'.encode(), 'Ola'.encode(), 1))
    with pytest.raises(ValueError): verify_text_job(txt)
