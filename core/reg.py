"""
core/reg.py
Общий тонкий слой над winreg для Ultimate-модулей.

Существует, чтобы nvidia_tweaks / bios_tweaks / ultimate_tweaks не тащили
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
    """'HKLM:SOFTWARE\\Foo' -> (HKEY_LOCAL_MACHINE, 'SOFTWARE\\Foo')"""
    if not HAS_WINREG or ":" not in path:
        return None, None
    prefix, subpath = path.split(":", 1)
    hive_name = _HIVES.get(prefix.strip().upper())
    if hive_name is None:
        return None, None
    return getattr(winreg, hive_name), subpath.lstrip("\\")


def hive_of(prefix: str):
    """'HKCU' -> HKEY_CURRENT_USER. None если неизвестно."""
    if not HAS_WINREG:
        return None
    return getattr(winreg, _HIVES.get(prefix.strip().upper(), ""), None)


def is_writable() -> bool:
    """Есть ли права на запись в HKLM."""
    if not HAS_WINREG:
        return False
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", 0, winreg.KEY_WRITE)
        winreg.CloseKey(k)
        return True
    except OSError:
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