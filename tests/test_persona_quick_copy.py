from dataclasses import replace
from types import SimpleNamespace
import pytest
from synth_prompt.core.engine import PromptConfig
from synth_prompt.core.persona_quick_copy import compile_card_prompt


def persona(name, rigor):
    return SimpleNamespace(id=name, system_directive=f'[ARQUÉTIPO: {name} | TÁXON: {name}] DIRETIVA_{name}', knobs={'rigor':rigor})


def session(spec):
    return PromptConfig(seed=spec.system_directive, explore_exploit=65, brutalism=85,
        rigor=90,density=80,agent_ids=(),phrase_ids=(),theme_name='Automático (persona)',
        implementation_type='__persona__', work_mode='solo',operator_intent='TAREFA_PRIVADA_A')


def test_card_baseline_isolated():
    a,b=persona('ALFA',95),persona('BETA',20)
    text,mode=compile_card_prompt(b,session=session(a))
    assert mode=='preset base' and 'DIRETIVA_BETA' in text
    assert 'DIRETIVA_ALFA' not in text and 'TAREFA_PRIVADA_A' not in text
    assert '20%' in text


def test_matching_session_and_xclip():
    a=persona('ALFA',95); cfg=session(a)
    text,mode=compile_card_prompt(a,session=cfg,xclip=True)
    assert mode=='sessão' and 'TAREFA_PRIVADA_A' in text
    assert 'xclip -selection clipboard -i' in text
    assert not cfg.xclip_diagnostics
    assert 'xclip -selection clipboard -i' not in compile_card_prompt(a,session=cfg,xclip=False)[0]


def test_empty_directive_fails():
    a=persona('ALFA',95);a.system_directive=' '
    with pytest.raises(ValueError):compile_card_prompt(a)


def test_card_quick_copy_button_does_not_activate(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    monkeypatch.setenv('SYNTH_TAXONOMY_LAYOUT','holy_grail')
    pytest.importorskip('PyQt6.QtWidgets')
    from PyQt6.QtWidgets import QApplication
    from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA
    from synth_prompt.ui.archetype_inventory import ArchetypeSlotCard
    from synth_prompt.ui.holy_grail_taxonomy import set_card_width, CARD_HEIGHT
    app=QApplication.instance() or QApplication([])
    card=ArchetypeSlotCard(BUILTIN_TAXA[0]); set_card_width(card,220)
    events=[]
    card.quick_copy_requested.connect(lambda spec:events.append(('copy',spec.id)))
    card.clicked.connect(lambda spec:events.append(('select',spec.id)))
    card.double_clicked.connect(lambda spec:events.append(('open',spec.id)))
    card.show();app.processEvents()
    card.copy_prompt_btn.click()
    assert events==[('copy',card.spec.id)]
    assert card.dna_lbl.isHidden() and card.copy_prompt_btn.isVisible()
    for light in (True,False):
        card.apply_skin_tokens({'is_light':light});card.set_selected(light);app.processEvents()
        assert card.width()==220 and card.height()==CARD_HEIGHT
        assert card.copy_prompt_btn.geometry().bottom() < card.height()
    card.set_copy_feedback(True,'preset base');assert card.copy_prompt_btn.text()=='Copiado'
    card.close()
