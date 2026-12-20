import os
import sys
import ctypes
import winreg
import subprocess
from ctypes import wintypes
from pathlib import Path


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate_if_needed() -> bool:
    """Перезапускает процесс с правами администратора, если ещё не elevated.
    Возвращает True если процесс уже elevated (нужно продолжить работу),
    False если было запрошено повышение (текущий процесс должен завершиться).
    Если UAC отклонён пользователем - возвращает True без повышения, чтобы
    приложение работало с ограниченными правами и не падало."""
    if is_admin():
        return True

    if getattr(sys, "frozen", False):
        exe = sys.executable
        args = " ".join(f'"{a}"' if " " in a else a for a in sys.argv[1:])
    else:
        exe = sys.executable
        args = " ".join(f'"{a}"' if " " in a else a for a in sys.argv)

    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", exe, args, None, 1
        )
        # >32 означает успех ShellExecuteW
        if int(ret) > 32:
            return False
    except Exception:
        pass
    return True


def enable_se_debug_privilege() -> bool:
    """Включает SeDebugPrivilege для текущего процесса.
    Без него psutil не сможет suspend/kill процессы, запущенные от админа
    (AccessDenied). Требует, чтобы сам процесс был elevated."""
    try:
        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        SE_PRIVILEGE_ENABLED = 0x00000002
        TOKEN_ADJUST_PRIVILEGES = 0x0020
        TOKEN_QUERY = 0x0008

        class LUID(ctypes.Structure):
            _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

        class LUID_AND_ATTRIBUTES(ctypes.Structure):
            _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]

        class TOKEN_PRIVILEGES(ctypes.Structure):
            _fields_ = [
                ("PrivilegeCount", wintypes.DWORD),
                ("Privileges", LUID_AND_ATTRIBUTES * 1),
            ]

        h_token = wintypes.HANDLE()
        OpenProcessToken = advapi32.OpenProcessToken
        OpenProcessToken.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE),
        ]
        OpenProcessToken.restype = wintypes.BOOL

        if not OpenProcessToken(
            kernel32.GetCurrentProcess(),
            TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
            ctypes.byref(h_token),
        ):
            return False

        try:
            LookupPrivilegeValueW = advapi32.LookupPrivilegeValueW
            LookupPrivilegeValueW.argtypes = [
                wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(LUID),
            ]
            LookupPrivilegeValueW.restype = wintypes.BOOL

            luid = LUID()
            if not LookupPrivilegeValueW(
                None, "SeDebugPrivilege", ctypes.byref(luid)
            ):
                return False

            tp = TOKEN_PRIVILEGES()
            tp.PrivilegeCount = 1
            tp.Privileges[0].Luid = luid
            tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED

            AdjustTokenPrivileges = advapi32.AdjustTokenPrivileges
            AdjustTokenPrivileges.argtypes = [
                wintypes.HANDLE, wintypes.BOOL,
                ctypes.POINTER(TOKEN_PRIVILEGES),
                wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p,
            ]
            AdjustTokenPrivileges.restype = wintypes.BOOL

            if not AdjustTokenPrivileges(
                h_token, False, ctypes.byref(tp), 0, None, None
            ):
                return False
            err = ctypes.get_last_error()
            # 0 = success, 1300 = ERROR_NOT_ALL_ASSIGNED (privilege not held)
            return err == 0
        finally:
            kernel32.CloseHandle(h_token)
    except Exception:
        return False


def _get_exe_path() -> str:
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(sys.argv[0])


def _get_exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(sys.argv[0]))


def get_desktop_path() -> Path:
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        )
        try:
            val, _ = winreg.QueryValueEx(key, "Desktop")
            return Path(os.path.expandvars(val))
        finally:
            winreg.CloseKey(key)
    except Exception:
        return Path(os.path.expandvars(r"%USERPROFILE%\Desktop"))


def _get_shortcut_target(lnk_path: Path):
    try:
        import pythoncom
        from win32com.shell import shell
        link = pythoncom.CoCreateInstance(
            shell.CLSID_ShellLink, None,
            pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink,
        )
        link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(lnk_path))
        target, _ = link.GetPath(shell.SLGP_RAWPATH)
        return target or None
    except Exception:
        return None


