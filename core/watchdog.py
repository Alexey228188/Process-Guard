import os
import sys
import time
import subprocess
import psutil


STOP_FLAG_NAME = ".watchdog_stop"


def _stop_flag_path():
    try:
        from core.security import CONFIG_DIR
        return CONFIG_DIR / STOP_FLAG_NAME
    except Exception:
        from pathlib import Path
        return Path(os.environ.get("APPDATA", ".")) / "ProcessGuard" / STOP_FLAG_NAME


def _spawn_main_process() -> bool:
    """Запускает основной процесс без --watchdog и без PID-аргумента."""
    args = []
    skip_next = False
    for a in sys.argv[1:]:
        if skip_next:
            skip_next = False
            continue
        if a == "--watchdog":
            skip_next = True
            continue
        args.append(a)
    try:
        exe = sys.executable
        if not getattr(sys, "frozen", False):
            args = [sys.argv[0]] + args
        flags = 0x08000000  # CREATE_NO_WINDOW
        subprocess.Popen([exe] + args, close_fds=True, creationflags=flags)
        return True
    except Exception:
        return False


def run_watchdog(parent_pid: int):
    """Watchdog loop. Следит за parent_pid. Если основной процесс упал без
    grace-flag - перезапускает его. Завершается по grace-flag или после
    респавна (новый основной процесс поднимет собственного сторожа)."""
    flag = _stop_flag_path()
    while True:
        time.sleep(0.5)
        if flag.exists():
            try:
                flag.unlink()
            except Exception:
                pass
            return
        if not psutil.pid_exists(parent_pid):
            if flag.exists():
                try:
                    flag.unlink()
                except Exception:
                    pass
                return
            _spawn_main_process()
            return


class WatchdogManager:
    """Управление сторожевым процессом со стороны основного приложения."""

    def __init__(self):
        self._watchdog_pid = None
        self._running = True

    def start(self):
        try:
            if getattr(sys, "frozen", False):
                exe = sys.executable
                args = ["--watchdog", str(os.getpid())]
            else:
                exe = sys.executable
                args = [sys.argv[0], "--watchdog", str(os.getpid())]
            flags = 0x08000000  # CREATE_NO_WINDOW
            proc = subprocess.Popen(
                [exe] + args, close_fds=True, creationflags=flags
            )
            self._watchdog_pid = proc.pid
        except Exception:
            self._watchdog_pid = None

    def check_and_restart(self):
        if not self._running or self._watchdog_pid is None:
            return
        if not psutil.pid_exists(self._watchdog_pid):
            self.start()

    def stop_gracefully(self):
        """Легальное завершение (после ввода мастер-пароля в меню Выход).
        Пишет grace-flag, чтобы сторож не перезапускал, и завершает его."""
        self._running = False
        try:
            flag = _stop_flag_path()
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text("1", encoding="utf-8")
        except Exception:
            pass
        if self._watchdog_pid:
            try:
                psutil.Process(self._watchdog_pid).terminate()
            except Exception:
                pass
            self._watchdog_pid = None


def cleanup_stop_flag():
    """Убирает оставшийся grace-flag от прошлого запуска, чтобы сторож
    не завершился мгновенно при новом старте."""
    try:
        flag = _stop_flag_path()
        if flag.exists():
            flag.unlink()
    except Exception:
        pass