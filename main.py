import os
import sys
import ctypes
from ctypes import wintypes

from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QIcon

from core.security import Config, APP_VERSION
from core.scanner import AppScanner
from core.guard import ProcessGuard
from core.win_integration import (
    elevate_if_needed, ensure_desktop_shortcut, refresh_autostart_path_if_moved,
)
from core.watchdog import WatchdogManager, cleanup_stop_flag, run_watchdog
from ui.main_window import MainWindow
from ui.lock_dialog import PasswordCreateDialog


MUTEX_NAME = "Local\\ProcessGuardSingleInstance_v1"
APP_USER_MODEL_ID = "processguard.applocker.1.0"


def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


def acquire_single_instance_mutex():
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        CreateMutexW = kernel32.CreateMutexW
        CreateMutexW.argtypes = [
            wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR,
        ]
        CreateMutexW.restype = wintypes.HANDLE
        handle = CreateMutexW(None, False, MUTEX_NAME)
        ERROR_ALREADY_EXISTS = 183
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            if handle:
                kernel32.CloseHandle(handle)
            return None
        return handle
    except Exception:
        return 0


def _set_app_user_model_id():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_USER_MODEL_ID
        )
    except Exception:
        pass


def _load_app_icon() -> QIcon:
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


def _run_watchdog_mode() -> int:
    """Точка входа для --watchdog <parent_pid>. Никакого UAC/QApplication -
    сторож лёгкий, только следит за родителем."""
    try:
        idx = sys.argv.index("--watchdog")
        parent_pid = int(sys.argv[idx + 1])
    except Exception:
        return 0
    run_watchdog(parent_pid)
    return 0


def main() -> int:
    # Watchdog-режим: нас запустил основной процесс. Никаких UAC/Qt.
    if "--watchdog" in sys.argv:
        return _run_watchdog_mode()

    # UAC elevation. Если UAC был показан и пользователь согласился -
    # текущий (не elevated) процесс должен завершиться, а elevated
    # запустится сам.
    if not elevate_if_needed():
        return 0

    _set_app_user_model_id()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Segoe UI", 9))

    icon = _load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    # Single instance mutex
    mutex_handle = acquire_single_instance_mutex()
    if mutex_handle is None:
        QMessageBox.information(
            None,
            "Process Guard",
            "Приложение уже запущено. Проверьте системный трей.",
        )
        return 0

    # Убираем возможный grace-flag от предыдущего запуска
    cleanup_stop_flag()

    # Ярлык на рабочем столе (только для .exe) + обновление пути в автозагрузке
    try:
        if getattr(sys, "frozen", False):
            ensure_desktop_shortcut("Process Guard")
        refresh_autostart_path_if_moved("ProcessGuard")
    except Exception:
        pass

    config = Config()

    # Первый запуск - создание мастер-пароля
    if not config.has_password():
        dlg = PasswordCreateDialog()
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return 0
        config.set_password(dlg.password)
        config.add_log("Первичная настройка: мастер-пароль создан", "", True)
        if config._data.get("autostart", True):
            config.set_autostart(True)

    # Фоновые потоки
    scanner = AppScanner()
    guard = ProcessGuard(config)

    # Watchdog: отдельный процесс следит за нами; при убийстве - респавн.
    watchdog_mgr = WatchdogManager()
    watchdog_mgr.start()

    window = MainWindow(config, scanner, guard, watchdog_mgr=watchdog_mgr)
    if not icon.isNull():
        window.setWindowIcon(icon)

    # Периодически проверяем, жив ли сторож. Если убили - перезапускаем.
    watchdog_timer = QTimer()
    watchdog_timer.timeout.connect(watchdog_mgr.check_and_restart)
    watchdog_timer.start(2000)

    if config.start_minimized:
        window.hide()
    else:
        window.show()
        QTimer.singleShot(0, window.apply_startup_geometry)

    scanner.start()
    guard.start()

    rc = app.exec()

    try:
        scanner.stop()
        guard.stop()
    except Exception:
        pass

    return rc


if __name__ == "__main__":
    sys.exit(main())