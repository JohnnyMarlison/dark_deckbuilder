"""SingleInstanceLock: не даёт запустить две копии игры и испортить сохранения."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from config import APP_ID, IS_MOBILE, IS_WEB

log = logging.getLogger(__name__)

_ERROR_ALREADY_EXISTS = 183


class SingleInstanceLock:
    """Мьютекс Windows или блокировка файла на Linux и macOS.

    Система снимает её сама, даже если игра аварийно завершилась.
    """

    def __init__(self, root: Path, name: str = APP_ID):
        self._root = Path(root)
        self._name = name
        self._handle = None

    def acquire(self) -> bool:
        """False, если игра уже запущена."""
        if IS_WEB or IS_MOBILE:
            return True  # вторую копию не допускает сама платформа
        if sys.platform == "win32":
            return self._acquire_windows()
        return self._acquire_posix()

    def release(self) -> None:
        if self._handle is None:
            return
        if sys.platform == "win32":
            self._kernel32().CloseHandle(self._handle)
        else:
            self._handle.close()
        self._handle = None

    @staticmethod
    def _kernel32():
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.restype = wintypes.BOOL
        return kernel32

    def _acquire_windows(self) -> bool:
        import ctypes

        kernel32 = self._kernel32()
        ctypes.set_last_error(0)
        handle = kernel32.CreateMutexW(None, False, f"Local\\{self._name}")
        error = ctypes.get_last_error()
        if not handle:
            log.warning("Мьютекс не создан, код ошибки %s", error)
            return True  # лучше запуститься без защиты, чем не запуститься совсем
        if error == _ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def _acquire_posix(self) -> bool:
        import fcntl

        try:
            self._root.mkdir(parents=True, exist_ok=True)
            handle = open(self._root / f"{self._name}.lock", "w", encoding="utf-8")
        except OSError as error:
            log.warning("Файл блокировки недоступен: %s", error)
            return True
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.close()
            return False
        self._handle = handle
        return True
