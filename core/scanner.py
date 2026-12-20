import os
import time
import winreg
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    HAS_WATCHDOG = True
except ImportError:
    HAS_WATCHDOG = False

try:
    import pythoncom
    from win32com.shell import shell
    HAS_PYWIN32 = True
except ImportError:
    HAS_PYWIN32 = False


PROGRAM_PATHS = [
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs"),
]

START_MENU_PATHS = [
    r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
    os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
]

UNINSTALL_ROOTS = [
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
]

# Глубина обхода Program Files: 4 уровня покрывают типичные структуры,
# включая Steam-библиотеки (Program Files/Steam/steamapps/common/Game/Game.exe).
MAX_WALK_DEPTH = 4


def _reg_query(key, name):
    try:
        v, _ = winreg.QueryValueEx(key, name)
        return v if isinstance(v, str) else None
    except FileNotFoundError:
        return None
    except Exception:
        return None


def _find_main_exe(folder: str, hint: str):
    """Ищем главный .exe в папке установки, ориентируясь на DisplayName.
    Если подсказка не сработала, берём самый крупный .exe как наиболее вероятный
    исполняемый файл приложения. Никакой фильтрации по именам: возвращаем всё."""
    try:
        entries = [e for e in os.scandir(folder)
                   if e.is_file() and e.name.lower().endswith(".exe")]
        if not entries:
            return None
        hint_n = (hint or "").lower().replace(" ", "")
        if hint_n:
            # 1) точное совпадение по stem
            for e in entries:
                if Path(e.name).stem.lower().replace(" ", "") == hint_n:
                    return e.path
            # 2) частичное совпадение
            for e in entries:
                stem = Path(e.name).stem.lower().replace(" ", "")
                if stem and (stem in hint_n or hint_n in stem):
                    return e.path
        # 3) fallback: самый крупный .exe
        entries.sort(key=lambda e: e.stat().st_size if e.stat() else 0, reverse=True)
        return entries[0].path if entries else None
    except Exception:
        return None


def scan_registry():
    """Реестр Uninstall - приоритетный источник, содержит человекочитаемые
    DisplayName и актуальный путь к исполняемому файлу."""
    results = {}
    for root, subkey in UNINSTALL_ROOTS:
        try:
            key = winreg.OpenKey(root, subkey)
        except OSError:
            continue
        try:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(key, i)
                except OSError:
                    break
                i += 1
                try:
                    sub = winreg.OpenKey(key, name)
                except OSError:
                    continue
                try:
                    display_name = _reg_query(sub, "DisplayName")
                    display_icon = _reg_query(sub, "DisplayIcon")
                    install_loc = _reg_query(sub, "InstallLocation")
                    exe = None

                    if display_icon:
                        cand = display_icon.split(",")[0].strip().strip('"')
                        if cand.lower().endswith(".exe") and os.path.isfile(cand):
                            exe = cand

                    if not exe and install_loc and os.path.isdir(install_loc):
                        exe = _find_main_exe(install_loc, display_name or name)

                    if exe and os.path.isfile(exe):
                        l = exe.lower()
                        if l not in results:
                            results[l] = (display_name or Path(exe).stem, exe)
                finally:
                    winreg.CloseKey(sub)
        finally:
            winreg.CloseKey(key)
    return list(results.values())


def scan_directories():
    """Сканируем Program Files / Program Files (x86) / AppData\\Local\\Programs.
    Возвращаем все найденные .exe без фильтрации по именам."""
    results = {}
    for base in PROGRAM_PATHS:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            rel = root[len(base):]
            depth = rel.count(os.sep)
            if depth > MAX_WALK_DEPTH:
                dirs[:] = []
                continue
            for f in files:
                if not f.lower().endswith(".exe"):
                    continue
                exe = os.path.join(root, f)
                l = exe.lower()
                if l in results:
                    continue
                results[l] = (Path(exe).stem, exe)
    return list(results.values())


