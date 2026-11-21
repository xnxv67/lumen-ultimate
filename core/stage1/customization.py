"""
core/stage1/customization.py
Раздел 3 «Кастомизация»: визуальные эффекты, реклама, подсказки,
залипание клавиш и сбор текста.

⚠ WallpaperQuality помечен caution: ключ читается не на каждой
сборке Windows. Если он не читается, движок откатит запись сам
и скажет об этом — «применилось» без проверки здесь не бывает.
"""

from ..tweak_spec import (
    Tweak, W, RISK_SAFE, RISK_CAUTION,
)

S = "customization"

CDM = r"HKCU:Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"

TWEAKS = [
    Tweak(
        id="cust_visual_fx",
        section=S,
        title="Визуальные эффекты выключены",
        short="Анимация окон и меню отключается. Интерфейс "
              "реагирует резче, но выглядит проще.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Software\Microsoft\Windows\CurrentVersion"
              r"\Explorer\VisualEffects", "VisualFXSetting", 2),
            W(r"HKCU:Control Panel\Desktop\WindowMetrics",
              "MinAnimate", "0"),
        ),
    ),
    Tweak(
        id="cust_wallpaper_quality",
        section=S,
        title="Качество фона снижено",
        short="WallpaperQuality=60 — Windows хранит фон с меньшим "
              "числом деталей. На части сборок ключ не читается, "
              "тогда движок откатит запись.",
        risk=RISK_CAUTION,
        writes=(W(r"HKCU:Control Panel\Desktop",
                  "WallpaperQuality", 60),),
    ),
    Tweak(
        id="cust_copilot",
        section=S,
        title="Copilot выключен",
        short="Политики WindowsCopilot и WindowsAI. Кнопка Copilot "
              "пропадает из панели задач.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:SOFTWARE\Policies\Microsoft\Windows"
              r"\WindowsCopilot", "TurnOffWindowsCopilot", 1),
            W(r"HKCU:SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
              "DisableAIDataAnalysis", 1),
        ),
    ),
    Tweak(
        id="cust_spotlight",
        section=S,
        title="Windows Spotlight выключен",
        short="Экран блокировки больше не подменяет обои "
              "рекламными подборками.",
        risk=RISK_SAFE,
        writes=(
            W(CDM, "RotatingLockScreenEnabled", 0),
            W(CDM, "RotatingLockScreenOverlayEnabled", 0),
        ),
    ),
    Tweak(
        id="cust_tailored",
        section=S,
        title="Подсказки и «рекомендации» выключены",
        short="Убирает всплывающие предложения в Пуске, "
              "параметрах и на экране блокировки.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Software\Microsoft\Windows\CurrentVersion\Privacy",
              "TailoredExperiencesWithDiagnosticDataEnabled", 0),
            W(CDM, "SystemPaneSuggestionsEnabled", 0),
            W(CDM, "SubscribedContent-338393Enabled", 0),
            W(CDM, "SubscribedContent-353694Enabled", 0),
            W(CDM, "SubscribedContent-353696Enabled", 0),
        ),
    ),
    Tweak(
        id="cust_sticky_keys",
        section=S,
        title="Залипание клавиш не предлагается",
        short="Отключает всплывающее окно залипания по Shift. "
              "Сама доступность не удаляется — её можно включить "
              "в параметрах.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Control Panel\Accessibility\StickyKeys",
              "Flags", "506", "String"),
        ),
    ),
    Tweak(
        id="cust_steps_recorder",
        section=S,
        title="Запись действий (UAR) выключена",
        short="Windows перестаёт записывать шаги для подсказок "
              "«как сделать». DisableUAR=1.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\AppCompat",
                  "DisableUAR", 1),),
    ),
    Tweak(
        id="cust_tipc",
        section=S,
        title="Сбор текстовых сообщений выключен",
        short="TIPC — сборщик ввода для улучшения раскладки. "
              "Отключается полностью.",
        risk=RISK_SAFE,
        writes=(W(r"HKCU:Software\Microsoft\Input\TIPC", "Enabled", 0),),
    ),
    Tweak(
        id="cust_feedback",
        section=S,
        title="Запросы отзывов выключены",
        short="Windows перестаёт спрашивать «как вам система?» "
              "и собирать периодические отзывы.",
        risk=RISK_SAFE,
        writes=(
            W(r"HKCU:Software\Microsoft\Siuf\Rules",
              "NumberOfSIUFInPeriod", 0),
            W(r"HKCU:Software\Microsoft\Siuf\Rules",
              "PeriodInNanoSeconds", 0),
        ),
    ),
    Tweak(
        id="cust_webview_search",
        section=S,
        title="Веб-подсказки в поиске Windows выключены",
        short="Политика DisableSearchBoxSuggestions. Поиск в Пуске "
              "работает, но не тянет результаты из интернета.",
        risk=RISK_SAFE,
        writes=(W(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\Explorer",
                  "DisableSearchBoxSuggestions", 1),),
    ),
    Tweak(
        id="cust_menu_delay",
        section=S,
        title="Задержка контекстного меню 100 мс",
        short="Меню правой кнопки появляется быстрее заводских "
              "400 мс. Слишком малое значение не ставим: меню "
              "начнёт открываться от случайного движения.",
        risk=RISK_SAFE,
        writes=(W(r"HKCU:Control Panel\Desktop",
                  "MenuShowDelay", "100", "String"),),
    ),
]
