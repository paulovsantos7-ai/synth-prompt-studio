"""UI contract smoke: run with QT_QPA_PLATFORM=offscreen."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication, QWidget, QLineEdit
from synth_prompt.ui.synth_deck import KnobsAndListsTab, KNOB_SPECS

def test_modular_rack_ui_contract():
    app = QApplication.instance() or QApplication([])
    class Studio(QWidget):
        def __init__(self):
            super().__init__(); self.seed_input = QLineEdit(self)
        def recompile_prompt(self, auto_copy=False): pass
    studio = Studio(); deck = KnobsAndListsTab(studio)
    deck.resize(1100, 620); deck.show(); app.processEvents()
    assert len(deck.knobs) == 8 and len(deck._rack_modules) == 4
    assert deck.preview_lbl.isHidden()
    state = deck.export_state()
    deck.apply_knob_values({"rigor": 17})
    assert deck.knobs["rigor"].value() == 17
    assert dict(studio._persona_knobs)["rigor"] == 17
    deck.import_state(state)
    assert deck.export_state() == state
    assert deck.preview_lbl.toPlainText() == deck.build_synthesized_seed()
    for sid in ("natura", "poiesis", "noir"):
        deck.apply_skin_tokens({"id":sid,"is_light":sid=="noir","text":"#181818" if sid=="noir" else "#f3f5f4","muted":"#555555" if sid=="noir" else "#aabbbb"})
        app.processEvents()
        assert not deck.knobs["rigor"].grab().isNull()
        assert deck.export_state() == state
    deck.close(); studio.close()
