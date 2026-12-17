# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['src/synth_prompt/__main__.py'],
    pathex=[],
    binaries=[],
    datas=[('src/synth_prompt/data', 'synth_prompt/data'), ('src/synth_prompt/ui/styles.qss', 'synth_prompt/ui'), ('src/synth_prompt/ui/skins', 'synth_prompt/ui/skins'), ('assets/icons', 'assets/icons')],
    hiddenimports=['PyQt6.sip', 'synth_prompt.ui.launcher'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='synth-prompt',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icons/synth-prompt.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='synth-prompt',
)
