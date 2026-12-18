from pathlib import Path
from synth_prompt.core.drive_spectrum import response_at

def test_response_is_bounded_and_monotonic():
    for j in range(8):
        center=(j+.5)/8
        assert 0 < response_at(j,.25,center) < response_at(j,.5,center) < response_at(j,1,center) <= .29
        for i in range(101):
            x=i/100
            assert response_at(j,0,x)==0
            assert abs(response_at(j,1,x)) <= .29
        assert response_at(j,1,0)==response_at(j,1,1)==0

def test_compact_spectral_layout():
    root=Path(__file__).resolve().parents[1]/'src/synth_prompt/ui'
    field=(root/'spectral_field.py').read_text()
    motor=(root/'motor_home_tab.py').read_text()
    assert 'setMaximumHeight(176)' in field and 'self._motion.stop()' in field and 'self._motion.setInterval(67)' in field and 'self._cache_key' in field and 'fillPath' not in field
    assert 'self.prompt_preview.setReadOnly(True)' in motor
