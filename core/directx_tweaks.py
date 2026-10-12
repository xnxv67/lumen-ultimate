def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `xxx_on(); result["k"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


"""
core/directx_tweaks.py
D3D11/D3D12 Multithreaded, DXGKrnl, VSync, HW Acceleration.
"""

import subprocess  # noqa

from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            print(f"[dx] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[dx] {e}")
        return False


def _ps_reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        if type_ == "DWord":
            kind = winreg.REG_DWORD
            value = int(value) & 0xFFFFFFFF
        elif type_ == "String":
            kind = winreg.REG_SZ
            value = str(value)
        elif type_ == "Binary":
            kind = winreg.REG_BINARY
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[reg] Ошибка {path}\\{name}: {e}")
        return False


def _ps_reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[reg] Ошибка удаления {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


# #1. D3D11 / D3D12 Multithreaded
def d3d_mt_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\DirectX",
                 "D3D11_MULTITHREADED", 0)
    return v == 1


def d3d_mt_on():
    vals = [
        ("D3D12_ENABLE_UNSAFE_COMMAND_BUFFER_REUSE", 1),
        ("D3D12_ENABLE_RUNTIME_DRIVER_OPTIMIZATIONS", 1),
        ("D3D12_RESOURCE_ALIGNMENT", 1),
        ("D3D11_MULTITHREADED", 1),
        ("D3D12_MULTITHREADED", 1),
        ("D3D11_DEFERRED_CONTEXTS", 1),
        ("D3D12_DEFERRED_CONTEXTS", 1),
        ("D3D11_ALLOW_TILING", 1),
        ("D3D11_ENABLE_DYNAMIC_CODEGEN", 1),
        ("D3D12_ALLOW_TILING", 1),
        ("D3D12_CPU_PAGE_TABLE_ENABLED", 1),
        ("D3D12_HEAP_SERIALIZATION_ENABLED", 1),
        ("D3D12_MAP_HEAP_ALLOCATIONS", 1),
        ("D3D12_RESIDENCY_MANAGEMENT_ENABLED", 1),
    ]
    ok = False
    for name, val in vals:
        ok = _ps_reg_set(r"HKLM:\SOFTWARE\Microsoft\DirectX",
                         name, val) or ok
    return ok


def d3d_mt_off():
    vals = [
        "D3D12_ENABLE_UNSAFE_COMMAND_BUFFER_REUSE",
        "D3D12_ENABLE_RUNTIME_DRIVER_OPTIMIZATIONS",
        "D3D12_RESOURCE_ALIGNMENT",
        "D3D11_MULTITHREADED",
        "D3D12_MULTITHREADED",
        "D3D11_DEFERRED_CONTEXTS",
        "D3D12_DEFERRED_CONTEXTS",
        "D3D11_ALLOW_TILING",
        "D3D11_ENABLE_DYNAMIC_CODEGEN",
        "D3D12_ALLOW_TILING",
        "D3D12_CPU_PAGE_TABLE_ENABLED",
        "D3D12_HEAP_SERIALIZATION_ENABLED",
        "D3D12_MAP_HEAP_ALLOCATIONS",
        "D3D12_RESIDENCY_MANAGEMENT_ENABLED",
    ]
    ok = False
    for name in vals:
        ok = _ps_reg_del(r"HKLM:\SOFTWARE\Microsoft\DirectX", name) or ok
    return ok


# #2. DXGKrnl
def dxgkrnl_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\DXGKrnl",
                 "TdrResetFromTimeoutAsync", 0)
    return v == 1


def dxgkrnl_on():
    vals = [
        "CreateGdiPrimaryOnSlaveGPU",
        "DriverSupportsCddDwmInterop",
        "DxgkCddSyncDxAccess",
        "DxgkCddSyncGPUAccess",
        "DxgkCddWaitForVerticalBlankEvent",
        "DxgkCreateSwapChain",
        "DxgkFreeGpuVirtualAddress",
        "DxgkOpenSwapChain",
        "DxgkShareSwapChainObject",
        "DxgkWaitForVerticalBlankEvent",
        "DxgkWaitForVerticalBlankEvent2",
        "SwapChainBackBuffer",
        "TdrResetFromTimeoutAsync",
    ]
    ok = False
    for name in vals:
        ok = _ps_reg_set(
            r"HKLM:\SYSTEM\CurrentControlSet\Services\DXGKrnl",
            name, 1) or ok
    return ok


def dxgkrnl_off():
    vals = [
        "CreateGdiPrimaryOnSlaveGPU",
        "DriverSupportsCddDwmInterop",
        "DxgkCddSyncDxAccess",
        "DxgkCddSyncGPUAccess",
        "DxgkCddWaitForVerticalBlankEvent",
        "DxgkCreateSwapChain",
        "DxgkFreeGpuVirtualAddress",
        "DxgkOpenSwapChain",
        "DxgkShareSwapChainObject",
        "DxgkWaitForVerticalBlankEvent",
        "DxgkWaitForVerticalBlankEvent2",
        "SwapChainBackBuffer",
        "TdrResetFromTimeoutAsync",
    ]
    ok = False
    for name in vals:
        ok = _ps_reg_del(
            r"HKLM:\SYSTEM\CurrentControlSet\Services\DXGKrnl", name) or ok
    return ok


# #3. VSync OFF
def vsync_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Direct3D",
                 "FlipNoVsync", 0)
    return v == 1


def vsync_off():
    ok = bool(_ps_reg_set(r"HKLM:\SOFTWARE\Microsoft\Direct3D", "FlipNoVsync", 1))
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Wow6432Node\Microsoft\Direct3D",
        "FlipNoVsync", 1) or ok
    return ok


def vsync_on():
    ok = bool(_ps_reg_del(r"HKLM:\SOFTWARE\Microsoft\Direct3D", "FlipNoVsync"))
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Wow6432Node\Microsoft\Direct3D",
        "FlipNoVsync") or ok
    return ok


# #4. Hardware Acceleration
def hwaccel_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\DirectDraw",
                 "EmulationOnly", 1)
    return v == 0


def hwaccel_on():
    pairs = [
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "DisableDDSCAPSInDDSD", 0),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulationOnly", 0),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulatePointSprites", 0),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulateStateBlocks", 0),
        (r"HKLM:\SOFTWARE\Microsoft\Direct3D\Drivers", "ForceRgbRasterizer", 0),
        (r"HKLM:\SOFTWARE\Microsoft\DirectMusic", "DisableHWAcceleration", 0),
    ]
    ok = False
    for path, name, val in pairs:
        ok = _ps_reg_set(path, name, val) or ok
    return ok


def hwaccel_off():
    pairs = [
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "DisableDDSCAPSInDDSD"),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulationOnly"),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulatePointSprites"),
        (r"HKLM:\SOFTWARE\Microsoft\DirectDraw", "EmulateStateBlocks"),
        (r"HKLM:\SOFTWARE\Microsoft\Direct3D\Drivers", "ForceRgbRasterizer"),
        (r"HKLM:\SOFTWARE\Microsoft\DirectMusic", "DisableHWAcceleration"),
    ]
    ok = False
    for path, name in pairs:
        ok = _ps_reg_del(path, name) or ok
    return ok


def get_all_status() -> dict:
    try:
        return {
            "d3d_mt": d3d_mt_get(),
            "dxgkrnl": dxgkrnl_get(),
            "vsync_off": vsync_get(),
            "hwaccel": hwaccel_get(),
        }
    except Exception as e:
        print(f"[dx] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    result["d3d_mt"] = _report(d3d_mt_on())
    result["dxgkrnl"] = _report(dxgkrnl_on())
    result["vsync_off"] = _report(vsync_off())
    result["hwaccel"] = _report(hwaccel_on())
    return result


def revert_all() -> dict:
    result = {}
    result["d3d_mt"] = _report(d3d_mt_off())
    result["dxgkrnl"] = _report(dxgkrnl_off())
    result["vsync_off"] = _report(vsync_on())
    result["hwaccel"] = _report(hwaccel_off())
    return result