import pytest


def test_material_card_geometry(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen')
    monkeypatch.setenv('SYNTH_TAXONOMY_LAYOUT','holy_grail')
    pytest.importorskip('PyQt6.QtWidgets')
    from PyQt6.QtWidgets import QApplication, QWidget, QHBoxLayout
    from synth_prompt.ui.archetype_inventory import ArchetypeSlotCard
    from synth_prompt.ui.holy_grail_taxonomy import CARD_HEIGHT, PORTRAIT, set_card_width
    from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA
    app=QApplication.instance() or QApplication([])
    host=QWidget(); lay=QHBoxLayout(host)
    cards=[ArchetypeSlotCard(s,host) for s in BUILTIN_TAXA[:3]]
    for c in cards: lay.addWidget(c)
    host.show()
    for width in (200,244):
        for c in cards: set_card_width(c,width)
        for tokens in ({'is_light':True},{'is_light':False},{'id':'poiesis','is_light':False}):
            for c in cards: c.apply_skin_tokens(tokens)
            for chosen in cards:
                for c in cards: c.set_selected(c is chosen)
                app.processEvents()
                for c in cards:
                    assert c.width()==width and c.height()==CARD_HEIGHT
                    assert c.minimumWidth()==c.maximumWidth()==width
                    assert c.portrait_lbl.width()==PORTRAIT
                    displayed = c.portrait_lbl.pixmap()
                    assert not displayed.isNull()
                    # Qt may return a DPR=1 copy from QLabel.pixmap().
                    assert abs(displayed.width() / displayed.devicePixelRatio() - PORTRAIT) < 0.01
                    assert abs(displayed.height() / displayed.devicePixelRatio() - PORTRAIT) < 0.01
                    source = c._hg_material_portrait_source
                    assert not source.isNull()
                    assert source.width() == source.height() == PORTRAIT * 2
                    assert source.devicePixelRatio() == 2
                    assert source.deviceIndependentSize().width() == PORTRAIT
                    assert source.deviceIndependentSize().height() == PORTRAIT
                    # Check every vertical boundary, not just the first overlap.
                    assert c.layout().minimumSize().height() <= c.height()
                    rows = (c.kingdom_lbl, c.portrait_lbl, c.name_lbl,
                            c.sub_lbl, c.copy_prompt_btn)
                    assert all(w.isVisible() for w in rows)
                    for previous, following in zip(rows, rows[1:]):
                        assert following.geometry().top() > previous.geometry().bottom(), (
                            c.spec.id, previous.geometry(), following.geometry())
                    assert rows[0].geometry().top() >= 0
                    assert rows[-1].geometry().bottom() < c.height()
                    assert c.dna_lbl.isHidden()
    host.close()
