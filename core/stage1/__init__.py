"""
core/stage1/__init__.py
Каталог первого этапа: 11 разделов.

Разделение намеренное:

  • разделы 1, 2, 3, 6, 7 — декларативные твики (core.tweak_spec);
  • раздел 11 — задачи планировщика (core.task_manager);
  • разделы 4, 5, 8, 9, 10 — не «настройки», а работа со списками
    (пакеты, файлы, автозагрузка, устройства, звук). У них своя
    логика отката, поэтому подгонять их под реестровый движок
    было бы враньём.

Список SECTIONS — единственный источник порядка и названий для
интерфейса. Добавил раздел — он появился в UI сам.
"""

from . import base, security, customization, privacy, registry

SECTIONS = [
    {
        "id": "base", "emoji": "🧩", "title": "Базовое",
        "hint": "Службы, фон, обновления, Game Mode, HAGS.",
        "kind": "tweaks",
    },
    {
        "id": "security", "emoji": "🛡", "title": "Безопасность",
        "hint": "AMSI, Spectre, HDCP, SmartScreen, BitLocker. "
                "Раздел включает защиту, а не выключает.",
        "kind": "tweaks",
    },
    {
        "id": "customization", "emoji": "🎨", "title": "Кастомизация",
        "hint": "Визуальные эффекты, реклама, подсказки, залипание "
                "клавиш, задержка меню.",
        "kind": "tweaks",
    },
    {
        "id": "debloat", "emoji": "🗑", "title": "Выпиливание",
        "hint": "Установленные UWP-пакеты. Удаление необратимо, "
                "поэтому каждая строка спрашивает подтверждение.",
        "kind": "debloat",
    },
    {
        "id": "cleanup", "emoji": "🧹", "title": "Очистка",
        "hint": "Temp, эскизы, кэши обновлений, браузеров и "
                "инструментов разработчика. Файлы удаляются навсегда.",
        "kind": "cleanup",
    },
    {
        "id": "privacy", "emoji": "🔒", "title": "Приватность",
        "hint": "Телеметрия, WER, история, синхронизация, "
                "геолокация, разрешения приложений.",
        "kind": "tweaks",
    },
    {
        "id": "registry", "emoji": "🧷", "title": "Твики реестра",
        "hint": "Приоритеты, NTFS, сеть, очереди ввода, WPBT. "
                "Опасные помечены и спрашивают подтверждение.",
        "kind": "tweaks",
    },
    {
        "id": "background", "emoji": "🌙", "title": "Фоновая активность",
        "hint": "Автозагрузка Discord, Steam, Xbox, Edge, MSI и "
                "других. Отключение автозапуска обратимо.",
        "kind": "background",
    },
    {
        "id": "devices", "emoji": "🔌", "title": "Устройства",
        "hint": "USB, Ethernet, SATA, GPU, NVMe и MSI Mode через "
                "реестр PnP.",
        "kind": "devices",
    },
    {
        "id": "audio", "emoji": "🔊", "title": "Аудио",
        "hint": "Скрытие отключённых устройств, формат 24 бит / "
                "48 кГц, выбор микрофона по умолчанию.",
        "kind": "audio",
    },
    {
        "id": "tasks", "emoji": "⏰", "title": "Задачи",
        "hint": "Планировщик: Insider, карты, анализ, диагностика, "
                "автоопределение прокси. Каждая задача обратима.",
        "kind": "tasks",
    },
]

_SECTION_TWEAKS = {}
for _mod in (base, security, customization, privacy, registry):
    for _t in _mod.TWEAKS:
        if _t.section not in _SECTION_TWEAKS:
            _SECTION_TWEAKS[_t.section] = []
        _SECTION_TWEAKS[_t.section].append(_t)

_BY_ID = {t.id: t for group in _SECTION_TWEAKS.values() for t in group}


def all_tweaks() -> list:
    """Все декларативные твики в порядке разделов."""
    out = []
    for sec in SECTIONS:
        out.extend(_SECTION_TWEAKS.get(sec["id"], ()))
    return out


def tweaks_of(section_id: str) -> list:
    return list(_SECTION_TWEAKS.get(section_id, ()))


def get(tweak_id: str):
    return _BY_ID.get(tweak_id)


def section(section_id: str) -> dict:
    for sec in SECTIONS:
        if sec["id"] == section_id:
            return dict(sec)
    return {}


def count(section_id: str = "") -> int:
    if section_id:
        return len(tweaks_of(section_id))
    return len(_BY_ID)


def ids_of(section_id: str) -> list:
    return [t.id for t in tweaks_of(section_id)]