def _create_shortcut_win32com(
    lnk_path: Path, target: str, icon_path: str,
    working_dir: str, description: str,
) -> bool:
    try:
        import pythoncom
        from win32com.shell import shell
        link = pythoncom.CoCreateInstance(
            shell.CLSID_ShellLink, None,
            pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink,
        )
        link.SetPath(target)
        link.SetIconLocation(icon_path, 0)
        link.SetWorkingDirectory(working_dir)
        link.SetDescription(description)
        link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(lnk_path), 0)
        return True
    except Exception:
        return False


def _create_shortcut_powershell(
    lnk_path: Path, target: str, icon_path: str,
    working_dir: str, description: str,
) -> bool:
    try:
        ps = (
            f'$s=(New-Object -COM WScript.Shell).CreateShortcut("{lnk_path}");'
            f'$s.TargetPath="{target}";'
            f'$s.IconLocation="{icon_path},0";'
            f'$s.WorkingDirectory="{working_dir}";'
            f'$s.Description="{description}";'
            f'$s.Save()'
        )
        creationflags = 0x08000000  # CREATE_NO_WINDOW
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            check=False, capture_output=True, creationflags=creationflags, timeout=15,
        )
        return lnk_path.exists()
    except Exception:
        return False


def ensure_desktop_shortcut(app_name: str = "Process Guard") -> bool:
    """Создаёт ярлык на рабочем столе. Если ярлык уже есть, но указывает на
    другой путь (пользователь перенёс .exe), обновляет его."""
    exe_path = _get_exe_path()
    desktop = get_desktop_path()
    lnk = desktop / f"{app_name}.lnk"

    try:
        desktop.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    needs_create = False
    if not lnk.exists():
        needs_create = True
    else:
        target = _get_shortcut_target(lnk)
        if not target or os.path.normcase(target) != os.path.normcase(exe_path):
            needs_create = True

    if not needs_create:
        return True

    if lnk.exists():
        try:
            lnk.unlink()
        except Exception:
            pass

    exe_dir = _get_exe_dir()
    ok = _create_shortcut_win32com(
        lnk, exe_path, exe_path, exe_dir, "Process Guard - App Locker"
    )
    if not ok:
        ok = _create_shortcut_powershell(
            lnk, exe_path, exe_path, exe_dir, "Process Guard - App Locker"
        )
    return ok


# --------- Autostart с корректным StartupApproved ---------

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = (
    r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
)
# 12 байт: первый = 0x02 (enabled), остальные нули.
# Windows видит этот флаг и показывает статус "Включено" в Диспетчере задач.
APPROVED_ENABLED_BYTES = bytes([0x02] + [0x00] * 11)


def _quoted_exe_command() -> str:
    return f'"{_get_exe_path()}"'


def write_autostart(app_name: str = "ProcessGuard") -> bool:
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        )
        try:
            winreg.SetValueEx(
                key, app_name, 0, winreg.REG_SZ, _quoted_exe_command()
            )
        finally:
            winreg.CloseKey(key)
    except Exception:
        return False

    try:
        key = winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE
        )
        try:
            winreg.SetValueEx(
                key, app_name, 0, winreg.REG_BINARY, APPROVED_ENABLED_BYTES
            )
        finally:
            winreg.CloseKey(key)
    except Exception:
        pass
    return True


def remove_autostart(app_name: str = "ProcessGuard"):
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        )
        try:
            winreg.DeleteValue(key, app_name)
        except FileNotFoundError:
            pass
        finally:
            winreg.CloseKey(key)
    except Exception:
        pass

    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE
        )
        try:
            winreg.DeleteValue(key, app_name)
        except FileNotFoundError:
            pass
        finally:
            winreg.CloseKey(key)
    except Exception:
        pass


def is_autostart_enabled(app_name: str = "ProcessGuard") -> bool:
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        )
        try:
            winreg.QueryValueEx(key, app_name)
            return True
        finally:
            winreg.CloseKey(key)
    except FileNotFoundError:
        return False
    except Exception:
        return False


def refresh_autostart_path_if_moved(app_name: str = "ProcessGuard"):
    """Если приложение в автозагрузке, но путь в реестре отличается от
    текущего (пользователь перенёс .exe), обновляем запись и StartupApproved."""
    if not is_autostart_enabled(app_name):
        return
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ
        )
        try:
            val, _ = winreg.QueryValueEx(key, app_name)
        finally:
            winreg.CloseKey(key)
    except Exception:
        return
    if val != _quoted_exe_command():
        write_autostart(app_name)