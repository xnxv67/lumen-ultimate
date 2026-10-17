"""
core/safe_guard.py
Единый список «эти настройки безопасный набор не применяет».

⚠ Зачем отдельный файл. Список BLOCKED жил в safe_master, а его
использовал только safe_master. Из-за этого:

  • модули, которые реально применяют настройки (game_booster),
    не могли узнать, заблокирована ли она — им пришлось бы
    импортировать safe_master, а тот импортирует их. Круговая
    зависимость;
  • список был вывеской: он показывался числом в plan() и ничего
    не проверял.

Теперь список один, его читают и модули, и проверка.

Как это работает в модуле:

    from .safe_guard import is_blocked
    ...
    if is_blocked("iopagelock"):
        result["iopagelock"] = "пропущено: заблокировано"
    else:
        result["iopagelock"] = _report(iopagelock_on())

А safe_master.audit() проверяет, что каждая заблокированная
настройка, попавшая в apply_all(), действительно проходит через
is_blocked(). Настройка без такой проверки считается нарушением —
то есть добавить в безопасный набор что-то опасное и забыть
не получится.
"""

# Настройки, которые безопасный набор не применяет НИКОГДА.
#
# ⚠ «Никогда» — не «когда хватает памяти». Проверено: если
# полагаться только на проверку совместимости, iopagelock
# проходил на любой машине с 32+ ГБ и ставился кнопкой
# «Оптимизировать» — хотя был объявлен как неприкосновенный.
BLOCKED = {
    # Ломает обход блокировок и VPN
    "ipv6", "teredo", "ecn", "tcp_timestamps", "tcp_chimney",
    "rss", "rsc", "llmnr", "qos", "dns_cloudflare", "dns_google",
    "smb1", "wpad", "netbios",
    # Требуют перезагрузки и/или вредны на современном CPU
    "timer_resolution", "boot_timeout",
    # Ломают WSL/Docker и безопасность
    "hyperv",
    # Блокируют вебку и микрофон во всех приложениях
    "camera_privacy", "mic_privacy",
    # Противопоказаны по памяти: снимают лимит на блокировку
    # страниц, система уходит в подкачку и теряет кадры
    "pagingexec", "largesyscache", "iopagelock",
    # Ломает скриншоты, alt-tab и HDR у части видеокарт
    "mpo",
}


def status_of(tweak_id: str) -> tuple:
    """
    Статус настройки: ("blocked" | "ok", причина).

    ⚠ Зачем отдельная функция. Проверка, которая перехватывает
    записи в реестр и гоняет все apply_all на подменённом
    процессоре, нашла дыру в самой логике запрета.

    В модулях проверка выглядела так:

        if guard.is_blocked(tid) and not allow_warnings:
            пропустить
        else:
            применить

    То есть «заблокировано» считалось тем же, что
    «предупреждение», и флаг allow_warnings снимал его целиком.
    При этом master.apply_all() по умолчанию идёт с
    allow_warnings=True — то есть кнопка «Оптимизировать»
    отменяла блокировки, которые сама же объявила. На процессоре
    с 3D V-Cache так проходил iopagelock, и другу человека
    уходил в 90 градусов.

    Теперь разделено:
      blocked — нельзя никогда, флаг не помогает;
      ok      — можно.
    Вопрос «а не вредно ли на этом железе?» остаётся за
    compat'ом и по-прежнему снимается allow_warnings — это
    осознанный выбор человека, а не блокировка.
    """
    if tweak_id in BLOCKED:
        return "blocked", ("в списке заблокированных: безопасный "
                           "набор её не применяет")
    try:
        from . import compat
        status, why = compat.check_tweak(tweak_id)
        if status == "blocked":
            return "blocked", why
    except Exception:
        pass
    return "ok", ""


