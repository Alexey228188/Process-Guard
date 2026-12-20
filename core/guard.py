import time
import threading
import psutil
from PyQt6.QtCore import QThread, pyqtSignal


class ProcessGuard(QThread):
    """Monitors processes, suspends locked ones, waits for UI verdict."""

    locked_process_detected = pyqtSignal(str, int)   # exe_lower, pid
    process_killed = pyqtSignal(str, int)            # exe_lower, pid

    POLL_MS = 200

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self._running = True
        self._lock = threading.RLock()

        # state
        self._seen = set()            # (pid, create_time)
        self._pending = {}            # pid -> exe_lower
        self._approved_pids = set()   # pids approved in current run
        self._approved_exes = {}      # exe_lower -> expiry_ts or None

    # --- public API ---
    def stop(self):
        self._running = False

    def approve(self, exe_lower: str, pid: int):
        """Approve a specific pid. Kept for backward compatibility.
        Marking the exe as approved also auto-approves all pending pids for it."""
        with self._lock:
            self._pending.pop(pid, None)
            self._approved_pids.add(pid)
            mode = self.config.session_mode
            if mode == "session":
                self._approved_exes[exe_lower] = time.time() + self.config.session_minutes * 60
            elif mode == "forever":
                self._approved_exes[exe_lower] = None
        try:
            psutil.Process(pid).resume()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    def deny(self, exe_lower: str, pid: int):
        """Kill a specific pid. Kept for backward compatibility."""
        with self._lock:
            self._pending.pop(pid, None)
        try:
            psutil.Process(pid).kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        self.process_killed.emit(exe_lower, pid)

    def approve_exe(self, exe_lower: str):
        """Approve ALL pending processes for the given exe path and mark it as
        approved for the configured session mode. Used when the user enters the
        correct password in the dialog for this exe. Handles the case where the
        same app was launched multiple times while one dialog was open."""
        pids_to_resume = []
        with self._lock:
            mode = self.config.session_mode
            if mode == "session":
                self._approved_exes[exe_lower] = time.time() + self.config.session_minutes * 60
            elif mode == "forever":
                self._approved_exes[exe_lower] = None
            pids_to_resume = [p for p, e in self._pending.items() if e == exe_lower]
            for p in pids_to_resume:
                self._pending.pop(p, None)
                self._approved_pids.add(p)
        for p in pids_to_resume:
            try:
                psutil.Process(p).resume()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    def deny_exe(self, exe_lower: str):
        """Kill ALL pending processes for the given exe path. Used when the user
        cancels the dialog or enters the wrong password."""
        pids_to_kill = []
        with self._lock:
            pids_to_kill = [p for p, e in self._pending.items() if e == exe_lower]
            for p in pids_to_kill:
                self._pending.pop(p, None)
        for p in pids_to_kill:
            try:
                psutil.Process(p).kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        for p in pids_to_kill:
            self.process_killed.emit(exe_lower, p)

    def deny_all_pending(self):
        """Kill every pending pid (used on app exit to avoid orphan suspended
        processes that stay frozen after Process Guard terminates)."""
        pids_to_kill = []
        with self._lock:
            pids_to_kill = list(self._pending.keys())
            self._pending.clear()
        for p in pids_to_kill:
            try:
                psutil.Process(p).kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    def get_pending_pids_for_exe(self, exe_lower: str) -> list:
        """Return list of pids currently pending (suspended, waiting for
        password) for the given exe path."""
        with self._lock:
            return [p for p, e in self._pending.items() if e == exe_lower]

    def clear_approvals(self):
        with self._lock:
            self._approved_exes.clear()
            self._approved_pids.clear()

    # --- internals ---
    def _is_exe_approved(self, exe_l: str) -> bool:
        """Caller holds lock."""
        if exe_l not in self._approved_exes:
            return False
        exp = self._approved_exes[exe_l]
        if exp is None:
            return True
        if time.time() < exp:
            return True
        del self._approved_exes[exe_l]
        return False

    def run(self):
        while self._running:
            try:
                self._scan_once()
                self._cleanup_once()
            except Exception as e:
                print(f"Guard error: {e}")
            self.msleep(self.POLL_MS)

    def _scan_once(self):
        locked = set(self.config.locked_apps)
        if not locked:
            return
        try:
            procs = list(psutil.process_iter(["pid", "create_time"]))
        except Exception:
            return
        for proc in procs:
            try:
                info = proc.info
                pid = info["pid"]
                ct = info.get("create_time")
                key = (pid, ct)
                if key in self._seen:
                    continue
                self._seen.add(key)
                try:
                    exe = proc.exe()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                if not exe:
                    continue
                exe_l = exe.lower()
                if exe_l not in locked:
                    continue
                with self._lock:
                    if pid in self._pending or pid in self._approved_pids:
                        continue
                    if self._is_exe_approved(exe_l):
                        self._approved_pids.add(pid)
                        continue
                try:
                    proc.suspend()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                with self._lock:
                    self._pending[pid] = exe_l
                self.locked_process_detected.emit(exe_l, pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def _cleanup_once(self):
        # every ~2s prune dead pids from seen cache
        now = time.time()
        if getattr(self, "_last_cleanup", 0) + 2.0 > now:
            return
        self._last_cleanup = now
        with self._lock:
            dead_exes = [k for k, v in self._approved_exes.items()
                         if v is not None and v < now]
            for k in dead_exes:
                del self._approved_exes[k]
            dead_pids = []
            for pid in self._approved_pids:
                try:
                    psutil.Process(pid)
                except psutil.NoSuchProcess:
                    dead_pids.append(pid)
            for pid in dead_pids:
                self._approved_pids.discard(pid)
            for pid in list(self._pending.keys()):
                try:
                    psutil.Process(pid)
                except psutil.NoSuchProcess:
                    self._pending.pop(pid, None)
            if len(self._seen) > 5000:
                alive = set()
                try:
                    for p in psutil.process_iter(["pid", "create_time"]):
                        alive.add((p.info["pid"], p.info.get("create_time")))
                except Exception:
                    pass
                if alive:
                    self._seen &= alive