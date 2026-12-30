# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules

datas = [(os.path.join(SPECPATH, 'frontend', 'dist'), 'frontend_dist')]
_local_env = os.path.join(SPECPATH, 'backend', '.env')
if os.path.exists(_local_env):
    datas.append((_local_env, '.'))
hiddenimports = ['anyio._backends._asyncio', 'backend.main', 'backend.apis', 'backend.tagger', 'backend.converter', 'backend.setup_binaries', 'backend.scrapers', 'backend.resolver', 'backend.lyrics_engine', 'backend.fast_scanner']
datas += collect_data_files('certifi')
hiddenimports += collect_submodules('uvicorn')
hiddenimports += collect_submodules('mutagen')
hiddenimports += collect_submodules('backend.scrapers')
hiddenimports += collect_submodules('backend.resolver')


a = Analysis(
    ['launcher.py'],
    pathex=[SPECPATH],
    binaries=[
        (os.path.join(SPECPATH, 'backend', 'bin', 'fpcalc.exe'), 'backend/bin'),
        (os.path.join(SPECPATH, 'backend', 'bin', 'aion-scanner.exe'), 'backend/bin'),
    ],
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
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
