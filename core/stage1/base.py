"""
core/stage1/base.py
Раздел 1 «Базовое»: службы, фон, обновления, Game Mode, HAGS.

⚠ Здесь есть две настройки с пометкой danger, и это не
перестраховка. Отключение автообновлений и службы WaaSMedic
оставляет систему без исправлений безопасности. Windows после
этого выглядит рабочей — поэтому вред виден не сразу, а через
месяцы. Кнопка обязана спросить.
"""

from ..tweak_spec import (
    Tweak, W, D, RISK_SAFE, RISK_CAUTION, RISK_DANGER,
)

S = "base"

TWEAKS = [
    Tweak(
        id="base_maps",
        section=S,
        title="Карты (MapsBroker) не запускаются",
        short="Служба загружаемых карт переводится в ручной запуск. "
              "Приложение «Карты» перестанет обновлять карты в фоне.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\MapsBroker",
                  "Start", 4),),
        revert_writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\MapsBroker",
                         "Start", 3),),
    ),
    Tweak(
        id="base_delivery_opt",
        section=S,
        title="Оптимизация доставки: только HTTP",
        short="Запрещает обмен обновлениями между компьютерами "
              "(DODownloadMode=0). Обновления продолжат скачиваться "
              "с серверов Microsoft.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows"
                  r"\DeliveryOptimization", "DODownloadMode", 0),),
    ),
    Tweak(
        id="base_uwp_background",
        section=S,
        title="UWP-приложения не работают в фоне",
        short="Политика AppPrivacy. Уже запущенные приложения "
              "закроются после перезагрузки.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\AppPrivacy",
                  "LetAppsRunInBackground", 2),),
    ),
    Tweak(
        id="base_search_index",
        section=S,
        title="Индексация поиска выключена",
        short="Служба WSearch не запускается. Поиск в меню Пуск и "
              "проводнике станет медленнее, зато диск не индексируется.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\WSearch",
                  "Start", 4),),
        revert_writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\WSearch",
                         "Start", 2),),
    ),
    Tweak(
        id="base_sysmain",
        section=S,
        title="SysMain (Superfetch) выключен",
        short="Служба предзагрузки приложений останавливается. "
              "На SSD выигрыш незаметен, на HDD может стать хуже.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\SysMain",
                  "Start", 4),),
        revert_writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\SysMain",
                         "Start", 2),),
    ),
    Tweak(
        id="base_edge_preload",
        section=S,
        title="Edge не предзагружается в фоне",
        short="Политики StartupBoostEnabled и BackgroundModeEnabled. "
              "Сам браузер продолжает работать, когда его открыли.",
        risk=RISK_CAUTION,
        writes=(
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Edge",
              "StartupBoostEnabled", 0),
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Edge",
              "BackgroundModeEnabled", 0),
        ),
    ),
    Tweak(
        id="base_onedrive_autostart",
        section=S,
        title="OneDrive не стартует с Windows",
        short="Убирается только автозапуск. Файлы и сам OneDrive "
              "не удаляются, запустить можно вручную.",
        risk=RISK_CAUTION,
        deletes=(D(r"HKCU:Software\Microsoft\Windows\CurrentVersion\Run",
                   "OneDrive"),),
    ),
    Tweak(
        id="base_gamemode",
        section=S,
        title="Game Mode включён",
        short="Windows отдаёт приоритет игре и придерживает фоновые "
              "задачи. Настройка включена по умолчанию, здесь её "
              "можно вернуть после чужих «оптимизаций».",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Software\Microsoft\GameBar",
              "AutoGameModeEnabled", 1),
            W(r"HKCU:Software\Microsoft\GameBar",
              "AllowAutoGameMode", 1),
        ),
    ),
    Tweak(
        id="base_hags",
        section=S,
        title="Аппаратное планирование GPU (HAGS)",
        short="HwSchMode=2. Помогает не всем играм и не всем "
              "драйверам. Требует перезагрузки.",
        risk=RISK_CAUTION,
        restart=True,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                  "HwSchMode", 2),),
    ),
    Tweak(
        id="base_wu_no_auto",
        section=S,
        title="Автообновления Windows выключены",
        short="NoAutoUpdate=1. Система перестанет ставить исправления "
              "безопасности сама. Это не «ускорение», а отказ от "
              "заплаток — включай только осознанно.",
        risk=RISK_DANGER,
        note="Проверяй обновления вручную: «Параметры → Центр обновления».",
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows"
                  r"\WindowsUpdate\AU", "NoAutoUpdate", 1),),
    ),
    Tweak(
        id="base_waasmedic",
        section=S,
        title="Служба лечения обновлений (WaaSMedic) выключена",
        short="Служба, которая чинит сломанный Windows Update, больше "
              "не запускается. Если обновления сломаются, чинить "
              "придётся вручную.",
        risk=RISK_DANGER,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\WaaSMedicSvc",
                  "Start", 4),),
        revert_writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services"
                         r"\WaaSMedicSvc", "Start", 3),),
    ),
]
