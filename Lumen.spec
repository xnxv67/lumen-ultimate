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
#
# ⚠ Тут была ошибка, найденная при финальной сборке.
# 1) Было (ROOT / "assets", "assets") — PyInstaller копировал
#    содержимое папки В dist/assets/assets/, а код ищет
#    BASE_DIR / "assets" / "icon.ico". Иконка и EmptyStandbyList
#    не находились: иконка в трее не появлялась, чистка standby
#    молча возвращала «файл не найден».
# 2) Починка через ("assets/icon.ico", "assets") — файлы вообще
#    не попали в dist.
#
# Правильно: кладём файлы в dist/assets/, как и ожидает код.
datas = [
    (str(ROOT / "assets" / "icon.ico"), "assets"),
    (str(ROOT / "assets" / "EmptyStandbyList.exe"), "assets"),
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
    # ⚠ PyInstaller 6 сам управляет уровнем запроса прав в манифесте.
    # Параметр manifest= только подставляет XML, а requestedExecutionLevel
    # перезаписывается по флагу uac_admin. Поэтому requireAdministrator
    # в Lumen.manifest игнорировался, и exe запускался как обычный
    # пользователь. uac_admin=True — единственный рабочий способ
    # получить UAC-запрос при старте.
    uac_admin=True,
    manifest="Lumen.manifest",   # DPI-awareness и compatibility
)

# ============================================================
# ПОСТ-СБОРКА: раскладываем assets рядом с exe
# ============================================================
# ⚠ PyInstaller при onefile-режиме кладёт datas во временную папку
# _MEI, а она удаляется при закрытии. Коду нужен реальный путь
# рядом с exe: BASE_DIR / "assets" / "icon.ico".
#
# Проверено на сборке 08.10.2026: и без этого шага, и с записью
# в datas файлы в dist не доезжали — иконка в трее не появлялась,
# а чистка standby возвращала «файл не найден».
import shutil
import os
from pathlib import Path as _P

_dist = _P(SPECPATH) / "dist"
_assets_src = _P(SPECPATH) / "assets"
_assets_dst = _dist / "assets"

_assets_dst.mkdir(parents=True, exist_ok=True)
for _f in ("icon.ico", "EmptyStandbyList.exe"):
    _src = _assets_src / _f
    if _src.exists():
        shutil.copy2(_src, _assets_dst / _f)
        print(f"[spec] скопирован assets/{_f}")
    else:
        print(f"[spec] ВНИМАНИЕ: нет assets/{_f}")


# ============================================================
# ПОСТ-СБОРКА: чистим папку данных в dist
# ============================================================
# ⚠ Зачем. Сборка не удаляет dist, поэтому папка данных от
# прошлой сборки остаётся и уезжает вместе с exe.
#
# Проверено на сборке 17.10.2026: в dist/данные_Ultimate были
# _ORIGINAL.json с 61 типом запуска служб, снимок «до первого
# запуска» с процессором и видеокартой, settings.json с
# onboarding_done=true и два лога.
#
# Что это значит для покупателя:
#   • create_original() видит чужой _ORIGINAL и не создаёт свой;
#   • create_snapshot() видит чужой before_first_launch и тоже
#     не создаёт свой;
#   • «Откатить всё» возвращает состояние машины сборщика;
#   • вводный экран не показывается, потому что onboarding_done.
#
# То есть программа с чужими данными внутри обещает откат, но
# откатывает не к той системе. Убираем папку целиком — при
# первом запуске программа создаст свою.
_data_dist = _dist / "данные_Ultimate"
if _data_dist.exists():
    shutil.rmtree(_data_dist)
    if _data_dist.exists():
        # ⚠ Добавлено. Раньше стояло ignore_errors=True, и при
        # запущенной программе удаление молча не срабатывало:
        # лог держит файл открытым, rmtree бросает исключение,
        # ignore_errors его глотает — и в dist остаётся папка с
        # чужими точками отката, которые уедут покупателю.
        # Проверено на машине пользователя: приложение было
        # запущено, папка выжила, сборка отчиталась об успехе.
        print()
        print("[spec] ОШИБКА: не удалось удалить папку данных из dist.")
        print("[spec] Почти всегда это значит, что Lumen сейчас "
              "запущен — он держит открытым свой лог.")
        print("[spec] Закрой Lumen и собери заново. Выпускать релиз "
              "с папкой данных нельзя: покупатель получит чужие "
              "точки отката.")
        print("[spec] Осталось внутри:")
        for _r, _d, _fs in os.walk(_data_dist):
            for _fn in _fs[:10]:
                print(f"[spec]   {_P(_r) / _fn}")
        raise SystemExit(1)
    print("[spec] удалена папка данных из dist — покупатель получит "
          "чистую, свои точки отката он создаст сам")
