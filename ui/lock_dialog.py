import time
import threading
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QApplication,
)
from PyQt6.QtCore import Qt, QTimer, QPoint, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QColor, QPen

from ui.widgets import (
    C, draw_icon, get_file_icon, IconButton, PrimaryButton, SecondaryButton,
)


# ---------------- Глобальное состояние анти-перебора ----------------
# Хранится на уровне модуля: переживает закрытие / повторное открытие LockDialog.
# Сбрасывается при успешном вводе пароля, а также при полном перезапуске приложения.

_attempt_lock = threading.Lock()
_cooldown_state = {
    "attempts": 0,           # счётчик неверных попыток с последнего успеха
    "lockout_until": 0.0,    # unix-timestamp окончания блокировки
}

LOCKOUT_STAGE_1_AT = 3
LOCKOUT_STAGE_1_SECONDS = 30
LOCKOUT_STAGE_2_AT = 6
LOCKOUT_STAGE_2_SECONDS = 120


def _record_wrong_attempt():
    with _attempt_lock:
        _cooldown_state["attempts"] += 1
        n = _cooldown_state["attempts"]
        now = time.time()
        if n >= LOCKOUT_STAGE_2_AT:
            _cooldown_state["lockout_until"] = now + LOCKOUT_STAGE_2_SECONDS
        elif n == LOCKOUT_STAGE_1_AT:
            _cooldown_state["lockout_until"] = now + LOCKOUT_STAGE_1_SECONDS


def _record_success():
    with _attempt_lock:
        _cooldown_state["attempts"] = 0
        _cooldown_state["lockout_until"] = 0.0


def _cooldown_remaining() -> int:
    with _attempt_lock:
        remaining = _cooldown_state["lockout_until"] - time.time()
        return max(0, int(remaining + 0.999))


def _attempts_count() -> int:
    with _attempt_lock:
        return _cooldown_state["attempts"]


def _style_password_input(edit: QLineEdit):
    edit.setEchoMode(QLineEdit.EchoMode.Password)
    edit.setFixedHeight(40)
    edit.setStyleSheet(f"""
        QLineEdit {{
            background-color: {C.CARD_HOVER};
            color: {C.TEXT};
            border: 1px solid {C.BORDER};
            border-radius: 8px;
            padding: 0 14px;
            font-size: 13px;
        }}
        QLineEdit:focus {{ border: 1px solid {C.ACCENT}; }}
        QLineEdit:disabled {{ color: {C.TEXT_MUTED}; }}
    """)


class _BaseFramelessDialog(QDialog):
    def __init__(self, parent=None, width=420, height=260):
        super().__init__(parent)
        self._drag_pos = None
        self._fade_anim = None
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setFixedSize(width, height)

    def _center(self):
        scr = QApplication.primaryScreen()
        if scr is None:
            return
        g = scr.availableGeometry()
        self.move(
            g.left() + (g.width() - self.width()) // 2,
            g.top() + (g.height() - self.height()) // 2,
        )

    def showEvent(self, e):
        super().showEvent(e)
        self._center()
        self.setWindowOpacity(0.0)
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(200)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(C.BORDER), 1))
        p.setBrush(QColor(24, 24, 27, 252))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 14, 14)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None


