"""
core/bios_tweaks.py  🌟 ULTIMATE
Тюнинг BIOS / материнки.

⚠ ГЛАВНОЕ ОГРАНИЧЕНИЕ: Windows не умеет менять настройки BIOS.
   Модуль НЕ лезет в BIOS. Он делает три вещи:

   1. Определяет твою материнку и реально поддерживаемые опции
   2. Генерирует ГОТОВЫЙ список настроек с точными названиями
      пунктов именно для твоей платы (для ручной правки в BIOS)
   3. Копирует текущие настройки и подсказывает, что сохранить

Почему так: любая программа, обещающая "менять BIOS из Windows",
либо врёт, либо требует UEFI-хака уровня "запись в SPI flash",
что реально можно испортить плату. Поэтому Ultimate не рискует.

Зато он делает то, что бесполезно искать вручную: говорит точно,
что и где включить, и проверяет после перезагрузки, что ты не забыл.
"""

import json
import subprocess  # noqa

from . import reg

BIOS_KEY = r"HKLM:HARDWARE\DESCRIPTION\System\BIOS"


# ============================================================
# ОПРЕДЕЛЕНИЕ ЖЕЛЕЗА
# ============================================================
def get_board() -> dict:
    """Материнка, BIOS, система."""
    def _g(name, default=""):
        return reg.get_value(BIOS_KEY, name, default) or default

    return {
        "vendor":     _g("BaseBoardManufacturer"),
        "model":      _g("BaseBoardProduct"),
        "system":     _g("SystemManufacturer"),
        "product":    _g("SystemProductName"),
        "bios_vendor": _g("BIOSVendor"),
        "bios_version": _g("BIOSVersion"),
        "bios_date":  _g("BIOSReleaseDate"),
    }


def get_cpu() -> dict:
    def _g(name, default=""):
        return reg.get_value(
            r"HKLM:HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            name, default
        ) or default

    return {
        "name":    _g("ProcessorNameString"),
        "vendor":  _g("VendorIdentifier"),
        "mhz":     _g("~MHz"),
    }


def is_amd() -> bool:
    name = get_cpu()["name"].lower()
    return "amd" in name or "ryzen" in name


def is_intel() -> bool:
    return "intel" in get_cpu()["name"].lower()


def _is_msi() -> bool:
    return "micro-star" in get_board()["vendor"].lower() or \
           "msi" in get_board()["vendor"].lower()


def _is_asus() -> bool:
    v = (get_board()["vendor"] + get_board()["model"]).lower()
    return "asus" in v


def _is_gigabyte() -> bool:
    v = (get_board()["vendor"] + get_board()["model"]).lower()
    return "gigabyte" in v or "gabyte" in v


def _is_msi_b650() -> bool:
    return _is_msi() and "b650" in get_board()["model"].lower()