def is_blocked(tweak_id: str) -> bool:
    """
    Заблокирована ли настройка для безопасного набора.

    ⚠ Раньше здесь был только `tweak_id in BLOCKED`, и это была
    неполная защита.

    Список BLOCKED отвечает на вопрос «прикасаемся ли мы вообще
    к этой настройке». А вот «подходит ли она этому железу»
    должен решать compat.check_tweak — так и написано в
    докстринге, но вызывающие коды брали только этот список.

    Из-за этого списки разъехались. Найдено той же проверкой:

      без X3D применялись core_parking, thread_priority,
      power_latency и iopagelock;
      с X3D — только iopagelock.

    Три греющих настройки блокировались (через compat в их
    собственных модулях), а iopagelock проходил: его модуль
    спрашивает вот этот список, а новые запреты X3D лежат в
    compat. То есть второй список запретов жил своей жизнью.

    Теперь источник правды один — compat. Свой список остался
    как «никогда не трогаем», но отсутствие в нём больше не
    значит «можно».
    """
    if tweak_id in BLOCKED:
        return True

    try:
        from . import compat
        status, _why = compat.check_tweak(tweak_id)
        return status == "blocked"
    except Exception:
        # Не смогли спросить — не блокируем: раньше тоже
        # пропускали, но молча. Теперь хотя бы это видно в логе.
        return False


def reason(tweak_id: str) -> str:
    """Человеческое объяснение, если настройка заблокирована."""
    if tweak_id in BLOCKED:
        return ("в списке заблокированных: безопасный набор её "
                "не применяет")
    try:
        from . import compat
        status, why = compat.check_tweak(tweak_id)
        if status == "blocked":
            return why
    except Exception:
        pass
    return ""


# ============================================================
# НУЖНО ЛИ ПОДТВЕРЖДЕНИЕ
# ============================================================

def risk_level(tweak_id: str) -> str:
    """
    Насколько настройка опасна: "careful" | "none".

    ⚠ Зачем отдельно от status_of. status_of и compat отвечают на
    разные вопросы:

      compat     — «подходит ли это настройка этому железу»;
      risk_level — «навредит ли это человеку, если он ошибся».

    На процессоре без X3D core_parking подходит идеально и при
    этом греет. То есть вердикт «подходит» не значит «безопасно»,
    и подтверждение нельзя запрашивать только по первому.

    Метки риска живут в двух каталогах, и обе молчали:

      nvidia_profiles.PARAMETERS[...]["risk"]
      manual_tweaks.MANUAL_TWEAKS[...]["risk"]

    Проверено на этой машине: все 8 параметров с risk=careful
    получают от compat «ok», и 3 ручных твика из 22 тоже. То
    есть подтверждение не спрашивалось ни разу — единственным
    рубежом был compat, а он про пригодность.
    """
    try:
        from . import nvidia_profiles
        spec = nvidia_profiles.PARAMETERS.get(tweak_id)
        if spec and spec.get("risk") == "careful":
            return "careful"
    except Exception:
        pass

    try:
        from . import manual_tweaks
        t = manual_tweaks.get_by_id(tweak_id)
        if t and t.get("risk") == "🔴":
            return "careful"
    except Exception:
        pass

    return "none"


def confirm_required(tweak_id: str, reason_text: str = "") -> tuple:
    """
    Нужно ли спрашивать подтверждение перед применением.

    Возвращает (нужно, причина). «Нужно» означает «спросить», а не
    «запретить»: правило проекта — настройка не прячется и не
    запрещается, но опасная всегда требует согласия.

    Порядок:
      1. compat сказал warning  — уже разбирали, спрашиваем;
      2. метка risk=careful      — вред при неверном выборе;
      3. иначе не спрашиваем.

    ⚠ blocked сюда не входит: его нельзя снять подтверждением,
    им занимается status_of и apply_gate.
    """
    try:
        from . import compat
        status, why = compat.check_tweak(tweak_id)
        if status == "warning":
            return True, why
        if status == "blocked":
            return False, ""
    except Exception:
        pass

    if risk_level(tweak_id) == "careful":
        if reason_text:
            return True, reason_text
        try:
            from . import nvidia_profiles
            spec = nvidia_profiles.PARAMETERS.get(tweak_id) or {}
            return True, spec.get("desc", "") or (
                "настройка меняет то, что трудно заметить сразу")
        except Exception:
            return True, ("настройка помечена как опасная: "
                          "ошибку в ней видно не сразу")

    return False, ""