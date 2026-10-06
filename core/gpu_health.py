"""
core/gpu_health.py  🌟 ULTIMATE
Диагностика видеокарты через nvidia-smi.

⚠ Зачем это, если «у меня FPS нормально»:
   у другого человека может быть +40% потеря FPS из-за того, что
   карта перегревается и уходит в троттлинг, или в кадре памяти не
   хватает. Пользователь думает «программа плохая», а проблема в железе.

   Этот модуль находит такие вещи и говорит ПРАВДУ:
   «карта 95°C и сбрасывает частоты — это не твики, это охлаждение».

nvidia-smi входит в состав драйвера NVIDIA, поэтому доступен
на любой машине с картой NVIDIA без установки чего-либо.
"""

import subprocess
from typing import Optional

NVI_TIMEOUT = 8


def _smi(args: list) -> Optional[str]:
    """Вызывает nvidia-smi и возвращает вывод."""
    try:
        r = subprocess.run(
            ["nvidia-smi"] + args,
            capture_output=True, timeout=NVI_TIMEOUT,
        )
        if r.returncode != 0:
            return None
        return (r.stdout or b"").decode("utf-8", errors="ignore")
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


FIELDS = [
    "name",
    "driver_version",
    "temperature.gpu",
    "utilization.gpu",
    "utilization.memory",
    "memory.used",
    "memory.total",
    "power.draw",
    "power.limit",
    "clocks.gr",
    "clocks.max.gr",
    "clocks.mem",
]


def read() -> dict:
    """Текущее состояние карты. Пустой словарь если нет NVIDIA."""
    out = _smi([
        f"--query-gpu={','.join(FIELDS)}",
        "--format=csv,noheader,nounits",
    ])
    if not out:
        return {}

    line = out.strip().split("\n")[0]
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < len(FIELDS):
        return {}

    def num(v):
        try:
            return float(v)
        except (ValueError, TypeError):
            return None

    d = {
        "name": parts[0],
        "driver": parts[1],
        "temp": num(parts[2]),
        "usage": num(parts[3]),
        "mem_usage": num(parts[4]),
        "vram_used": num(parts[5]),
        "vram_total": num(parts[6]),
        "power": num(parts[7]),
        "power_limit": num(parts[8]),
        "clock_gr": num(parts[9]),
        "clock_max": num(parts[10]),
        "clock_mem": num(parts[11]),
    }
    return d


def diagnose() -> dict:
    """
    Полная проверка карты.

    Возвращает список проблем. Пустой список = всё в порядке.
    Каждая проблема: {level, title, why, fix}
    """
    g = read()
    if not g:
        return {"ok": False, "problems": [], "gpus": 0}

    problems = []

    # 1. Перегрев — самая частая причина тихих потерь FPS
    if g["temp"] is not None and g["temp"] >= 85:
        problems.append({
            "level": "bad",
            "title": f"Видеокарта горячая — {g['temp']:.0f}°C",
            "why": "При такой температуре карта снижает частоты, чтобы "
                   "не сломаться. Игра выдаёт меньше FPS, чем могла бы.",
            "fix": "Почисти вентиляторы и корпус от пыли. Проверь, "
                   "что вентиляторы карты вообще крутятся.",
        })
    elif g["temp"] is not None and g["temp"] >= 80:
        problems.append({
            "level": "warn",
            "title": f"Температура на грани — {g['temp']:.0f}°C",
            "why": "Выше 80°C карта начинает снижать частоты.",
            "fix": "Подумай о продуве корпуса или смене термопасты.",
        })

    # 2. Троттлинг: реальная частота сильно ниже максимальной
    if (g["clock_gr"] and g["clock_max"] and g["usage"] and g["usage"] > 30):
        ratio = g["clock_gr"] / g["clock_max"]
        if ratio < 0.75:
            problems.append({
                "level": "warn",
                "title": "Карта сбрасывает частоты под нагрузкой",
                "why": f"Сейчас {g['clock_gr']:.0f} МГц из возможных "
                       f"{g['clock_max']:.0f} МГц. Это троттлинг.",
                "fix": "Чаще всего виноват перегрев или нехватка питания.",
            })

    # 3. VRAM кончается
    if g["vram_total"] and g["vram_used"]:
        used_pct = g["vram_used"] / g["vram_total"] * 100
        if used_pct >= 95:
            problems.append({
                "level": "bad",
                "title": f"Видеопамять занята на {used_pct:.0f}%",
                "why": "Карте не хватает VRAM. Игра подгружает текстуры "
                       "ниже качества или начинает подвисать.",
                "fix": "Закрой браузер и лишние программы. В игре снизь "
                       "качество текстур на ступень.",
            })
        elif used_pct >= 85:
            problems.append({
                "level": "warn",
                "title": f"Видеопамять занята на {used_pct:.0f}%",
                "why": "Мало запаса VRAM. Игра может начать подвисать.",
                "fix": "Освободи память видеокарты.",
            })

    # 4. Драйвер старый
    if g.get("driver"):
        problems.extend(_check_driver(g["driver"], g["name"]))

    return {"ok": True, "problems": problems, "gpu": g}


def _check_driver(driver: str, gpu_name: str) -> list:
    """
    Проверяет версию драйвера.

    Точную «новую версию» узнать нельзя без интернета, поэтому
    сравниваем с нижней границей: драйверы 2022 года и старше
    на картах 2023+ почти всегда дают прирост.
    """
    try:
        major = int(str(driver).split(".")[0])
    except (ValueError, IndexError):
        return []

    # Начиная с 5xx идёт новая нумерация (R525+)
    new_style = major >= 500
    year_est = 2022 if not new_style else (2022 + (major - 525) // 60)

    out = []
    if year_est <= 2022:
        out.append({
            "level": "warn",
            "title": f"Драйвер старый — {driver}",
            "why": "Свежие драйверы NVIDIA дают прирост FPS и исправляют "
                   "микрофризы. Редко бывает наоборот.",
            "fix": "Скачай свежий драйвер с nvidia.com, выбери «Чистая "
                   "установка».",
        })
    return out


def clear_cache():
    pass