"""
core/audio_manager.py
Раздел 10 «Аудио».

Что здесь есть и чего нет:

  • список устройств читается из MMDevices — это то же место,
    откуда его берёт панель «Звук»;
  • выбор устройства по умолчанию и формат 24 бит / 48 кГц идут
    через политику аудио Windows (IPolicyConfig). Это документировано
    не полностью, поэтому любая ошибка возвращается словами, а
    прежний формат сохраняется до изменения;
  • «скрыть отключённые» — это видимость устройства в системе,
    а не удаление. Вернуть можно той же кнопкой.

⚠ Формат меняется у конкретного устройства. Если драйвер его не
поддержит, Windows вернёт ошибку — и запись не останется
«наполовину применённой»: перед изменением сохраняется прежний
формат, при отказе он возвращается.
"""

import winreg

from . import backup_manager, ps, tweak_store


RENDER = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
CAPTURE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"

# Имена свойств MMDevices
P_FRIENDLY = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"
P_DESC = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"

STATE = {1: "active", 2: "disabled", 4: "unplugged", 8: "not_present"}


# ============================================================
# ЧТЕНИЕ
# ============================================================
def _value_str(key, name: str) -> str:
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return str(value)
    except OSError:
        return ""


def _endpoints(kind: str) -> list:
    base = RENDER if kind == "render" else CAPTURE
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            i = 0
            while True:
                try:
                    guid = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                full = base + "\\" + guid
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, full) as k:
                        try:
                            state, _ = winreg.QueryValueEx(k, "DeviceState")
                            state = int(state)
                        except OSError:
                            state = 0
                        props = full + r"\Properties"
                        name = ""
                        desc = ""
                        try:
                            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                                props) as p:
                                name = _value_str(p, P_FRIENDLY)
                                desc = _value_str(p, P_DESC)
                        except OSError:
                            pass
                        out.append({
                            "id": guid,
                            "kind": kind,
                            "name": name or desc or guid,
                            "desc": desc,
                            "state": STATE.get(state, "unknown"),
                            "state_code": state,
                            "active": state == 1,
                        })
                except OSError:
                    continue
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"[audio] чтение {kind}: {e}")
    out.sort(key=lambda d: (not d["active"], d["name"].lower()))
    return out


def list_devices() -> dict:
    return {
        "render": _endpoints("render"),
        "capture": _endpoints("capture"),
    }


def active_microphones() -> list:
    return [d for d in _endpoints("capture") if d["active"]]


def current_default_id() -> str:
    """
    Устройство по умолчанию.

    ⚠ Реестр не хранит «по умолчанию» одним полем: роль
    назначается через политику, и читать её без COM нельзя.
    Поэтому возвращается пустая строка, а интерфейс показывает
    выбор как «не прочитано», а не выдумывает активное.
    """
    return ""