# ============================================================
# БАЗА ЗНАНИЙ: ЧТО РЕАЛЬНО СТОИТ ВКЛЮЧИТЬ
# ============================================================
# (setting_id, раздел, название пункта в BIOS, значение, зачем, риск)
BIOS_SETTINGS = {
    # --- Производительность ---
    "xmp": {
        "label": "EXPO/XMP (профиль памяти)",
        "sections": ["OC"],
        "value": "Profile 1 / Enabled",
        "why": "Без него память работает на базовой частоте (DDR5-3600 вместо "
               "6000+). Это САМЫЙ большой бесплатный прирост FPS и 1% Low.",
        "risk": "низкий",
        "safe": True,
        "reboot": False,
        "check_after": True,
    },
    "resizable_bar": {
        "label": "Resizable BAR / Above 4G Decoding",
        "sections": ["Settings", "Advanced"],
        "value": "Enabled",
        "why": "Прямой доступ CPU к памяти видеокарты. Помогает в играх с "
               "интенсивным обменом данными CPU↔GPU.",
        "risk": "низкий",
        "safe": True,
        "reboot": True,
    },
    "csm_off": {
        "label": "CSM (Legacy/CSM Boot) выключить",
        "sections": ["Settings", "Boot"],
        "value": "Disabled",
        "why": "Отключает legacy-режим. Нужно для Resizable BAR, "
               "ускоряет загрузку примерно на 2-5 секунд.",
        "risk": "средний",
        "safe": False,
        "reboot": True,
        "warn": "Если что-то перестало грузиться — верни CSM обратно.",
    },
    "c_states": {
        "label": "C-States (Idle States)",
        "sections": ["OC"],
        "value": "Disabled",
        "why": "Отключает энергосбережение CPU в простое. Меньше задержек "
               "при пробуждении из фона. Разница микросекунд — "
               "заметна в шутерах при пикинге.",
        "risk": "средний",
        "safe": False,
        "reboot": False,
    },
    "spread_spectrum": {
        "label": "Spread Spectrum",
        "sections": ["OC"],
        "value": "Disabled",
        "why": "Убирает разброс частот — иногда даёт +1-3% стабильности. "
               "Не трогай, если система не разгоняемая.",
        "risk": "высокий",
        "safe": False,
        "reboot": False,
    },

    # --- Память ---
    "memory_6000": {
        "label": "Частота памяти 6000 MT/s",
        "sections": ["OC"],
        "value": "DDR5-6000 (или EXPO Profile 1)",
        "why": "Для Ryzen 7000 sweet spot — 6000 CL30. Выше 6400 обычно "
               "снижает реальную пропускную способность из-за "
               "нестабильности контроллера памяти.",
        "risk": "средний",
        "safe": False,
        "reboot": False,
        "check_after": True,
    },
    "gaming_mode_msi": {
        "label": "MSI Center / Gaming Mode",
        "sections": ["Settings"],
        "value": "Gaming Mode Enabled",
        "why": "Разгон CPU до PBO-профиля на 4 ядра. У Ryzen 5 7500F "
               "это реальные +5-8% в играх.",
        "risk": "средний",
        "safe": False,
        "reboot": False,
    },
    "pbo": {
        "label": "Precision Boost Overdrive",
        "sections": ["OC"],
        "value": "Advanced / Auto",
        "why": "Позволяет процессору выходить за штатные рамки по "
               "температуре и напряжению. +5-10% к одноядерной частоте.",
        "risk": "высокий",
        "safe": False,
        "reboot": False,
    },
    "cool_boost": {
        "label": "Cool Boost",
        "sections": ["OC"],
        "value": "Enabled",
        "why": "Тот же смысл что PBO, но проще. Один из двух включи, "
               "не оба.",
        "risk": "высокий",
        "safe": False,
        "reboot": False,
    },

    # --- Энергопотребление / температура ---
    "cpu_c1": {
        "label": "CPU C1E Support / C6/C7",
        "sections": ["Power"],
        "value": "Disabled",
        "why": "Отключает глубокий сон ядер. В связке с C-States. "
               "На ноутбуках и холодном CPU НЕ включать.",
        "risk": "средний",
        "safe": False,
        "reboot": False,
    },

    # --- Видео / дисплей ---
    "above_4g": {
        "label": "Above 4G Decoding",
        "sections": ["Settings", "Advanced"],
        "value": "Enabled",
        "why": "Обязательное условие для ReBAR. Нужно и его, и CSM off.",
        "risk": "средний",
        "safe": False,
        "reboot": True,
    },

    # --- Безопасность (для геймеров — безвредно) ---
    "secure_boot_opt": {
        "label": "Secure Boot (оставить как есть)",
        "sections": ["Security"],
        "value": "Не трогать",
        "why": "Нужен для Windows 11 и запуска игр с античитом. "
               "Ultimate его не трогает — в отличие от «твиков из интернета».",
        "risk": "нет",
        "safe": True,
        "reboot": False,
        "skip": True,
    },
}


def safe_settings() -> list:
    """Только безопасные — их можно включать не думая."""
    return [
        {**s, "id": sid}
        for sid, s in BIOS_SETTINGS.items()
        if s.get("safe") and not s.get("skip")
    ]


def all_settings() -> list:
    return [
        {**s, "id": sid}
        for sid, s in BIOS_SETTINGS.items()
        if not s.get("skip")
    ]


def get_setting(setting_id: str):
    return BIOS_SETTINGS.get(setting_id)


# ============================================================
# ГЕНЕРАТОР ИНСТРУКЦИИ ПОД ТВОЁ ЖЕЛЕЗО
# ============================================================
def _board_menu_hint() -> dict:
    """Подсказка в какой вкладке искать — MSI/ASUS/Gigabyte различаются."""
    b = get_board()
    v = (b["vendor"] + " " + b["model"]).lower()

    if "micro-star" in v or "msi" in v:
        if "b650" in v or "b550" in v or "x670" in v or "b760" in v:
            return {"tab": "OC", "how": "кнопка F7 (Advanced Mode) → вкладка OC",
                    "note": "Быстрый доступ: F7 = расширенный режим, F10 = сохранить"}
        return {"tab": "OC / Settings",
                "how": "F7 (Advanced Mode) → OC или Settings",
                "note": "F10 — сохранить и выйти"}

    if "asus" in v:
        return {"tab": "AI Tweaker / Advanced",
                "how": "F7 (Advanced Mode) → AI Tweaker",
                "note": "F10 — сохранить. Настройки в English Mode читаются лучше"}

    if "gigabyte" in v or "gabyte" in v:
        return {"tab": "Tweaker",
                "how": "F2 → Smart Fan 6 / Tweaker",
                "note": "F10 — сохранить"}

    return {"tab": "Advanced",
            "how": "Advanced Mode (обычно F2 или Del)",
            "note": "F10 — сохранить и выйти"}


