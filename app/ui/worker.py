"""
Generic background-thread wrapper.
Usage:
    self._worker = Worker(some_callable, arg1, arg2)
    self._worker.finished.connect(self._on_result)
    self._worker.error.connect(lambda msg: QMessageBox.critical(self, "Error", msg))
    self._worker.start()
"""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QThread, pyqtSignal


class Worker(QThread):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, fn: Callable, *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
            self.finished.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))
