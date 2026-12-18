import dataclasses, io, json, zipfile
import pytest
from synth_prompt.core import persona_plugins as p
from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

@pytest.fixture
def spec():return dataclasses.replace(BUILTIN_TAXA[0],id='plugin_test_v1')
@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):monkeypatch.setenv('SYNTH_PERSONA_LIBRARY',str(tmp_path/'library'))

def mutate(blob,fn):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:files={n:z.read(n) for n in z.namelist()}
    fn(files);buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for n,b in files.items():z.writestr(n,b)
    return buf.getvalue()

def test_roundtrip_and_determinism(spec):
    a=p.pack(spec);assert a==p.pack(spec)
    m,s,_=p.unpack(a);assert m['version']=='1.0.0';assert dataclasses.replace(s,source_zip=spec.source_zip)==spec

def test_catalog():
    for spec in BUILTIN_TAXA:p.unpack(p.pack(spec))

def test_tampered(spec):
    with pytest.raises(ValueError,match='SHA-256'):p.unpack(mutate(p.pack(spec),lambda f:f.update({'genome.json':f['genome.json']+b' '})))

@pytest.mark.parametrize('name',['../evil.py','payload.lua','assets/portrait.svg'])
def test_forbidden_entries(spec,name):
    with pytest.raises(ValueError):p.unpack(mutate(p.pack(spec),lambda f:f.update({name:b'x'})))

def test_invalid_knobs(spec):
    with pytest.raises(ValueError):p.pack(dataclasses.replace(spec,knobs=dict(spec.knobs,rigor=101)))

def test_install_collision(spec,tmp_path):
    path=tmp_path/'sample.persona';p.export(path,spec)
    with pytest.raises(ValueError):p.install(path,[spec.id])
    p.install(path);assert p.load_installed()[0].id==spec.id
    with pytest.raises(ValueError):p.install(path)
    with pytest.raises(FileExistsError):p.export(path,spec)
    assert p.load_installed([spec.id])==[]

def test_archive_reversible(spec):
    records=[spec,BUILTIN_TAXA[0]];ids=[r.id for r in records]
    p.set_archived(spec.id,True,ids);assert p.visible(records)==records[1:]
    with pytest.raises(ValueError):p.set_archived(ids[1],True,ids)
    p.set_archived(spec.id,False,ids);assert p.visible(records)==records

def test_no_traversal_id(spec):
    with pytest.raises(ValueError):p.pack(dataclasses.replace(spec,id='../bad'))

def test_bad_archive_preserved(spec):
    f=p.library_dir()/'archive.json';f.parent.mkdir();f.write_text('bad')
    with pytest.raises(ValueError):p.set_archived(spec.id,True,[spec.id,'other'])
    assert f.read_text()=='bad'
