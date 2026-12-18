"""Compile a persona without activating it or modifying the operator's workspace."""
from dataclasses import replace
from synth_prompt.core.engine import PromptConfig, compile_prompt

DEFAULT_KNOBS = {'rigor':75,'listas':90,'densidade':50,'critica':65,
                 'pragmatismo':85,'criatividade':45,'seguranca':70,'profundidade':75}


def compile_card_prompt(spec, *, session=None, model_name=None, xclip=False, registry=None):
    """Session must be supplied by the host for this exact persona ID.

    Ignore stale sessions if the current plugin directive no longer matches.
    Returns (compiled text, source), with no clipboard or GUI side effects.
    """
    directive = str(spec.system_directive).strip()
    if not directive:
        raise ValueError('Persona sem diretiva operacional.')
    if (isinstance(session, PromptConfig) and session.seed.strip().startswith(directive)
            and session.theme_name == 'Automático (persona)'):
        cfg = replace(session, xclip_diagnostics=bool(xclip))
        origin = 'sessão'
    else:
        knobs = DEFAULT_KNOBS | {k:int(v) for k,v in spec.knobs.items() if k in DEFAULT_KNOBS}
        cfg = PromptConfig(seed=directive, explore_exploit=65, brutalism=85,
                           rigor=knobs['rigor'], density=knobs['densidade'],
                           agent_ids=(), phrase_ids=(), model_name=model_name,
                           theme_name='Automático (persona)', implementation_type='__persona__',
                           work_mode='solo', persona_knobs=tuple(knobs.items()),
                           xclip_diagnostics=bool(xclip))
        origin = 'preset base'
    text = compile_prompt(cfg, registry=registry)
    if not text.strip():
        raise ValueError('O compilador retornou um prompt vazio.')
    return text, origin
