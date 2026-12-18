import ast
from pathlib import Path
from synth_prompt.core.drive_spectrum import ORDER, normalize, drive_at, amplitude, channel_at

def test_spectrum_tracks_all_eight_controls():
    for i,k in enumerate(ORDER):
        values = normalize({k: 100})
        assert drive_at(values,(i+.5)/8) == 1
        assert all(drive_at(values,(j+.5)/8) == 0 for j in range(8) if j != i)
        assert channel_at((i+.5)/8) == i
    assert normalize({ORDER[0]:-1,ORDER[1]:101})[:2] == (0,100)
    assert amplitude(0) == 0 and amplitude(.5) < amplitude(1)
    assert all(0 <= drive_at((0,100)*4,x/100) <= 1 for x in range(101))

def test_cockpit_does_not_construct_old_viewport():
    root = Path(__file__).resolve().parents[1]/'src/synth_prompt/ui'
    motor = (root/'motor_home_tab.py').read_text()
    field = (root/'spectral_field.py').read_text()
    assert 'AttrMap3DWidget' not in motor and 'SpectralField()' in motor
    assert 'self._motion.stop()' in field and 'not self._quiet' in field and 'self._motion.setInterval(67)' in field
    ast.parse(motor); ast.parse(field)
