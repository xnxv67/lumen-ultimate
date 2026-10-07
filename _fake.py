"""
Ищет функции, которые всегда возвращают True независимо от результата.
Это ложный успех: интерфейс скажет «применено», а настройка не сработала.
"""
import io
import re
import os

out = []

for f in sorted(os.listdir("core")):
    if not f.endswith(".py"):
        continue
    s = io.open("core/" + f, encoding="utf-8").read()

    # функции с shell.run / _run, которые заканчиваются return True
    for m in re.finditer(
            r"def (\w+)\([^)]*\)[^:]*:\n((?:    .*\n|\n)+)", s):
        name, body = m.group(1), m.group(2)

        if not re.search(r"shell\.run|_run\(|powershell|subprocess", body):
            continue

        # последняя строка return True, а результат нигде не проверяется
        returns = re.findall(r"^\s+return (.+)$", body, re.M)
        if returns and returns[-1].strip() == "True":
            # проверяем, что внутри нет проверки ok
            if not re.search(r"\bok\b|returncode|if .*:\s*$", body):
                out.append(f"{f}:{name} — всегда return True")

out.append(f"НАЙДЕНО: {len(out)}")
for o in out:
    out.append("")

final = [out[0]] + out[1:]

with open("_fake.txt", "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print(f"найдено: {len(out)}")