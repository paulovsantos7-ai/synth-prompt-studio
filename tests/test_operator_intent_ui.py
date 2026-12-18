import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pytest
pytest.importorskip('PyQt6')
from PyQt6.QtWidgets import QApplication, QWidget, QLineEdit
from synth_prompt.ui.synth_deck import KnobsAndListsTab

def test_intent_editor_roundtrip():
    app = QApplication.instance() or QApplication([])
    class Studio(QWidget):
        def __init__(self):
            super().__init__(); self.seed_input = QLineEdit(self)
        def recompile_prompt(self, auto_copy=False): pass
    studio = Studio(); deck = KnobsAndListsTab(studio)
    task = 'Hello | world\n' + 'a' * 1000
    deck.intent_edit.setPlainText(task)
    assert studio._operator_intent == task
    state = deck.export_state()
    deck.apply_knob_values({'rigor': 25})
    assert studio._operator_intent == task
    deck.import_state({})
    assert not studio._operator_intent
    deck.import_state(state)
    assert deck.intent_edit.toPlainText() == task
    assert studio._operator_intent == task
    deck.close(); studio.close()
