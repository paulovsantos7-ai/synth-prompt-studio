from synth_prompt.system.runtime_diagnostics import Journal

def test_journal_bounds_and_cursor(tmp_path):
    j=Journal(tmp_path/'runtime.log',capacity=2)
    j.add('BOOT','INFO','first'); j.add('QT','WARN','second'); j.add('SYS','ERROR','third')
    cursor,entries=j.since(0)
    assert cursor==3 and len(entries)==2 and entries[0][1]=='WARN'
    assert j.since(cursor)==(3,[])
    assert 'first' in (tmp_path/'runtime.log').read_text()
    assert 'third' in entries[-1][2]
    j.sink.close()
