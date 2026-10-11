"""Чинит «OK вслепую» в оставшихся модулях.

Безопасно: каждый файл проверяется ДО записи (ast.parse) и
результат проверяется ПОСЛЕ. Если хоть один файл сломался —
все изменения откатываются через git.

Вызовы берутся из фактического выражения, а не из имени функции:
    xxx_on(); result["k"] = "OK"
    -> result["k"] = _report(xxx_on())

Функции, которые ничего не возвращают, честно дадут
«нет данных» — это правильнее, чем «OK».
"""
import ast, pathlib, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вád\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вад\AppData\Local\Python\pythoncore-3.14-64\python.exe")
ROOT = pathlib.Path(r"C:\Users\Вад\Desktop\работа\Lumen Ultimate")
CORE = ROOT / "core"

# допускаем любое выравнивание перед ;
PAT = re.compile(r'^(?P<ind>\s*)(?P<call>[A-Za-z_]\w*)\(\);(?P<gap>\s*)'
                 r'result\["(?P<key>[^"]+)"\]\s*=\s*"OK"\s*$')

HELPER = '''def _report(value) -> str:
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


'''

targets, total = [], 0
for path in sorted(CORE.glob("*.py")):
    src = path.read_text(encoding="utf-8-sig")
    if "def _report(" in src:
        continue
    hits = sum(1 for ln in src.splitlines() if PAT.match(ln.rstrip("\n")))
    if hits:
        targets.append((path, src, hits))
        total += hits

print(f"модулей к правке: {len(targets)}, строк: {total}")
for path, _s, n in targets:
    print(f"  {path.name:28s} {n:3d}")

if "--dry" in sys.argv:
    sys.exit(0)

changed = []
try:
    for path, src, hits in targets:
        lines = src.splitlines(keepends=True)
        out, done = [], 0
        for line in lines:
            m = PAT.match(line.rstrip("\n"))
            if not m:
                out.append(line)
                continue
            ind, call, key = m.group("ind"), m.group("call"), m.group("key")
            out.append(f'{ind}result["{key}"] = _report({call}())\n')
            done += 1

        new_src = "".join(out)
        ast.parse(new_src)                      # ДО записи

        tree = ast.parse(new_src)
        pos = 0
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign)):
                pos = node.end_lineno
            else:
                break
        final_lines = new_src.splitlines(keepends=True)
        final_lines.insert(pos, HELPER)
        final = "".join(final_lines)

        ast.parse(final)
        assert final.count("def _report(") == 1, "дубль _report"
        path.write_text(final, encoding="utf-8")
        changed.append((path.name, done))

    # ПРОВЕРКА ПОСЛЕ ЗАПИСИ
    left = 0
    for path in sorted(CORE.glob("*.py")):
        left += sum(1 for ln in path.read_text(encoding="utf-8-sig").splitlines()
                    if PAT.match(ln.rstrip("\n")))
    if left:
        raise RuntimeError(f"осталось {left} мест")

    # импорт всех модулей
    code = ("import sys, pathlib, importlib, pkgutil;"
            f"sys.path.insert(0, r'{ROOT}');"
            "bad=0;"
            "pkg=importlib.import_module('core');"
            "[importlib.import_module(i.name) for i in "
            "pkgutil.walk_packages(pkg.__path__, 'core.')];"
            "print('core импортирован')")
    subprocess.run([sys.executable, "-c", code], check=True)

    for name, n in changed:
        print(f"  {name:28s} {n:3d}")
    print(f"\nитого исправлено: {sum(n for _x, n in changed)}")

except Exception as e:
    print("ОШИБКА:", e)
    print("откатываю все изменения...")
    for name, _n in changed:
        subprocess.run(["git", "checkout", "--", f"core/{name}"], cwd=str(ROOT))
    print("откат выполнен")
    sys.exit(1)