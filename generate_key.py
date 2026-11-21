#!/usr/bin/env python3
"""
generate_key.py — генератор лицензионных ключей Lumen Ultimate.

Примеры:
    python generate_key.py
    python generate_key.py --count 10 --note "партия для Telegram"
    python generate_key.py --out license.key
    python generate_key.py --list
    python generate_key.py --check LUMEN-...-XXXXXXXX

Ключи складываются в keys.json рядом со скриптом. Файл keys.json —
это журнал выданных ключей, а не то, что нужно класть рядом с exe:
приложение проверяет подпись ключа офлайн и база ему не нужна.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.licensing import make_key, mask_key, validate_key  # noqa: E402

DEFAULT_DB = ROOT / "keys.json"


def load_db(path: Path) -> dict:
    if not path.exists():
        return {
            "format": 1,
            "edition": "ultimate",
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "keys": [],
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"Не удалось прочитать {path}: {e}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: ожидался JSON-объект")
    data.setdefault("format", 1)
    data.setdefault("edition", "ultimate")
    data.setdefault("keys", [])
    return data


def save_db(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Генератор ключей Lumen Ultimate",
    )
    parser.add_argument("--count", type=int, default=1,
                        help="сколько ключей создать (по умолчанию 1)")
    parser.add_argument("--note", default="",
                        help="комментарий к ключам (кому/когда выдан)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB,
                        help=f"база ключей (по умолчанию {DEFAULT_DB.name})")
    parser.add_argument("--out", type=Path,
                        help="куда записать первый ключ как license.key")
    parser.add_argument("--list", action="store_true",
                        help="показать выданные ключи")
    parser.add_argument("--check", metavar="KEY",
                        help="проверить формат и подпись ключа")
    args = parser.parse_args()

    if args.check:
        ok, reason = validate_key(args.check)
        print(f"{'OK' if ok else 'ОШИБКА'}: {reason}")
        return 0 if ok else 1

    data = load_db(args.db)

    if args.list:
        if not data["keys"]:
            print("Ключей пока нет.")
            return 0
        for item in data["keys"]:
            print(
                f"{item.get('key', '?')}  "
                f"{item.get('created', '')}  "
                f"{item.get('note', '')}"
            )
        print(f"Всего: {len(data['keys'])}")
        return 0

    count = max(1, args.count)
    generated = []
    for _ in range(count):
        key = make_key()
        data["keys"].append({
            "key": key,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "edition": "ultimate",
            "note": args.note,
        })
        generated.append(key)

    data["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    save_db(args.db, data)

    for key in generated:
        print(key)
    print(f"\nСохранено в {args.db} (всего ключей: {len(data['keys'])})")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generated[0] + "\n", encoding="utf-8")
        print(f"Файл лицензии: {args.out}")
        print(f"Ключ: {mask_key(generated[0])}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
