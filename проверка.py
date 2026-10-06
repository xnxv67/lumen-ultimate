"""
Проверка: работают ли твики на этой машине?

Запуск ОТ АДМИНИСТРАТОРА:
    powershell -Command "Start-Process python -ArgumentList 'проверка.py' -Verb RunAs"

Скрипт ничего не применяет. Только читает и пишет в тестовый
ключ, чтобы проверить права, потом удаляет его.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import reg


def line(t):
    print(t)
    print("-" * 60)


line("ПРОВЕРКА ПРАВ")
print(f"Права на запись HKLM : {reg.is_writable()}")

# тестовая запись
ok_lm = reg.set_value(r"HKLM:SOFTWARE\LumenTest", "v", 1, "DWord")
print(f"Запись в HKLM       : {'ОК' if ok_lm else 'ОТКАЗ'}")

ok_cu = reg.set_value(r"HKCU:Software\LumenTest", "v", 1, "DWord")
print(f"Запись в HKCU       : {'ОК' if ok_cu else 'ОТКАЗ'}")
if ok_cu:
    reg.delete_value(r"HKCU:Software\LumenTest", "v")

line("ЧТО УЖЕ НАСТРОЕНО")
from core import nvidia_profiles as np
from core import nvidia_tweaks as nv

card = np.first_nvidia()
if not card:
    print("NVIDIA не найдена")
else:
    print(f"Карта: {card['name']}  {card['vram_mb'] // 1024} ГБ")

    cur = np._read_all(card["key"])
    active = {k: v for k, v in cur.items() if v is not None}
    if active:
        print("\nУже применено:")
        for k, v in active.items():
            print(f"   {k:30} = {v}")
    else:
        print("\nПока не применено ни одного параметра "
              "(заводские настройки)")

line("ГДЕ ЖИВУТ НАСТРОЙКИ")
print("HKLM\\SYSTEM\\CurrentControlSet\\Control\\Class\\"
      "{4d36e968-...}\\0000")
print("Открыть в regedit и посмотреть значения PowerMgt, PState,")
print("LowLatencyMode, HwSchMode")

line("ГОТОВО")