import os
import json
import tempfile
import urllib.request
from threading import Thread

from PyQt6.QtCore import QObject, pyqtSignal

from core.security import GITHUB_API_LATEST, APP_VERSION


class UpdateChecker(QObject):
    update_available = pyqtSignal(dict)
    no_update = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None

    def check_async(self):
        self._thread = Thread(target=self._check, daemon=True)
        self._thread.start()

    def _check(self):
        try:
            req = urllib.request.Request(
                GITHUB_API_LATEST,
                headers={
                    "User-Agent": "ProcessGuard/" + APP_VERSION,
                    "Accept": "application/vnd.github+json",
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            tag = (data.get("tag_name") or "").lstrip("v").strip()
            if not tag:
                self.no_update.emit()
                return
            if self._is_newer(tag, APP_VERSION):
                assets = data.get("assets", [])
                exe_url = None
                exe_name = None
                for a in assets:
                    name = (a.get("name") or "")
                    if name.lower().endswith(".exe"):
                        exe_url = a.get("browser_download_url")
                        exe_name = name
                        break
                self.update_available.emit({
                    "version": tag,
                    "download_url": exe_url,
                    "exe_name": exe_name,
                    "release_url": data.get("html_url", ""),
                    "notes": data.get("body", ""),
                })
            else:
                self.no_update.emit()
        except Exception as e:
            self.error.emit(str(e))

    @staticmethod
    def _is_newer(latest: str, current: str) -> bool:
        def parse(v):
            parts = []
            for p in v.split("."):
                try:
                    parts.append(int(p))
                except Exception:
                    parts.append(0)
            while len(parts) < 3:
                parts.append(0)
            return tuple(parts[:3])
        return parse(latest) > parse(current)


class Downloader(QObject):
    progress = pyqtSignal(int)     # 0..100
    finished = pyqtSignal(str)     # path to downloaded file
    error = pyqtSignal(str)

    def __init__(self, url: str, dest_path: str, parent=None):
        super().__init__(parent)
        self.url = url
        self.dest_path = dest_path
        self._thread = None

    def start_async(self):
        self._thread = Thread(target=self._download, daemon=True)
        self._thread.start()

    def _download(self):
        try:
            req = urllib.request.Request(
                self.url, headers={"User-Agent": "ProcessGuard/" + APP_VERSION}
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length", "0") or "0")
                downloaded = 0
                chunk = 65536
                with open(self.dest_path, "wb") as f:
                    while True:
                        buf = resp.read(chunk)
                        if not buf:
                            break
                        f.write(buf)
                        downloaded += len(buf)
                        if total > 0:
                            pct = int(downloaded * 100 / total)
                            self.progress.emit(pct)
                if total == 0:
                    self.progress.emit(100)
            self.finished.emit(self.dest_path)
        except Exception as e:
            self.error.emit(str(e))


def build_updater_bat(current_exe: str, new_exe_path: str) -> str:
    """Создаёт .bat, который заменит текущий .exe новым и перезапустит его
    после завершения текущего процесса. Возвращает путь к .bat."""
    bat = os.path.join(tempfile.gettempdir(), "process_guard_update.bat")
    current_name = os.path.basename(current_exe)
    script = (
        "@echo off\r\n"
        "timeout /t 2 /nobreak > nul\r\n"
        ":loop\r\n"
        f'tasklist /FI "IMAGENAME eq {current_name}" 2>nul | '
        f'find /I "{current_name}" >nul\r\n'
        "if %ERRORLEVEL%==0 (\r\n"
        "    timeout /t 1 /nobreak > nul\r\n"
        "    goto loop\r\n"
        ")\r\n"
        f'move /Y "{new_exe_path}" "{current_exe}"\r\n'
        f'start "" "{current_exe}"\r\n'
        'del "%~f0"\r\n'
    )
    with open(bat, "w", encoding="utf-8") as f:
        f.write(script)
    return bat