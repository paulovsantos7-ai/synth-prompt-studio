from synth_prompt.ui.aesthetica import canonical_skin, studio_skins, polish_tokens, chrome_qss
from synth_prompt.ui.skin_manager import validate_skin_wcag_aa
from synth_prompt.ui.oklch_skin_engine import resolve_from_descriptor


def test_canonical_palette_and_contrast():
    skins = studio_skins()
    assert tuple(skins) == ("natura", "poiesis", "noir")
    for sid, desc in skins.items():
        assert not validate_skin_wcag_aa(desc)
        t = polish_tokens(resolve_from_descriptor(desc, high_contrast=True))
        assert t["border"] == desc.border
        assert "QMenuBar" in chrome_qss(t)


def test_legacy_skin_migration():
    assert canonical_skin("paper_daylight") == "noir"
    assert canonical_skin("cyber_glass") == "natura"
    assert canonical_skin("atelier_amber") == "poiesis"
    assert canonical_skin("unknown") == "natura"
    assert canonical_skin("poiesis") == "poiesis"
