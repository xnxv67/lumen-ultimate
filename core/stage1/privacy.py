"""
core/stage1/privacy.py
Раздел 6 «Приватность»: телеметрия, отчёты об ошибках, история,
синхронизация, геолокация и разрешения приложений.

⚠ Разрешения приложений пишутся в ConsentStore. Это общий
переключатель «доступ к камере/микрофону для всех приложений»:
после него перестанут работать не только «шпионские», но и
Discord, OBS и Zoom. Поэтому они caution, а не safe, и вопрос
задаётся до записи.
"""

from ..tweak_spec import (
    Tweak, W, PS, RISK_SAFE, RISK_CAUTION, RISK_DANGER,
)

S = "privacy"

CONSENT = (r"HKLM:SOFTWARE\Microsoft\Windows\CurrentVersion"
           r"\CapabilityAccessManager\ConsentStore")


def _perm(tid, title, cap, short):
    return Tweak(
        id=tid,
        section=S,
        title=title,
        short=short,
        risk=RISK_CAUTION,
        writes=(W(CONSENT + "\\" + cap, "Value", "Deny", "String"),),
    )


TWEAKS = [
    Tweak(
        id="priv_diagtrack",
        section=S,
        title="Служба телеметрии остановлена",
        short="DiagTrack переводится в ручной запуск. Часть "
              "диагностических данных Windows перестаёт отправляться.",
        risk=RISK_CAUTION,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services\DiagTrack",
                  "Start", 4),),
        revert_writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Services"
                         r"\DiagTrack", "Start", 2),),
    ),
    Tweak(
        id="priv_ceip",
        section=S,
        title="Программа улучшения качества (CEIP) выключена",
        short="CEIPEnable=0. Windows перестаёт отправлять "
              "статистику использования.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\SqmClient\Windows",
                  "CEIPEnable", 0),),
    ),
    Tweak(
        id="priv_dotnet_telemetry",
        section=S,
        title="Телеметрия .NET CLI выключена",
        short="Переменная окружения DOTNET_CLI_TELEMETRY_OPTOUT=1 "
              "для текущего пользователя. Затрагивает только .NET CLI.",
        risk=RISK_SAFE,
        apply_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'DOTNET_CLI_TELEMETRY_OPTOUT','1','User')"),),
        revert_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'DOTNET_CLI_TELEMETRY_OPTOUT',$null,'User')"),),
    ),
    Tweak(
        id="priv_powershell_telemetry",
        section=S,
        title="Телеметрия PowerShell выключена",
        short="POWERSHELL_TELEMETRY_OPTOUT=1. PowerShell перестаёт "
              "отправлять данные об использовании команд.",
        risk=RISK_SAFE,
        apply_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'POWERSHELL_TELEMETRY_OPTOUT','1','User')"),),
        revert_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'POWERSHELL_TELEMETRY_OPTOUT',$null,'User')"),),
    ),
    Tweak(
        id="priv_vscode_telemetry",
        section=S,
        title="Телеметрия VS Code выключена",
        short="VSCODE_TELEMETRY_OPTOUT=1 для текущего пользователя. "
              "Если VS Code уже запущен, перезапусти его.",
        risk=RISK_SAFE,
        apply_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'VSCODE_TELEMETRY_OPTOUT','1','User')"),),
        revert_cmds=(PS(
            "[Environment]::SetEnvironmentVariable("
            "'VSCODE_TELEMETRY_OPTOUT',$null,'User')"),),
    ),
    Tweak(
        id="priv_webcam",
        section=S,
        title="Камера запрещена всем приложениям",
        short="ConsentStore webcam = Deny. Перестанут работать "
              "Discord, OBS, Zoom и камера в браузере. Это общий "
              "запрет, а не «для подозрительных».",
        risk=RISK_DANGER,
        writes=(W(CONSENT + r"\webcam", "Value", "Deny", "String"),),
    ),
    Tweak(
        id="priv_wer",
        section=S,
        title="Отчёты об ошибках Windows выключены",
        short="WER больше не собирает и не отправляет дампы. "
              "Минус: причину падения приложения будет труднее найти.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Microsoft\Windows\Windows Error "
                  r"Reporting", "Disabled", 1),),
    ),
    Tweak(
        id="priv_activity",
        section=S,
        title="История действий и её отправка выключены",
        short="PublishUserActivities, UploadUserActivities и "
              "EnableActivityFeed = 0. Хронология больше не ведётся.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
              "PublishUserActivities", 0),
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
              "UploadUserActivities", 0),
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
              "EnableActivityFeed", 0),
        ),
    ),
    Tweak(
        id="priv_setting_sync",
        section=S,
        title="Синхронизация настроек с облаком выключена",
        short="DisableSettingSync=1. Пароли и параметры перестают "
              "уезжать в учётную запись Microsoft.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\SettingSync",
              "DisableSettingSync", 1),
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\SettingSync",
              "DisableSettingSyncUserOverride", 1),
        ),
    ),
    Tweak(
        id="priv_location",
        section=S,
        title="Геолокация выключена",
        short="Политика DisableLocation и общий запрет в ConsentStore. "
              "Погода, карты и «найти устройство» перестанут "
              "определять местоположение.",
        risk=RISK_CAUTION,
        writes=(
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows"
              r"\LocationAndSensors", "DisableLocation", 1),
            W(CONSENT + r"\location", "Value", "Deny", "String"),
        ),
    ),
    Tweak(
        id="priv_tailored_ads",
        section=S,
        title="Рекламный идентификатор выключен",
        short="AdvertisingInfo\\Enabled=0. Приложения перестают "
              "получать персональный рекламный ID.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Software\Microsoft\Windows\CurrentVersion"
              r"\AdvertisingInfo", "Enabled", 0),
            W(r"HKCU:Software\Microsoft\Windows\CurrentVersion\Privacy",
              "TailoredExperiencesWithDiagnosticDataEnabled", 0),
        ),
    ),

    # ---------- разрешения приложений ----------
    _perm("priv_contacts", "Контакты: запрещено всем приложениям",
          "contacts",
          "Приложения больше не смогут читать список контактов."),
    _perm("priv_calendar", "Календарь: запрещено всем приложениям",
          "appointments",
          "Приложения больше не смогут читать календарь."),
    _perm("priv_documents", "Документы: запрещено всем приложениям",
          "documents",
          "Приложения больше не смогут читать папку документов."),
    _perm("priv_pictures", "Изображения: запрещено всем приложениям",
          "pictures",
          "Приложения больше не смогут читать папку изображений."),
    _perm("priv_radios", "Радио-устройства: запрещено всем приложениям",
          "radios",
          "Приложения не смогут управлять Bluetooth/Wi-Fi адаптерами."),
    _perm("priv_notifications", "Уведомления: запрещено всем приложениям",
          "userNotificationListener",
          "Приложения не смогут читать чужие уведомления."),
    _perm("priv_phone", "Звонки: запрещено всем приложениям",
          "phoneCall",
          "Приложения не смогут звонить и читать журнал звонков."),
    _perm("priv_email", "Почта: запрещено всем приложениям",
          "email",
          "Приложения не смогут читать почтовый ящик."),
]
