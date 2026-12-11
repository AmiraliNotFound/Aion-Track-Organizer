# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules

datas = [('D:/MUSICS/Aion-Track-Organizer/frontend/dist', 'frontend_dist')]
hiddenimports = ['anyio._backends._asyncio', 'backend.main', 'backend.apis', 'backend.tagger', 'backend.converter', 'backend.setup_binaries']
datas += collect_data_files('certifi')
hiddenimports += collect_submodules('uvicorn')
hiddenimports += collect_submodules('mutagen')


a = Analysis(
    ['launcher.py'],
    pathex=['D:/MUSICS/Aion-Track-Organizer'],
    binaries=[('D:/MUSICS/Aion-Track-Organizer/backend/bin/fpcalc.exe', 'backend/bin')],
    datas=datas,
    hiddenimports=hiddenimports,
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
    a.binaries,
    a.datas,
    [],
    name='Aion-Track-Organizer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