# ============================================================
# ПОЛИТИКА АУДИО (IPolicyConfig)
# ============================================================
POLICY_PS = r'''
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class LumenAudio
{
    [ComImport, Guid("F8679F50-850A-41CF-9C72-430F290290C8"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPolicyConfig
    {
        [PreserveSig] int GetMixFormat(string id, out IntPtr fmt);
        [PreserveSig] int GetDeviceFormat(string id, bool def, out IntPtr fmt);
        [PreserveSig] int ResetDeviceFormat(string id);
        [PreserveSig] int SetDeviceFormat(string id, IntPtr endpoint, IntPtr mix);
        [PreserveSig] int GetProcessingPeriod(string id, bool def, out long a, out long b);
        [PreserveSig] int SetProcessingPeriod(string id, long p);
        [PreserveSig] int GetShareMode(string id, out IntPtr mode);
        [PreserveSig] int SetShareMode(string id, IntPtr mode);
        [PreserveSig] int GetPropertyValue(string id, IntPtr key, out IntPtr value);
        [PreserveSig] int SetPropertyValue(string id, IntPtr key, IntPtr value);
        [PreserveSig] int SetDefaultEndpoint(string id, int role);
        [PreserveSig] int SetEndpointVisibility(string id, int visible);
    }

    [ComImport, Guid("870af99c-171d-4f9e-af0d-e63df40c2bc9")]
    class CPolicyConfigClient { }

    [StructLayout(LayoutKind.Sequential, Pack = 1)]
    struct WAVEFORMATEX
    {
        public ushort wFormatTag;
        public ushort nChannels;
        public uint nSamplesPerSec;
        public uint nAvgBytesPerSec;
        public ushort nBlockAlign;
        public ushort wBitsPerSample;
        public ushort cbSize;
    }

    [StructLayout(LayoutKind.Sequential, Pack = 1)]
    struct WAVEFORMATEXTENSIBLE
    {
        public WAVEFORMATEX Format;
        public ushort wValidBitsPerSample;
        public uint dwChannelMask;
        public Guid SubFormat;
    }

    static IPolicyConfig Policy()
    {
        return (IPolicyConfig)new CPolicyConfigClient();
    }

    public static string SetDefault(string id, int role)
    {
        try { Policy().SetDefaultEndpoint(id, role); return "OK"; }
        catch (Exception e) { return "ERR " + e.Message; }
    }

    public static string SetVisible(string id, bool visible)
    {
        try { Policy().SetEndpointVisibility(id, visible ? 1 : 0); return "OK"; }
        catch (Exception e) { return "ERR " + e.Message; }
    }

    static byte[] Copy(IntPtr p, int n)
    {
        if (p == IntPtr.Zero) return new byte[0];
        byte[] b = new byte[n];
        Marshal.Copy(p, b, 0, n);
        return b;
    }

    public static string GetFormats(string id)
    {
        try
        {
            IntPtr ep, mix;
            var p = Policy();
            int a = p.GetDeviceFormat(id, false, out ep);
            int b = p.GetMixFormat(id, out mix);
            if (a != 0 && b != 0) return "ERR " + a + "/" + b;
            string eh = BitConverter.ToString(Copy(ep, 40)).Replace("-", "");
            string mh = BitConverter.ToString(Copy(mix, 40)).Replace("-", "");
            return "OK " + eh + " " + mh;
        }
        catch (Exception e) { return "ERR " + e.Message; }
    }

    static IntPtr MakeFormat(int rate, int bits)
    {
        var w = new WAVEFORMATEXTENSIBLE();
        w.Format.wFormatTag = 0xFFFE;
        w.Format.nChannels = 2;
        w.Format.nSamplesPerSec = (uint)rate;
        w.Format.wBitsPerSample = (ushort)bits;
        w.Format.nBlockAlign = (ushort)(2 * bits / 8);
        w.Format.nAvgBytesPerSec = (uint)(rate * w.Format.nBlockAlign);
        w.Format.cbSize = 22;
        w.wValidBitsPerSample = (ushort)bits;
        w.dwChannelMask = 3;
        w.SubFormat = new Guid("00000001-0000-0010-8000-00aa00389b71");
        IntPtr p = Marshal.AllocHGlobal(40);
        Marshal.StructureToPtr(w, p, false);
        return p;
    }

    static IntPtr FromHex(string hex)
    {
        if (String.IsNullOrEmpty(hex)) return IntPtr.Zero;
        byte[] b = new byte[hex.Length / 2];
        for (int i = 0; i < b.Length; i++)
            b[i] = Convert.ToByte(hex.Substring(i * 2, 2), 16);
        IntPtr p = Marshal.AllocHGlobal(b.Length);
        Marshal.Copy(b, 0, p, b.Length);
        return p;
    }

    public static string SetFormat(string id, int rate, int bits, string mixHex)
    {
        try
        {
            IntPtr mix = FromHex(mixHex);
            IntPtr ep = MakeFormat(rate, bits);
            int hr = Policy().SetDeviceFormat(id, ep, mix);
            Marshal.FreeHGlobal(ep);
            if (mix != IntPtr.Zero) Marshal.FreeHGlobal(mix);
            return hr == 0 ? "OK" : "ERR HR=" + hr;
        }
        catch (Exception e) { return "ERR " + e.Message; }
    }

    public static string SetFormatHex(string id, string endpointHex, string mixHex)
    {
        try
        {
            IntPtr ep = FromHex(endpointHex);
            IntPtr mix = FromHex(mixHex);
            int hr = Policy().SetDeviceFormat(id, ep, mix);
            if (ep != IntPtr.Zero) Marshal.FreeHGlobal(ep);
            if (mix != IntPtr.Zero) Marshal.FreeHGlobal(mix);
            return hr == 0 ? "OK" : "ERR HR=" + hr;
        }
        catch (Exception e) { return "ERR " + e.Message; }
    }
}
'@
'''


def _policy(code: str, timeout: int = 60) -> dict:
    return ps.run(POLICY_PS + code, timeout=timeout)


def _parse_formats(text: str):
    if not text.startswith("OK "):
        return None
    parts = text[3:].split()
    if len(parts) != 2:
        return None
    return parts[0], parts[1]


def set_default(device_id: str, role: int = 0) -> dict:
    """
    Сделать устройство устройством по умолчанию.

    role: 0 — обычное, 1 — мультимедиа, 2 — связь. По умолчанию
    назначаем все три: иначе игра и браузер могут выбрать разные
    выходы, и «не работает звук» выглядит случайным.
    """
    if not device_id:
        return {"ok": False, "reason": "Устройство не выбрано"}

    try:
        backup_manager.create_backup("Аудио: устройство по умолчанию")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    ids = "{" + device_id.strip("{}") + "}"
    errors = []
    for r in (0, 1, 2):
        res = _policy(
            f"LumenAudio.SetDefault('{ids}', {r})")
        if res["out"].strip() != "OK":
            errors.append(f"роль {r}: {res['out'] or res['err']}")
    if errors:
        return {"ok": False, "reason": "; ".join(errors[:2])}
    return {"ok": True, "reason": "Устройство назначено по умолчанию"}


