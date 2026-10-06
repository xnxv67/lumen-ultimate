"""
ui/task_runner.py  🌟 ULTIMATE
Общий помощник для тяжёлых операций.

Проблема: почти каждая вкладка применяет твики прямо в GUI-потоке.
Пока крутится реестр, powercfg и netsh — окно «Не отвечает» по 15–30
секунд. Пользователь думает, что программа зависла.

Решение: одна функция run_task(), которая выполняет работу в потоке
и показывает прогресс. Все вкладки используют её вместо прямых вызовов.
"""

from PyQt6.QtCore import QThread, QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import QProgressDialog, QMessageBox, QApplication
from PyQt6.QtCore import Qt


class _Task(QObject):
    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, func, progress_cb=None):
        super().__init__()
        self._func = func
        self._cb = progress_cb

    def run(self):
        try:
            result = self._func(self._cb) if self._cb else self._func()
            self.finished.emit(result)
        except Exception as e:
            self.failed.emit(str(e))


# живое состояние потоков, чтобы GC не убил
_alive = []


def run_task(parent, func, title="Выполняю...", cancellable=False,
            progress_cb=None, on_done=None):
    """
    Выполняет func() в фоновом потоке, показывает прогресс.

    func          — функция без аргументов (или с progress_cb)
    title         — текст на прогресс-диалоге
    on_done       — callback(result) в главном потоке
    """
    if not progress_cb and _accepts_arg(func):
        # функция сама просит колбэк прогресса
        task = _Task(lambda cb: func(cb), None)
    else:
        task = _Task(func, progress_cb)

    thread = QThread(parent)
    task.moveToThread(thread)

    prog = None
    if cancellable:
        prog = QProgressDialog(title, "Отмена", 0, 100, parent)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumWidth(360)

    def on_progress(name, i, total):
        if prog is not None:
            prog.setValue(int((i / max(1, total)) * 100))
            prog.setLabelText(name)

    def finish(result):
        if prog is not None:
            prog.setValue(100)
            prog.close()
        thread.quit()
        if on_done:
            on_done(result)

    def failed(err):
        if prog is not None:
            prog.close()
        thread.quit()
        QMessageBox.warning(parent, "Ошибка", err)

    task.progress.connect(on_progress)
    task.finished.connect(finish)
    task.failed.connect(failed)
    thread.started.connect(task.run)
    thread.finished.connect(task.deleteLater)

    _alive.append((thread, task))
    thread.start()

    return (thread, task, prog)


def _accepts_arg(func) -> bool:
    """Проверяет, принимает ли функция аргумент."""
    import inspect
    try:
        sig = inspect.signature(func)
        params = [p for p in sig.parameters.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        required = [p for p in params if p.default is p.empty]
        return len(required) >= 1
    except (TypeError, ValueError):
        return False


def clean_dead():
    """Убирает завершённые потоки из списка."""
    for item in list(_alive):
        thread, task = item
        if not thread.isRunning():
            _alive.remove(item)