class LockDialog(_BaseFramelessDialog):
    def __init__(self, config, reason: str, parent=None, exe_path: str = None, pid: int = None):
        height = 340 if exe_path else 260
        super().__init__(parent, 420, height)
        self.config = config
        self.reason = reason
        self.exe_path = exe_path
        self.pid = pid
        self._shake_anim = None
        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(1000)
        self._cooldown_timer.timeout.connect(self._tick_cooldown)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)

        icon_label = QLabel()
        icon_label.setPixmap(draw_icon("lock", 24, QColor(C.ACCENT)).pixmap(24, 24))
        icon_label.setFixedSize(24, 24)
        header.addWidget(icon_label)

        title = QLabel("Требуется мастер-пароль")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 15px; font-weight: 600;")
        header.addWidget(title, 1)

        close_btn = IconButton("close", 28)
        close_btn.clicked.connect(self.reject)
        header.addWidget(close_btn)
        layout.addLayout(header)

        if exe_path:
            app_row = QHBoxLayout()
            app_row.setSpacing(12)

            app_icon_label = QLabel()
            app_icon_label.setPixmap(get_file_icon(exe_path).pixmap(40, 40))
            app_icon_label.setFixedSize(40, 40)
            app_row.addWidget(app_icon_label)

            app_info = QVBoxLayout()
            app_info.setSpacing(1)
            name_lbl = QLabel(Path(exe_path).stem)
            name_lbl.setStyleSheet(f"color: {C.TEXT}; font-size: 13px; font-weight: 500;")
            app_info.addWidget(name_lbl)
            path_lbl = QLabel(Path(exe_path).name)
            path_lbl.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px;")
            app_info.addWidget(path_lbl)
            app_row.addLayout(app_info, 1)
            layout.addLayout(app_row)

        desc = QLabel(reason)
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {C.TEXT_DIM}; font-size: 12.5px;")
        layout.addWidget(desc)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Введите пароль")
        _style_password_input(self._input)
        self._input.returnPressed.connect(self._on_submit)
        layout.addWidget(self._input)

        self._error = QLabel("")
        self._error.setStyleSheet(f"color: {C.DANGER}; font-size: 11.5px;")
        self._error.setFixedHeight(16)
        self._error.setWordWrap(True)
        layout.addWidget(self._error)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = SecondaryButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self._ok_btn = PrimaryButton("Подтвердить")
        self._ok_btn.setDefault(True)
        self._ok_btn.clicked.connect(self._on_submit)
        btn_row.addWidget(self._ok_btn)
        layout.addLayout(btn_row)

        # Если активна блокировка - сразу показываем обратный отсчёт
        if _cooldown_remaining() > 0:
            self._enter_cooldown()
        else:
            QTimer.singleShot(80, self._input.setFocus)

    # ---------------- non-blocking display ----------------

    def show_window_modal(self):
        """Show the dialog window-modally (blocks only parent window) without
        blocking the event loop. Allows parallel dialogs for different locked
        apps. Used instead of exec() for app-launch dialogs so multiple apps
        can each have their own dialog without stacking on top of each other
        through nested event loops.

        Connection contract: caller connects accepted/rejected signals and
        handles the outcome via those signals. exec() return value is NOT
        available (dialog does not block the caller)."""
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowModal, False)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.show()

    # ---------------- cooldown UI ----------------

    def _enter_cooldown(self):
        self._input.setEnabled(False)
        self._input.clear()
        self._input.setPlaceholderText("Ввод заблокирован")
        self._ok_btn.setEnabled(False)
        self._update_cooldown_text()
        self._cooldown_timer.start()

    def _exit_cooldown(self):
        self._cooldown_timer.stop()
        self._input.setEnabled(True)
        self._input.setPlaceholderText("Введите пароль")
        self._ok_btn.setEnabled(True)
        self._error.setText("")
        self._input.setFocus()

    def _update_cooldown_text(self):
        remaining = _cooldown_remaining()
        if remaining <= 0:
            return
        self._error.setText(f"Слишком много попыток. Повторите через {remaining} сек")
        self._error.setStyleSheet(f"color: {C.DANGER}; font-size: 11.5px;")

    def _tick_cooldown(self):
        if _cooldown_remaining() <= 0:
            self._exit_cooldown()
            return
        self._update_cooldown_text()

    # ---------------- input handling ----------------

    def _shake(self):
        if self._shake_anim is not None:
            self._shake_anim.stop()
        base = self.pos()
        a = QPropertyAnimation(self, b"pos", self)
        a.setDuration(280)
        a.setKeyValueAt(0.0, base)
        a.setKeyValueAt(0.15, base + QPoint(-10, 0))
        a.setKeyValueAt(0.35, base + QPoint(10, 0))
        a.setKeyValueAt(0.55, base + QPoint(-6, 0))
        a.setKeyValueAt(0.75, base + QPoint(6, 0))
        a.setKeyValueAt(1.0, base)
        a.start()
        self._shake_anim = a

    def _on_submit(self):
        # Пока активен кулдаун - игнорируем отправку (input тоже disabled, но защищаемся)
        if _cooldown_remaining() > 0:
            return

        pwd = self._input.text()
        if not pwd:
            return

        if self.config.verify_password(pwd):
            _record_success()
            app_name = Path(self.exe_path).stem if self.exe_path else ""
            self.config.add_log("Успешный ввод пароля", app_name or self.reason, True)
            self.accept()
            return

        # Неверный пароль
        _record_wrong_attempt()
        self._input.clear()
        self._shake()

        if _cooldown_remaining() > 0:
            app_name = Path(self.exe_path).stem if self.exe_path else ""
            self.config.add_log(
                "Превышено число попыток ввода пароля",
                app_name or self.reason,
                False,
            )
            self._enter_cooldown()
        else:
            self._error.setText("Неверный пароль")
            self._error.setStyleSheet(f"color: {C.DANGER}; font-size: 11.5px;")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(e)


class PasswordCreateDialog(_BaseFramelessDialog):
    def __init__(self, parent=None):
        super().__init__(parent, 420, 320)
        self.password = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)
        icon_label = QLabel()
        icon_label.setPixmap(draw_icon("lock", 24, QColor(C.ACCENT)).pixmap(24, 24))
        icon_label.setFixedSize(24, 24)
        header.addWidget(icon_label)
        title = QLabel("Создайте мастер-пароль")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 15px; font-weight: 600;")
        header.addWidget(title, 1)
        layout.addLayout(header)

        desc = QLabel(
            "Этот пароль защищает запуск выбранных приложений и доступ к настройкам. "
            "Минимум 4 символа. Восстановить пароль невозможно."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {C.TEXT_DIM}; font-size: 12.5px;")
        layout.addWidget(desc)

        self._pwd1 = QLineEdit()
        self._pwd1.setPlaceholderText("Пароль")
        _style_password_input(self._pwd1)
        layout.addWidget(self._pwd1)

        self._pwd2 = QLineEdit()
        self._pwd2.setPlaceholderText("Подтвердите пароль")
        _style_password_input(self._pwd2)
        self._pwd2.returnPressed.connect(self._on_submit)
        layout.addWidget(self._pwd2)

        self._error = QLabel("")
        self._error.setStyleSheet(f"color: {C.DANGER}; font-size: 11.5px;")
        self._error.setFixedHeight(16)
        layout.addWidget(self._error)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = PrimaryButton("Создать")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        QTimer.singleShot(80, self._pwd1.setFocus)

    def _on_submit(self):
        p1 = self._pwd1.text()
        p2 = self._pwd2.text()
        if len(p1) < 4:
            self._error.setText("Пароль должен содержать минимум 4 символа")
            return
        if p1 != p2:
            self._error.setText("Пароли не совпадают")
            return
        self.password = p1
        self.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(e)