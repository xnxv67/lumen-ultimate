"""
core/stage1/registry.py
Раздел 7 «Твики реестра».

⚠ LargeSystemCache и объединение служб в один svchost помечены
danger не для красоты. Первый на клиентской Windows отдаёт
системный кэш под файлы и ухудшает отзывчивость при нехватке
RAM; второй сваливает десятки служб в один процесс, и падение
одной тянет за собой остальные. Это не «ускорение по умолчанию».
"""

from ..tweak_spec import (
    Tweak, W, RISK_SAFE, RISK_CAUTION, RISK_DANGER,
)

S = "registry"
MM = r"HKLM:SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management"

TWEAKS = [
    Tweak(
        id="reg_win32_26",
        section=S,
        title="Win32PrioritySeparation = 0x26",
        short="Более длинный квант для активного окна: игра получает "
              "больше времени, фон — меньше. На ноутбуке может "
              "съедать батарею.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\PriorityControl",
                  "Win32PrioritySeparation", 0x26),),
    ),
    Tweak(
        id="reg_svchost_merge",
        section=S,
        title="Службы собраны в один svchost",
        short="SvcHostSplitThresholdInKB = максимум: Windows перестаёт "
              "разносить службы по процессам. Экономит память, но "
              "падение одной службы задевает соседние.",
        risk=RISK_DANGER,
        restart=True,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control",
                  "SvcHostSplitThresholdInKB", 0xFFFFFFFF),),
    ),
    Tweak(
        id="reg_ntfs_last_access",
        section=S,
        title="NTFS не обновляет время доступа",
        short="NtfsDisableLastAccessUpdate=1. Меньше записей к диску. "
              "Программы, которые ищут «недавно открытые» файлы по "
              "времени доступа, этого времени не увидят.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\FileSystem",
                  "NtfsDisableLastAccessUpdate", 1),),
    ),
    Tweak(
        id="reg_ntfs_8dot3",
        section=S,
        title="Короткие имена 8.3 не создаются",
        short="NtfsDisable8dot3NameCreation=1. Новые файлы не получают "
              "второе короткое имя. Старые программы, которым нужно "
              "имя вида PROGRA~1, могут не найти путь.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\FileSystem",
                  "NtfsDisable8dot3NameCreation", 1),),
    ),
    Tweak(
        id="reg_network_throttle",
        section=S,
        title="Сетевой троттлинг выключен",
        short="NetworkThrottlingIndex = 0xFFFFFFFF. Windows больше не "
              "придерживает сетевые пакеты при воспроизведении "
              "мультимедиа.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Microsoft\Windows NT\CurrentVersion"
                  r"\Multimedia\SystemProfile",
                  "NetworkThrottlingIndex", 0xFFFFFFFF),),
    ),
    Tweak(
        id="reg_large_cache",
        section=S,
        title="Large System Cache",
        short="Система держит больше файлового кэша. Противопоказано "
              "клиентской Windows: свободная RAM уходит под кэш, "
              "приложения начинают ждать диск.",
        risk=RISK_DANGER,
        restart=True,
        writes=(W(MM, "LargeSystemCache", 1),),
    ),
    Tweak(
        id="reg_responsiveness",
        section=S,
        title="SystemResponsiveness = 10",
        short="Мультимедиа-класс получает больше процессорного "
              "времени. Заводское значение — 20.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Microsoft\Windows NT\CurrentVersion"
                  r"\Multimedia\SystemProfile",
                  "SystemResponsiveness", 10),),
    ),
    Tweak(
        id="reg_power_throttling",
        section=S,
        title="Power Throttling выключен",
        short="Windows перестаёт ограничивать фоновые процессы по "
              "энергии. На ноутбуке это заметно сокращает время "
              "работы от батареи.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\Power"
                  r"\PowerThrottling", "PowerThrottlingOff", 1),),
    ),
    Tweak(
        id="reg_mouse_queue",
        section=S,
        title="Очередь мыши = 32",
        short="MouseDataQueueSize. Меньше буфер — ввод не ждёт "
              "накопления пакетов. Слишком малое значение может "
              "терять движение при высокой нагрузке.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services"
                  r"\mouclass\Parameters", "MouseDataQueueSize", 32),),
    ),
    Tweak(
        id="reg_keyboard_queue",
        section=S,
        title="Очередь клавиатуры = 32",
        short="KeyboardDataQueueSize. Аналогично очереди мыши: "
              "меньше задержка, меньше запас при пиковой нагрузке.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services"
                  r"\kbdclass\Parameters", "KeyboardDataQueueSize", 32),),
    ),
    Tweak(
        id="reg_wpbt",
        section=S,
        title="Сторонние программы из прошивки (WPBT) заблокированы",
        short="DisableWpbtExecution=1. Windows перестаёт выполнять "
              "исполняемые файлы, которые прошивка подсовывает при "
              "загрузке. На некоторых ноутбуках через WPBT ставится "
              "фирменное ПО — оно перестанет устанавливаться.",
        risk=RISK_SAFE,
        restart=True,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control"
                  r"\Session Manager", "DisableWpbtExecution", 1),),
    ),
]
