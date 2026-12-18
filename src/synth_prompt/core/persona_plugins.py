"""SYNTH Persona Plugin Specification 1.0: data only, no executable payloads."""
from __future__ import annotations
import dataclasses
import hashlib
import io
import json
import os
import re
import stat
import struct
import tempfile
import zipfile
from pathlib import Path

SCHEMA = 'synth.persona/1'
AXES = frozenset('rigor listas densidade critica pragmatismo criatividade seguranca profundidade'.split())
TABS = frozenset('stage specialized knobs image microseeds stack avancado epistemic motor_home inquisitor'.split())
ID = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}\Z')
VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z')
MAX_JSON = 256 * 1024
MAX_IMAGE = 8 * 1024 * 1024
MAX_PACKAGE = 9 * 1024 * 1024


def library_dir():
    return Path(os.environ.get('SYNTH_PERSONA_LIBRARY', str(Path(os.environ.get('XDG_DATA_HOME', str(Path.home()/'.local/share')))/'synth-prompt/persona-plugins/v1')))


def _json(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode('utf-8')


def _decode(blob):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out: raise ValueError('Chave JSON duplicada: '+k)
            out[k] = v
        return out
    return json.loads(blob.decode('utf-8'), object_pairs_hook=pairs, parse_constant=lambda s: (_ for _ in ()).throw(ValueError('Constante inválida: '+s)))


def _sha(blob): return hashlib.sha256(blob).hexdigest()


def _atomic(path, data, *, exclusive=False):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.persona-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        if exclusive: os.link(tmp, path)
        else: os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _validate_genome(data):
    from synth_prompt.core.taxonomy_engine import TaxonSpec
    fields = {f.name for f in dataclasses.fields(TaxonSpec)} - {'source_zip'}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError('Genome deve conter exatamente os campos TaxonSpec v1, sem source_zip.')
    lists = {'default_tabs','tactical_checklist','default_domains','default_deliverables','default_constraints'}
    for k, v in data.items():
        if k in lists:
            if not isinstance(v, list) or len(v)>128 or any(type(x) is not str or len(x)>4096 for x in v):
                raise ValueError('Lista inválida: '+k)
        elif k == 'knobs':
            if not isinstance(v, dict) or set(v)!=AXES or any(type(x) is not int or not 0<=x<=100 for x in v.values()):
                raise ValueError('Genome requer oito knobs inteiros de 0 a 100.')
        elif type(v) is not str or len(v)>(64000 if k=='system_directive' else 4096):
            raise ValueError('Texto inválido: '+k)
    if not ID.fullmatch(data['id']) or not ID.fullmatch(data['family_id']): raise ValueError('ID inválido.')
    if not data['archetype'].strip() or not data['system_directive'].strip(): raise ValueError('Nome e diretiva obrigatórios.')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',data['accent_color']): raise ValueError('Cor inválida.')
    if not set(data['default_tabs'])<=TABS: raise ValueError('Módulo não reconhecido pelo host.')
    if data['specialized_tool'] not in ('archetype','osint_destroyer','none'): raise ValueError('Ferramenta não permitida.')
    return TaxonSpec(**{k:tuple(v) if k in lists else v for k,v in data.items()}, source_zip='persona:'+data['id'])


def _png(blob):
    if len(blob)>MAX_IMAGE or len(blob)<33 or blob[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR': raise ValueError('Retrato deve ser PNG válido, até 8 MiB.')
    w,h=struct.unpack('>II',blob[16:24])
    if not 1<=w<=2048 or not 1<=h<=2048: raise ValueError('Retrato excede 2048 x 2048.')
    return blob


def pack(spec, version='1.0.0', portrait=None):
    if not VERSION.fullmatch(version): raise ValueError('Versão deve ser X.Y.Z.')
    raw=dataclasses.asdict(spec);raw.pop('source_zip',None)
    genome=_json(raw)
    checked=_validate_genome(_decode(genome))
    files={'genome.json':genome}
    if portrait is not None: files['assets/portrait.png']=_png(portrait)
    if len(genome)>MAX_JSON: raise ValueError('Genome excede limite.')
    manifest={'schema':SCHEMA,'id':checked.id,'version':version,'host_api':1,'kind':'declarative','files':{k:_sha(v) for k,v in files.items()}}
    files['manifest.json']=_json(manifest)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,blob in sorted(files.items()):
            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o100644<<16
            z.writestr(entry,blob)
    return buf.getvalue()


def unpack(blob):
    if len(blob)>MAX_PACKAGE: raise ValueError('Pacote excede 9 MiB.')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        allowed={'manifest.json','genome.json','assets/portrait.png'}
        if len(set(names))!=len(names) or not {'manifest.json','genome.json'}<=set(names)<=allowed: raise ValueError('Entradas não permitidas ou duplicadas.')
        for x in infos:
            if x.flag_bits&1 or stat.S_ISLNK(x.external_attr>>16) or x.file_size>(MAX_IMAGE if x.filename.endswith('.png') else MAX_JSON): raise ValueError('Entrada insegura ou excessiva: '+x.filename)
            if x.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED): raise ValueError('Compressão não permitida.')
        files={n:z.read(n) for n in names}
    m=_decode(files.pop('manifest.json'))
    if not isinstance(m,dict) or set(m)!={'schema','id','version','host_api','kind','files'} or m['schema']!=SCHEMA or type(m['host_api']) is not int or m['host_api']!=1 or m['kind']!='declarative': raise ValueError('Manifesto incompatível.')
    if type(m['version']) is not str or not VERSION.fullmatch(m['version']): raise ValueError('Versão inválida.')
    if m['files']!={k:_sha(v) for k,v in files.items()}: raise ValueError('Falha de integridade SHA-256.')
    spec=_validate_genome(_decode(files['genome.json']))
    if m['id']!=spec.id: raise ValueError('ID do manifesto não corresponde ao genome.')
    portrait=files.get('assets/portrait.png')
    if portrait is not None:_png(portrait)
    return m,spec,portrait


def read(path):
    with Path(path).open('rb') as f: blob=f.read(MAX_PACKAGE+1)
    return unpack(blob)


def installed_ids():
    return {p.stem for p in (library_dir()/'installed').glob('*.persona')}


def install(path, occupied=()):
    with Path(path).open('rb') as f: blob=f.read(MAX_PACKAGE+1)
    m,spec,portrait=unpack(blob)
    if spec.id in set(occupied)|installed_ids(): raise ValueError('ID já existe; nenhuma persona foi sobrescrita: '+spec.id)
    _atomic(library_dir()/'installed'/f'{spec.id}.persona',blob,exclusive=True)
    return spec


def load_installed(occupied=()):
    used=set(occupied); result=[]
    for path in sorted((library_dir()/'installed').glob('*.persona')):
        try:
            m,spec,_=read(path)
            if path.stem!=spec.id or spec.id in used: raise ValueError('ID em conflito: '+spec.id)
            result.append(spec);used.add(spec.id)
        except Exception as exc:
            print(f'[PERSONA] Pacote ignorado: {path.name}: {exc}',flush=True)
    return result


def portrait_path(spec):
    if getattr(spec,'source_zip','')!='persona:'+spec.id or not ID.fullmatch(spec.id):return None
    try:
        _,_,png=read(library_dir()/'installed'/f'{spec.id}.persona')
        if png is None:return None
        dst=library_dir()/'cache'/f'{spec.id}-{_sha(png)}.png'
        if not dst.exists():_atomic(dst,png)
        return dst
    except Exception as exc:
        print(f'[PERSONA] Retrato indisponível: {exc}',flush=True);return None


def archived_ids():
    p=library_dir()/'archive.json'
    if not p.exists():return set()
    d=_decode(p.read_bytes())
    if not isinstance(d,dict) or d.get('schema')!=1 or not isinstance(d.get('ids'),list) or any(type(x) is not str or not ID.fullmatch(x) for x in d['ids']): raise ValueError('Arquivo de estados inválido; não será sobrescrito.')
    return set(d['ids'])


def visible(records):
    records=list(records)
    try: hidden=archived_ids()
    except (ValueError,OSError) as exc:
        print(f'[PERSONA] Arquivo de estados indisponível: {exc}',flush=True);return records
    return [r for r in records if r.id not in hidden]


def set_archived(sid, archived, known):
    known=set(known)
    if sid not in known or not ID.fullmatch(sid):raise ValueError('Persona inexistente.')
    state=archived_ids()
    if archived:state.add(sid)
    else:state.discard(sid)
    if not known-state:raise ValueError('Mantenha pelo menos uma persona disponível.')
    _atomic(library_dir()/'archive.json',_json({'schema':1,'ids':sorted(state)}))


def export(path,spec,version='1.0.0',portrait=None):
    _atomic(Path(path),pack(spec,version,portrait),exclusive=True)
