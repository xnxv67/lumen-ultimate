"""
core/stage1/security.py
Раздел 2 «Безопасность».

⚠ Три из пяти настроек здесь включают защиту, а не выключают.
Это сделано намеренно: «оптимизатор», который гасит AMSI и
митигации Spectre ради пары процентов, — не оптимизатор, а
способ получить чужой код в системе. Настройки можно выключить
обратно, но по умолчанию раздел делает систему защищённее.
"""

from ..tweak_spec import (
    Tweak, W, PS, RISK_SAFE, RISK_CAUTION, RISK_DANGER,
)

S = "security"

TWEAKS = [
    Tweak(
        id="sec_amsi",
        section=S,
        title="AMSI включён",
        short="Проверка скриптов PowerShell/VBS/JS перед выполнением. "
              "AmsiEnable=1 — это заводское поведение Windows.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Microsoft\Windows Script\Settings",
                  "AmsiEnable", 1),),
    ),
    Tweak(
        id="sec_spectre",
        section=S,
        title="Митигации Spectre v2 включены",
        short="FeatureSettingsOverride=0 и маска 0 — Windows применяет "
              "защиту от Spectre/Meltdown. Требует перезагрузки. "
              "На части старых CPU это заметно медленнее.",
        risk=RISK_CAUTION,
        restart=True,
        writes=(
            W(r"HKLM:SYSTEM\CurrentControlSet\Control\Session Manager"
              r"\Memory Management", "FeatureSettingsOverride", 0),
            W(r"HKLM:SYSTEM\CurrentControlSet\Control\Session Manager"
              r"\Memory Management", "FeatureSettingsOverrideMask", 0),
        ),
    ),
    Tweak(
        id="sec_hdcp",
        section=S,
        title="HDCP включён на видеокарте",
        short="Снимает обход защиты HDCP, если его кто-то поставил. "
              "Нужен для просмотра защищённого видео и части "
              "стриминговых сервисов.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SYSTEM\CurrentControlSet\Control\Class"
                  r"\{4d36e968-e325-11ce-bfc1-08002be10318}\%DISPLAY%",
                  "RMHdcpKeyglobZero", 0),),
    ),
    Tweak(
        id="sec_smartscreen",
        section=S,
        title="SmartScreen включён",
        short="Предупреждает о неизвестных программах и сайтах. "
              "Политика возвращает заводское поведение.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
              "EnableSmartScreen", 1),
            W(r"HKCU:Software\Microsoft\Windows\CurrentVersion\AppHost",
              "EnableWebContentEvaluation", 1),
        ),
    ),
    Tweak(
        id="sec_bitlocker",
        section=S,
        title="BitLocker: шифрование системного диска",
        short="Включает шифрование с защитой TPM и паролем "
              "восстановления. Пароль показывается один раз после "
              "включения — сохрани его. Без него при сбое TPM данные "
              "не восстановить.",
        risk=RISK_DANGER,
        admin=True,
        note="Шифрование идёт в фоне и может занять часы. "
             "Откат расшифровывает диск обратно.",
        apply_cmds=(
            PS(
                "$v = Get-BitLockerVolume -MountPoint $env:SystemDrive; "
                "if ($v.ProtectionStatus -ne 'On') { "
                "  $tpm = Get-Tpm; "
                "  if (-not $tpm.TpmPresent) { throw 'TPM не найден — "
                "BitLocker с TPM невозможен' } "
                "  Enable-BitLocker -MountPoint $env:SystemDrive "
                "-EncryptionMethod XtsAes256 -UsedSpaceOnly "
                "-TpmProtector -RecoveryPasswordProtector | Out-Null "
                "} "
                "$k = (Get-BitLockerVolume -MountPoint $env:SystemDrive)"
                ".KeyProtector | Where-Object "
                "{$_.KeyProtectorType -eq 'RecoveryPassword'} | "
                "Select-Object -First 1; "
                "$k.RecoveryPassword"
            ),
        ),
        revert_cmds=(
            PS("Disable-BitLocker -MountPoint $env:SystemDrive | "
               "Out-Null"),
        ),
    ),
]
