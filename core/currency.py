"""
"""

import time
import requests


_cache = {
    "data": None,
    "timestamp": 0,
}
CACHE_TTL = 60 * 60  # 1 час


def get_rates() -> dict | None:
    """
    Возвращает словарь:
    {
        'USD': 92.5,
        'EUR': 100.3,
        'CNY': 12.8,
        'date': '2025-01-15',
    }
    При ошибке — None.
    """
    now = time.time()
    if _cache["data"] is not None and (now - _cache["timestamp"]) < CACHE_TTL:
        return _cache["data"]

    try:
        r = requests.get("https://www.cbr-xml-daily.ru/daily_json.js", timeout=5)
        data = r.json()

        valutes = data.get("Valute", {})

        def pick(code: str) -> float | None:
            v = valutes.get(code)
            if not v:
                return None
            # В JSON ЦБ значение за N единиц (обычно 1)
            return round(v["Value"] / v.get("Nominal", 1), 2)

        result = {
            "USD": pick("USD"),
            "EUR": pick("EUR"),
            "CNY": pick("CNY"),
            "date": data.get("Date", "")[:10],
        }

        _cache["data"] = result
        _cache["timestamp"] = now

        return result

    except Exception as e:
        print(f"[currency] Ошибка: {e}")
        return None


def format_rates(r: dict | None) -> str:
    """Форматирует в компактную строку."""
    if not r:
        return "💵 Курсы: —"

    parts = []
    if r.get("USD"):
        parts.append(f"$ {r['USD']}")
    if r.get("EUR"):
        parts.append(f"€ {r['EUR']}")
    if r.get("CNY"):
        parts.append(f"¥ {r['CNY']}")

    return "💵 " + "  •  ".join(parts) if parts else "💵 Курсы: —"
