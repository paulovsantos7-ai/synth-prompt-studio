"""Deterministic display mapping; not a measurement of AI quality."""
from __future__ import annotations

ORDER = ('rigor', 'listas', 'densidade', 'critica', 'pragmatismo', 'criatividade', 'seguranca', 'profundidade')
LABELS = ('Rigor', 'Listas', 'Densidade', 'Crítica', 'Pragmatismo', 'Criatividade', 'Segurança', 'Profundidade')

def normalize(knobs):
    return tuple(max(0, min(100, int(knobs.get(k, 0)))) for k in ORDER)

def drive_at(values, x):
    """Smooth interpolation through the eight channel centers, no overshoot."""
    u = max(0.0, min(7.0, float(x)*8.0 - 0.5))
    i = int(u)
    f = u-i
    f = f*f*(3.0-2.0*f)
    return ((1-f)*values[i] + f*values[min(i+1,7)])/100.0

def amplitude(drive):
    return 0.27 * max(0.0, min(1.0, drive)) ** 0.85

def channel_at(x):
    return max(0, min(7, int(x*8)))

def response_at(channel, drive, x):
    """Bounded localized response; amplitude grows monotonically with drive."""
    import math
    channel=max(0,min(7,int(channel)))
    d=max(0.,min(1.,float(drive)))
    x=max(0.,min(1.,float(x)))
    center=(channel+.5)/8.
    u=(x-center)/.115
    envelope=math.exp(-.5*u*u)
    taper=min(1.,x*24.,(1.-x)*24.)
    # One common baseline; slightly different frequencies evoke damped waves.
    return .29*d**.85*envelope*math.cos(u*(2.2+.12*channel))*taper
