import os
import sys
import json
import base64
import hashlib
import secrets
from pathlib import Path
from datetime import datetime

from core.win_integration import (
    write_autostart, remove_autostart, is_autostart_enabled as _is_autostart_enabled,
)

APP_NAME = "ProcessGuard"
APP_VERSION = "1.1.0"

# ---------------------------------------------------------------------------
# ЗАМЕНИТЕ ЗДЕСЬ СВОИ ССЫЛКИ ПРИ НЕОБХОДИМОСТИ:
# ---------------------------------------------------------------------------
GITHUB_URL = "https://github.com/Alexey228188/Process-Guard"
DISCORD_URL = "https://discord.gg/RwswhHZdCU"
GITHUB_API_LATEST = (
    "https://api.github.com/repos/Alexey228188/Process-Guard/releases/latest"
)
# ---------------------------------------------------------------------------

CONFIG_DIR = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
PBKDF2_ROUNDS = 200_000


def hash_password(password: str, salt: bytes = None):
    if salt is None:
        salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS
    )
    return base64.b64encode(salt).decode(), base64.b64encode(h).decode()


def verify_password(password: str, salt_b64: str, hash_b64: str) -> bool:
    try:
        salt = base64.b64decode(salt_b64)
        h = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS
        )
        return secrets.compare_digest(
            base64.b64encode(h).decode(), hash_b64
        )
    except Exception:
        return False


class Config:
    DEFAULTS = {
        "password_salt": None,
        "password_hash": None,
        "locked_apps": [],
        "session_mode": "session",
        "session_minutes": 5,
        "autostart": True,
        "start_minimized": False,
        "log": [],
    }

    def __init__(self):
        self._data = dict(self.DEFAULTS)
        self._load()

    def _load(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            if CONFIG_FILE.exists():
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                for k in self.DEFAULTS:
                    if k in loaded:
                        self._data[k] = loaded[k]
        except Exception:
            pass

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Config save error: {e}")

    # --- password ---
    def has_password(self) -> bool:
        return bool(self._data.get("password_hash"))

    def set_password(self, password: str):
        salt, h = hash_password(password)
        self._data["password_salt"] = salt
        self._data["password_hash"] = h
        self.save()

    def change_password(self, old: str, new: str) -> bool:
        if not self.verify_password(old):
            return False
        self.set_password(new)
        return True

    def verify_password(self, password: str) -> bool:
        if not self.has_password():
            return False
        return verify_password(
            password, self._data["password_salt"], self._data["password_hash"]
        )

    # --- locked apps ---
    @property
    def locked_apps(self):
        return self._data["locked_apps"]

    def add_locked(self, path: str):
        p = path.lower()
        if p not in self._data["locked_apps"]:
            self._data["locked_apps"].append(p)
            self.save()

    def remove_locked(self, path: str):
        p = path.lower()
        if p in self._data["locked_apps"]:
            self._data["locked_apps"].remove(p)
            self.save()

    def set_locked(self, path: str, locked: bool):
        if locked:
            self.add_locked(path)
        else:
            self.remove_locked(path)

    def is_locked(self, path: str) -> bool:
        return path.lower() in self._data["locked_apps"]

    # --- session ---
    @property
    def session_mode(self) -> str:
        return self._data.get("session_mode", "session")

    @session_mode.setter
    def session_mode(self, value: str):
        if value not in ("always", "session", "forever"):
            return
        self._data["session_mode"] = value
        self.save()

    @property
    def session_minutes(self) -> int:
        return int(self._data.get("session_minutes", 5))

    @session_minutes.setter
    def session_minutes(self, value: int):
        value = max(1, min(240, int(value)))
        self._data["session_minutes"] = value
        self.save()

    # --- autostart (через win_integration: с корректным StartupApproved) ---
    def set_autostart(self, enabled: bool):
        if enabled:
            write_autostart(APP_NAME)
        else:
            remove_autostart(APP_NAME)
        self._data["autostart"] = bool(enabled)
        self.save()

    def is_autostart_enabled(self) -> bool:
        return _is_autostart_enabled(APP_NAME)

    # --- start minimized ---
    @property
    def start_minimized(self) -> bool:
        return bool(self._data.get("start_minimized", False))

    @start_minimized.setter
    def start_minimized(self, value: bool):
        self._data["start_minimized"] = bool(value)
        self.save()

    # --- log ---
    def add_log(self, event: str, app: str = "", success: bool = True):
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "event": event,
            "app": app,
            "success": bool(success),
        }
        self._data["log"].insert(0, entry)
        if len(self._data["log"]) > 500:
            self._data["log"] = self._data["log"][:500]
        self.save()

    @property
    def log(self):
        return self._data["log"]

    def clear_log(self):
        self._data["log"] = []
        self.save()

    # --- reset ---
    def reset_all(self, keep_password=True):
        salt = self._data.get("password_salt")
        h = self._data.get("password_hash")
        self._data = dict(self.DEFAULTS)
        if keep_password and h:
            self._data["password_salt"] = salt
            self._data["password_hash"] = h
        self.save()