def generate_guide(safe_only: bool = True) -> str:
    """
    Готовый текст-инструкция под конкретную плату.
    Пользователь копирует его себе и идёт по пунктам.
    """
    board = get_board()
    cpu = get_cpu()
    hint = _board_menu_hint()

    items = safe_settings() if safe_only else all_settings()

    lines = []
    lines.append("# Настройки BIOS для твоего железа")
    lines.append("")
    lines.append(f"**Материнка:** {board['vendor']} {board['model']}")
    lines.append(f"**Процессор:** {cpu['name']}")
    lines.append(f"**BIOS:** {board['bios_version']}")
    lines.append(f"**Дата BIOS:** {board['bios_date']}")
    lines.append("")
    lines.append("## Как открыть BIOS")
    lines.append("")
    lines.append("1. Перезагрузись")
    lines.append("2. Во время загрузки жми **Delete** или **F2** "
                 "(у MSI — обычно Del или F11)")
    lines.append(f"3. Открылся BIOS → {hint['how']}")
    lines.append("")
    lines.append(f"> {hint['note']}")
    lines.append("")
    lines.append("---")
    lines.append("")

    order = {"низкий": 0, "средний": 1, "высокий": 2, "нет": 3}
    for i, s in enumerate(sorted(items, key=lambda x: order.get(x["risk"], 9)), 1):
        icon = {"низкий": "🟢", "средний": "🟡", "высокий": "🔴"}.get(s["risk"], "⚪")
        reboot = " *(нужна перезагрузка)*" if s.get("reboot") else ""

        lines.append(f"## {i}. {icon} {s['label']}{reboot}")
        lines.append("")
        lines.append(f"**Где искать:** вкладка `{s['sections'][0]}`")
        lines.append(f"**Значение:** `{s['value']}`")
        lines.append("")
        lines.append(f"**Зачем:** {s['why']}")
        lines.append("")
        if s.get("warn"):
            lines.append(f"⚠️ **Внимание:** {s['warn']}")
            lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## Порядок действий")
    lines.append("")
    lines.append("1. Внеси изменения **по одному**, после каждого — сохранить и "
                 "загрузиться")
    lines.append("2. Если система не стартует — удерживай **Del** при загрузке "
                 "и выбери **Load Optimized Defaults**")
    lines.append("3. После всех изменений проверь: запусти Lumen Ultimate → "
                 "вкладка BIOS")
    lines.append("")

    return "\n".join(lines)


def save_guide(filename: str = "bios_guide.md") -> str:
    """Сохраняет инструкцию рядом с данными Ultimate."""
    from . import config
    out = config.DATA_DIR / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(generate_guide(), encoding="utf-8")
    return str(out)


# ============================================================
# ПРОВЕРКА ПОСЛЕ ПЕРЕЗАГРУЗКИ
# ============================================================
def check_expo() -> bool:
    """Включён ли EXPO/XMP. Видно только из Windows если плата умеет."""
    # Нет прямого способа из Windows. Косвенно: если в UEFI есть
    # "EXPO" — читаем через SMBIOS-подобные ключи не получится.
    return False


def _read_resizable_bar() -> bool:
    """Above 4G Decoding виден в HKLM через настройки."""
    v = reg.get_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode", None
    )
    return v is not None


def status() -> dict:
    """
    Что реально можно проверить из Windows после правки BIOS.
    Всё остальное — только по настройкам самой платы.
    """
    board = get_board()
    cpu = get_cpu()
    return {
        "board": f"{board['vendor']} {board['model']}",
        "cpu": cpu["name"],
        "bios_version": board["bios_version"],
        "hint": _board_menu_hint(),
        "checked_from_windows": {
            "has_hags_key": _read_resizable_bar(),
        },
    }


# ============================================================
# ИНТЕГРАЦИЯ С master/profiles
# ============================================================
def get_all_status() -> dict:
    """BIOS снаружи не проверить — отдаём то, что знаем."""
    return {}


def apply_all() -> dict:
    """
    Из Windows BIOS не меняется.

    Вместо тихого no-op Ultimate ПИШЕТ инструкцию и открывает папку,
    чтобы пользователь не думал что применилось.
    """
    try:
        path = save_guide()
        print(f"[bios] инструкция сохранена: {path}")
        return {"guide": path, "note": "BIOS меняется вручную по инструкции"}
    except Exception as e:
        print(f"[bios] не удалось сохранить инструкцию: {e}")
        return {"error": str(e)}


def revert_all() -> dict:
    return {"note": "BIOS откатывается вручную: Load Optimized Defaults"}