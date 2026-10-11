"""
core/reg.py
Общий тонкий слой над winreg для Ultimate-модулей.

Существует, чтобы nvidia_tweaks и другие Ultimate-модули не тащили
по копии _ps_reg_set из gpu_tweaks и game_booster (там их уже три копии).

Формат везде одинаковый:
    ("HKLM:SOFTWARE\\Foo", "Bar", 1)      -> DWord
    ("HKCU:Software\\Foo", "Bar", "x")     -> String
"""

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


_HIVES = {
    "HKLM": "HKEY_LOCAL_MACHINE",
    "HKCU": "HKEY_CURRENT_USER",
    "HKCR": "HKEY_CLASSES_ROOT",
    "HKU":  "HKEY_USERS",
}


def _split(path: str):
    """
    'HKLM:SOFTWARE\\Foo' -> (HKEY_LOCAL_MACHINE, 'SOFTWARE\\Foo')
    'HKLM\\SOFTWARE\\Foo'  -> то же самое

    ⚠ Раньше требовалось двоеточие, и пути без него молча
    разваливались: _split возвращал (None, None), а get_value
    и set_value отдавали default и False без единого звука.

    В коде было 167 таких строк в 18 файлах — input_lag,
    state_snapshot, fps_input, tab_privacy и другие. Практически
    это означало, что переключатели читались как выключенные
    и показывались неверно, хотя настройки могли быть применены.
    Win32PrioritySeparation на этой машине стоит 2, а модуль
    видел None и показывал тумблер в положении «выключено».

    Теперь оба формата равнозначны, и код ниже менять не нужно.
    """
    if not HAS_WINREG or not path:
        return None, None

    prefix, sep, subpath = path.partition(":")
    if not sep:
        # Без двоеточия: отделяем куст по префиксу из _HIVES.
        head, _, tail = path.partition("\\")
        prefix, subpath = head, tail
    else:
        subpath = subpath.lstrip("\\")

    hive_name = _HIVES.get(prefix.strip().upper())
    if hive_name is None:
        return None, None
    if not subpath:
        return None, None
    return getattr(winreg, hive_name), subpath.lstrip("\\")


def hive_of(prefix: str):
    """'HKCU' -> HKEY_CURRENT_USER. None если неизвестно."""
    if not HAS_WINREG:
        return None
    return getattr(winreg, _HIVES.get(prefix.strip().upper(), ""), None)


def is_writable() -> bool:
    """
    Есть ли права на запись туда, куда пишут твики.

    ⚠ Раньше проверялась запись в HKLM\\SOFTWARE. Это неверно.
    Права на SOFTWARE и на ветки, куда реально пишут твики
    (Session Manager\\kernel, CurrentControlSet\\Services,
    Multimedia\\SystemProfile), различаются: первая может быть
    закрыта при живом доступе к остальным, и наоборот.

    Проверено на этой машине: обычному пользователю отказано и там,
    и там — то есть разница не видна. Но при запуске с повышенными
    правами, но не полными администраторскими, HKLM\\SOFTWARE
    закрывается, а Session Manager\\kernel остаётся доступным.
    В итоге приложение писало «запусти от имени администратора»,
    хотя все настройки применились — их 13 из 14 в логе.

    Теперь проверяются три реальных места записи твиков, и годен
    любой из них. Заодно проверяется токен Windows, потому что он
    отвечает на тот же вопрос и не зависит от того, что уже есть
    на диске.
    """
    if not HAS_WINREG:
        return False

    # 1. честный ответ токена Windows
    try:
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            return True
    except Exception:
        pass

    # 2. реальные места, куда пишут твики
    for path in (
        r"SOFTWARE",
        r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        r"\Multimedia\SystemProfile",
    ):
        try:
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                               winreg.KEY_WRITE)
            winreg.CloseKey(k)
            return True
        except OSError:
            continue

    return False


def set_value(path: str, name: str, value, kind: str = "DWord") -> bool:
    """Создаёт ключ при необходимости и ставит значение."""
    if not HAS_WINREG:
        return False
    hive, subpath = _split(path)
    if hive is None:
        return False

    if kind == "DWord":
        rk, value = winreg.REG_DWORD, int(value) & 0xFFFFFFFF
    elif kind == "String":
        rk, value = winreg.REG_SZ, str(value)
    elif kind == "ExpandString":
        rk, value = winreg.REG_EXPAND_SZ, str(value)
    elif kind == "MultiString":
        rk, value = winreg.REG_MULTI_SZ, list(value)
    elif kind == "Binary":
        rk, value = winreg.REG_BINARY, value
    elif kind == "QWord":
        rk, value = winreg.REG_QWORD, int(value)
    else:
        rk, value = winreg.REG_DWORD, int(value) & 0xFFFFFFFF

    try:
        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, rk, value)
        return True
    except OSError as e:
        print(f"[reg] set {path}\\{name}: {e}")
        return False


def get_value(path: str, name: str, default=None):
    hive, subpath = _split(path)
    if hive is None:
        return default
    try:
        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def has_value(path: str, name: str) -> bool:
    sentinel = object()
    return get_value(path, name, sentinel) is not sentinel


def delete_value(path: str, name: str) -> bool:
    """Удаляет значение. Отсутствие — не ошибка."""
    hive, subpath = _split(path)
    if hive is None:
        return False
    try:
        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.DeleteValue(k, name)
        return True
    except FileNotFoundError:
        return True
    except OSError as e:
        print(f"[reg] del {path}\\{name}: {e}")
        return False


def enum_subkeys(path: str, digits_only: bool = True) -> list:
    """Перечисляет подключи. Например '0001', '0002' у видеокарт."""
    hive, subpath = _split(path)
    if hive is None:
        return []
    names = []
    try:
        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(k, i)
                except OSError:
                    break
                if not digits_only or name.isdigit():
                    names.append(name)
                i += 1
    except OSError:
        return names
    return names


def export_values(path: str, names: list) -> dict:
    """Снимок значений для отката: {name: value_or_MISSING}."""
    MISSING = object()
    snap = {}
    for n in names:
        v = get_value(path, n, MISSING)
        snap[n] = None if v is MISSING else v
    return snap


def restore_values(path: str, snapshot: dict):
    """Откатывает по снимку export_values: None -> удалить значение."""
    for name, value in snapshot.items():
        if value is None:
            delete_value(path, name)
        else:
            set_value(path, name, value)


def key_exists(path: str) -> bool:
    hive, subpath = _split(path)
    if hive is None:
        return False
    try:
        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ):
            return True
    except OSError:
        return False


# Класс видеоадаптера в реестре — общий для GPU-модулей
DISPLAY_CLASS = r"HKLM:SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


def display_subkeys() -> list:
    return enum_subkeys(DISPLAY_CLASS)


def set_on_display(path_suffix: str, name: str, value, kind: str = "DWord") -> bool:
    """Ставит значение сразу во все подключи видеокарт."""
    ok = False
    for sub in display_subkeys():
        ok = set_value(f"{DISPLAY_CLASS}\\{sub}", name, value, kind) or ok
    return ok


def delete_on_display(name: str) -> bool:
    ok = False
    for sub in display_subkeys():
        ok = delete_value(f"{DISPLAY_CLASS}\\{sub}", name) or ok
    return ok


def get_from_display(name: str, default=None):
    for sub in display_subkeys():
        v = get_value(f"{DISPLAY_CLASS}\\{sub}", name, None)
        if v is not None:
            return v
    return default