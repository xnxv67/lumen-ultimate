# -*- mode: python ; coding: utf-8 -*-
"""
Lumen.spec — PyInstaller конфиг для сборки Lumen ULTIMATE.

⚠ Это отдельная сборка, не связанная с Lumen Free.
   Другой .exe, другая папка данных (данные_Ultimate), другой лог.

Сборка: pyinstaller --clean --noconfirm Lumen.spec
Готовый EXE: dist/LumenUltimate.exe
"""

from pathlib import Path

block_cipher = None

# Корень проекта
ROOT = Path(SPECPATH)

# Файлы и папки которые надо положить рядом с EXE.
# PyInstaller кладёт их во временную _MEI-папку, но нам нужно,
# чтобы assets лежали рядом с exe и переживали перезапуск:
# пути к иконке и EmptyStandbyList.exe считаются от папки exe.
datas = [
    (str(ROOT / "assets"), "assets"),
]

# Модули которые PyInstaller иногда пропускает
hiddenimports = [
    "winreg",
    "ctypes",
    "ctypes.wintypes",
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
    "pypresence",
    "psutil",
]

# Модули которые надо ВЫКЛЮЧИТЬ (тянут лишние мегабайты)
excludes = [
    "tkinter",
    "matplotlib",
    "numpy",
    "pandas",
    "PIL",
    "scipy",
    "notebook",
    "IPython",
    "pytest",
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
    "PyQt6.QtWebEngine",
    "PyQt6.Qt3DCore",
    "PyQt6.QtMultimedia",
    "PyQt6.QtMultimediaWidgets",
    "PyQt6.QtQuick",
    "PyQt6.QtQml",
    "PyQt6.QtBluetooth",
    "PyQt6.QtDesigner",
    "PyQt6.QtHelp",
    "PyQt6.QtNetworkAuth",
    "PyQt6.QtNfc",
    "PyQt6.QtOpenGL",
    "PyQt6.QtOpenGLWidgets",
    "PyQt6.QtPdf",
    "PyQt6.QtPdfWidgets",
    "PyQt6.QtPositioning",
    "PyQt6.QtPrintSupport",
    "PyQt6.QtQuick3D",
    "PyQt6.QtQuickWidgets",
    "PyQt6.QtRemoteObjects",
    "PyQt6.QtSensors",
    "PyQt6.QtSerialPort",
    "PyQt6.QtSpatialAudio",
    "PyQt6.QtSql",
    "PyQt6.QtStateMachine",
    "PyQt6.QtSvg",
    "PyQt6.QtSvgWidgets",
    "PyQt6.QtTest",
    "PyQt6.QtTextToSpeech",
    "PyQt6.QtWebChannel",
    "PyQt6.QtWebSockets",
]


a = Analysis(
    ["launcher.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="LumenUltimate",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # без чёрного окна консоли
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "icon.ico") if (ROOT / "assets" / "icon.ico").exists() else None,
    manifest="Lumen.manifest",   # UAC манифест
)