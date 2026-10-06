"""
# - get_weather(city)  -> dict с температурой, описанием, ветром
# - Кэш на 15 минут, чтобы не спамить API
"""

import time
import requests


_cache = {
    "data": None,
    "timestamp": 0,
    "city": None,
}
CACHE_TTL = 15 * 60  # 15 минут


# Полный список: https://open-meteo.com/en/docs
WEATHER_CODES = {
    0:  ("Ясно",            "☀️"),
    1:  ("Малооблачно",     "🌤"),
    2:  ("Переменная облачность", "⛅"),
    3:  ("Пасмурно",        "☁️"),
    45: ("Туман",           "🌫"),
    48: ("Изморозь",        "🌫"),
    51: ("Морось слабая",   "🌦"),
    53: ("Морось",          "🌦"),
    55: ("Морось сильная",  "🌦"),
    61: ("Дождь слабый",    "🌧"),
    63: ("Дождь",           "🌧"),
    65: ("Дождь сильный",   "🌧"),
    71: ("Снег слабый",     "🌨"),
    73: ("Снег",            "🌨"),
    75: ("Снег сильный",    "❄️"),
    77: ("Снежная крупа",   "🌨"),
    80: ("Ливень слабый",   "🌦"),
    81: ("Ливень",          "🌧"),
    82: ("Ливень сильный",  "⛈"),
    85: ("Снегопад",        "🌨"),
    86: ("Снегопад сильный","❄️"),
    95: ("Гроза",           "⛈"),
    96: ("Гроза с градом",  "⛈"),
    99: ("Гроза с сильным градом", "⛈"),
}


def _geocode(city: str):
    """
    Ищет координаты города через open-meteo geocoding API.
    Возвращает (lat, lon, name) или None.
    """
    try:
        r = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "ru"},
            timeout=5,
        )
        data = r.json()
        results = data.get("results") or []
        if not results:
            return None
        first = results[0]
        return (
            first["latitude"],
            first["longitude"],
            first.get("name", city),
        )
    except Exception as e:
        print(f"[weather] Ошибка геокодинга: {e}")
        return None


def get_weather(city: str = "Москва") -> dict | None:
    """
    Возвращает словарь:
    {
        'temp': -3.5,          # температура °C
        'feels': -6.0,         # ощущается
        'desc': 'Ясно',        # текст
        'emoji': '☀️',
        'wind': 3.2,           # м/с
        'humidity': 78,        # %
        'city': 'Москва',
    }
    При ошибке — None.
    """
    now = time.time()
    if (
        _cache["data"] is not None
        and _cache["city"] == city
        and (now - _cache["timestamp"]) < CACHE_TTL
    ):
        return _cache["data"]

    coords = _geocode(city)
    if not coords:
        return None
    lat, lon, real_name = coords

    try:
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,"
                           "relative_humidity_2m,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=5,
        )
        data = r.json()
        current = data.get("current", {})

        code = current.get("weather_code", 0)
        desc, emoji = WEATHER_CODES.get(code, ("—", "❓"))

        result = {
            "temp": round(current.get("temperature_2m", 0), 1),
            "feels": round(current.get("apparent_temperature", 0), 1),
            "desc": desc,
            "emoji": emoji,
            "wind": round(current.get("wind_speed_10m", 0), 1),
            "humidity": int(current.get("relative_humidity_2m", 0)),
            "city": real_name,
        }

        _cache["data"] = result
        _cache["timestamp"] = now
        _cache["city"] = city

        return result

    except Exception as e:
        print(f"[weather] Ошибка запроса: {e}")
        return None


def format_weather(w: dict | None) -> str:
    """Форматирует данные в одну строку для карточки."""
    if not w:
        return "🌤 Погода: —"
    return f"{w['emoji']} {w['temp']:+.0f}°C, {w['desc']}"