def set_format(device_id: str, rate: int = 48000,
               bits: int = 24) -> dict:
    """
    Поставить формат 24 бит / 48 кГц (или другой из списка).

    ⚠ Перед изменением читается текущий формат. Если Windows
    откажет, прежний формат возвращается сразу, а не «когда-нибудь
    при откате».
    """
    if not device_id:
        return {"ok": False, "reason": "Устройство не выбрано"}
    if rate not in (44100, 48000, 96000, 192000):
        return {"ok": False, "reason": "Неподдерживаемая частота"}
    if bits not in (16, 24, 32):
        return {"ok": False, "reason": "Неподдерживаемая разрядность"}

    try:
        backup_manager.create_backup("Аудио: формат устройства")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    ids = "{" + device_id.strip("{}") + "}"
    got = _policy(f"LumenAudio.GetFormats('{ids}')")
    formats = _parse_formats(got["out"])
    if not formats:
        return {"ok": False,
                "reason": got["out"] or got["err"] or
                          "Windows не отдала текущий формат"}

    old_ep, mix = formats
    key = f"audiofmt::{device_id}"
    tweak_store.remember(key, {"endpoint": old_ep, "mix": mix,
                               "applied": False})

    res = _policy(
        f"LumenAudio.SetFormat('{ids}', {rate}, {bits}, '{mix}')")
    if res["out"].strip() != "OK":
        # сразу вернуть прежний формат
        _policy(f"LumenAudio.SetFormatHex('{ids}', '{old_ep}', '{mix}')")
        tweak_store.forget(key)
        return {"ok": False,
                "reason": res["out"] or res["err"] or
                          "Драйвер не принял формат"}

    data = tweak_store.recall(key)
    data["applied"] = True
    data["rate"] = rate
    data["bits"] = bits
    tweak_store.remember(key, data)
    return {"ok": True, "reason": f"Формат: {bits} бит / {rate} Гц"}


def revert_format(device_id: str) -> dict:
    key = f"audiofmt::{device_id}"
    mem = tweak_store.recall(key)
    if not mem:
        return {"ok": False, "reason": "Нет памяти о прежнем формате"}

    ids = "{" + device_id.strip("{}") + "}"
    res = _policy(
        f"LumenAudio.SetFormatHex('{ids}', '{mem['endpoint']}', "
        f"'{mem['mix']}')")
    if res["out"].strip() != "OK":
        return {"ok": False, "reason": res["out"] or res["err"]}
    tweak_store.forget(key)
    return {"ok": True}


def set_visible(device_id: str, visible: bool) -> dict:
    """Показать или скрыть устройство в системе."""
    if not device_id:
        return {"ok": False, "reason": "Устройство не выбрано"}
    ids = "{" + device_id.strip("{}") + "}"
    res = _policy(
        f"LumenAudio.SetVisible('{ids}', "
        f"{'$true' if visible else '$false'})")
    if res["out"].strip() != "OK":
        return {"ok": False, "reason": res["out"] or res["err"]}
    return {"ok": True}


def hide_disconnected(confirmed: bool = False) -> dict:
    """
    Скрыть в системе все неактивные устройства.

    ⚠ Это видимость, а не удаление: устройство вернётся, когда
    его снова подключат или когда нажмут «Показать».
    """
    if not confirmed:
        return {"ok": False, "skipped": True,
                "reason": "Нужно подтверждение: устройства пропадут "
                          "из списка «Звук»"}

    try:
        backup_manager.create_backup("Аудио: скрыть отключённые")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    hidden, errors = [], []
    for dev in list_devices()["render"] + list_devices()["capture"]:
        if dev["active"]:
            continue
        r = set_visible(dev["id"], False)
        if r.get("ok"):
            hidden.append(dev["id"])
        else:
            errors.append(dev["name"])

    if hidden:
        tweak_store.remember("audio::hidden", {
            "ids": hidden, "applied": True,
        })
    if errors:
        return {"ok": False,
                "reason": "Не удалось скрыть: " + ", ".join(errors[:3])}
    return {"ok": True, "hidden": len(hidden),
            "reason": f"Скрыто устройств: {len(hidden)}"}


def show_hidden() -> dict:
    """Вернуть видимость тем, кого скрыли мы."""
    mem = tweak_store.recall("audio::hidden")
    ids = mem.get("ids") or []
    if not ids:
        return {"ok": False, "reason": "Нет списка скрытых устройств"}
    bad = []
    for i in ids:
        r = set_visible(i, True)
        if not r.get("ok"):
            bad.append(i)
    if bad:
        return {"ok": False, "reason": f"Не вернулось устройств: {len(bad)}"}
    tweak_store.forget("audio::hidden")
    return {"ok": True, "reason": f"Возвращено устройств: {len(ids)}"}