def _resolve_lnk_pywin32(lnk_path: str):
    try:
        link = pythoncom.CoCreateInstance(
            shell.CLSID_ShellLink, None,
            pythoncom.CLSCTX_INPROC_SERVER,
            shell.IID_IShellLink,
        )
        link.QueryInterface(pythoncom.IID_IPersistFile).Load(lnk_path)
        target, _ = link.GetPath(shell.SLGP_RAWPATH)
        return target or None
    except Exception:
        return None


def scan_start_menu():
    """Разрешаем .lnk из меню Пуск в целевые .exe. Это ловит портативные
    приложения и игры, у которых нет записи в Uninstall реестре."""
    if not HAS_PYWIN32:
        return []
    found = {}
    for base in START_MENU_PATHS:
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            for f in files:
                if not f.lower().endswith(".lnk"):
                    continue
                target = _resolve_lnk_pywin32(os.path.join(root, f))
                if target and target.lower().endswith(".exe") and os.path.isfile(target):
                    l = target.lower()
                    if l not in found:
                        found[l] = (Path(target).stem, target)
    return list(found.values())


def scan_all():
    """Объединение источников.
    Приоритет: реестр (человекочитаемые имена) -> Start Menu -> директории.
    Фильтрация по системным путям и именам файлов НЕ применяется: возвращаем
    все найденные .exe, чтобы пользовательские приложения и игры не терялись.
    Защита от случайной блокировки системных процессов вынесена в UI-предупреждение.
    """
    merged = {}

    for name, exe in scan_registry():
        merged[exe.lower()] = (name, exe)

    for name, exe in scan_start_menu():
        if exe.lower() not in merged:
            merged[exe.lower()] = (name, exe)

    for name, exe in scan_directories():
        if exe.lower() not in merged:
            merged[exe.lower()] = (name, exe)

    out = []
    for exe_l, (name, exe) in merged.items():
        out.append({"name": name, "exe": exe, "path_lower": exe_l})

    out.sort(key=lambda a: a["name"].lower())
    return out


# ---------------- watchdog ----------------

if HAS_WATCHDOG:
    class _ExeHandler(FileSystemEventHandler):
        def __init__(self, on_change):
            self._on_change = on_change
            self._last = 0.0

        def on_any_event(self, event):
            if event.is_directory:
                return
            src = getattr(event, "src_path", "") or ""
            if not src.lower().endswith(".exe"):
                return
            now = time.time()
            if now - self._last < 5.0:
                return
            self._last = now
            try:
                self._on_change()
            except Exception:
                pass


class AppScanner(QThread):
    apps_ready = pyqtSignal(list)
    scan_started = pyqtSignal()

    PERIOD_SECONDS = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._force_refresh = False
        self._observer = None

    def trigger_refresh(self):
        self._force_refresh = True

    def stop(self):
        self._running = False
        self._stop_watcher()
        self.wait(1500)

    def _start_watcher(self):
        if not HAS_WATCHDOG:
            return
        try:
            self._observer = Observer()
            handler = _ExeHandler(self.trigger_refresh)
            for p in PROGRAM_PATHS:
                if os.path.isdir(p):
                    self._observer.schedule(handler, p, recursive=True)
            self._observer.start()
        except Exception:
            self._observer = None

    def _stop_watcher(self):
        if self._observer:
            try:
                self._observer.stop()
                self._observer.join(timeout=1.0)
            except Exception:
                pass
            self._observer = None

    def run(self):
        self._start_watcher()
        while self._running:
            self.scan_started.emit()
            try:
                apps = scan_all()
                self.apps_ready.emit(apps)
            except Exception as e:
                print(f"Scanner error: {e}")

            for _ in range(self.PERIOD_SECONDS * 10):
                if not self._running:
                    return
                if self._force_refresh:
                    self._force_refresh = False
                    break
                self.msleep(100)