import os
import sys
import ctypes
from ctypes import wintypes

from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QIcon

from core.security import Config
from core.scanner import AppScanner
from core.guard import ProcessGuard
from ui.main_window import MainWindow
from ui.lock_dialog import PasswordCreateDialog


MUTEX_NAME = "Local\\ProcessGuardSingleInstance_v1"
APP_USER_MODEL_ID = "processguard.applocker.1.0"


def resource_path(relative_path: str) -> str:
    """Возвращает путь к ресурсу как при запуске из .py, так и из
    однофайловой сборки PyInstaller (где распакованные ресурсы лежат в
    sys._MEIPASS)."""
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


def acquire_single_instance_mutex():
    """Create a named Windows mutex. Returns handle or None if already exists."""
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        CreateMutexW = kernel32.CreateMutexW
        CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        CreateMutexW.restype = wintypes.HANDLE
        handle = CreateMutexW(None, False, MUTEX_NAME)
        ERROR_ALREADY_EXISTS = 183
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            if handle:
                kernel32.CloseHandle(handle)
            return None
        return handle
    except Exception:
        return 0  # non-fatal: proceed without single-instance guard


def _set_app_user_model_id():
    """Явный AppUserModelID нужен до создания QApplication: без него
    панель задач Windows группирует окно с дефолтным ярлыком python.exe
    (при запуске из .py) или не показывает нашу иконку на кнопке окна
    (при запуске из .exe)."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def _load_app_icon() -> QIcon:
    """Пытается загрузить icon.ico из ресурсов. Возвращает null QIcon,
    если файл недоступен: вызывающая сторона использует запасную
    векторную отрисовку."""
    for candidate in ("icon.ico", "icon.png"):
        try:
            path = resource_path(candidate)
            if os.path.isfile(path):
                icon = QIcon(path)
                if not icon.isNull():
                    return icon
        except Exception:
            continue
    return QIcon()


def main():
    # Порядок важен: AppUserModelID выставляется ДО создания QApplication,
    # чтобы приложение получило собственную группу на панели задач.
    _set_app_user_model_id()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Segoe UI", 9))

    icon = _load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    # Single instance check
    mutex_handle = acquire_single_instance_mutex()
    if mutex_handle is None:
        QMessageBox.information(
            None,
            "Process Guard",
            "Приложение уже запущено. Проверьте системный трей.",
        )
        return 0

    config = Config()

    # First launch: create master password
    if not config.has_password():
        dlg = PasswordCreateDialog()
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return 0
        config.set_password(dlg.password)
        config.add_log("Первичная настройка: мастер-пароль создан", "", True)
        # enable autostart on first run
        if config._data.get("autostart", True):
            config.set_autostart(True)

    # Start background workers
    scanner = AppScanner()
    guard = ProcessGuard(config)

    window = MainWindow(config, scanner, guard)
    if not icon.isNull():
        window.setWindowIcon(icon)

    if config.start_minimized:
        window.hide()
    else:
        window.show()
        # Дублирующая страховка: showEvent уже ставит QTimer.singleShot(0),
        # но дополнительный вызов из main.py гарантирует, что окно откроется
        # в 1160x840 даже если внутренний таймер showEvent был отложен
        # менеджером окон. Метод идемпотентен через флаг _geometry_applied.
        QTimer.singleShot(0, window.apply_startup_geometry)

    scanner.start()
    guard.start()

    rc = app.exec()

    # Cleanup
    try:
        scanner.stop()
        guard.stop()
    except Exception:
        pass

    return rc


if __name__ == "__main__":
    sys.exit(main())