import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget,
    QFileDialog, QSystemTrayIcon, QMenu, QApplication, QDialog,
    QSpinBox, QFrame, QScrollArea, QSizePolicy,
)
from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtGui import QColor

from core.security import Config
from ui.widgets import (
    C, draw_icon, NavButton, TitleBar, Card, SearchInput,
    FilterButton, PrimaryButton, SecondaryButton, DangerButton, ToggleSwitch,
    OptionRow, SettingRow, PasswordField, AppListModel, AppDelegate,
    LogListModel, LogDelegate, make_list_view,
)
from ui.lock_dialog import LockDialog


WARNING_TEXT = (
    "В списке отображаются все найденные исполняемые файлы (.exe). "
    "Не устанавливайте пароль на незнакомые системные процессы - "
    "это может нарушить работу Windows."
)

STARTUP_WIDTH = 1160
STARTUP_HEIGHT = 840
MIN_WIDTH = 1120
MIN_HEIGHT = 820


def _make_warning_banner(text: str) -> QFrame:
    banner = QFrame()
    banner.setObjectName("warnBanner")
    banner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
    banner.setStyleSheet(f"""
        #warnBanner {{
            background-color: {C.CARD};
            border: 1px solid {C.BORDER};
            border-left: 3px solid {C.WARNING};
            border-radius: 6px;
        }}
    """)

    layout = QHBoxLayout(banner)
    layout.setContentsMargins(14, 10, 14, 10)
    layout.setSpacing(12)

    icon_label = QLabel()
    icon_label.setPixmap(draw_icon("warning", 16, QColor(C.WARNING)).pixmap(16, 16))
    icon_label.setFixedSize(16, 16)
    layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)

    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {C.TEXT_DIM}; font-size: 12px;")
    layout.addWidget(label, 1)

    return banner


def _scroll_area_style() -> str:
    return f"""
        QScrollArea {{
            background: transparent;
            border: none;
        }}
        QScrollArea > QWidget > QWidget {{
            background: transparent;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 10px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {C.TRACK_OFF};
            border-radius: 5px;
            min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: #52525B;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: transparent;
        }}
    """


class AppsPage(QWidget):
    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config
        self._all_apps = []
        self._manual_apps = {}
        self._filter_mode = "all"
        self._search_text = ""
        self._scanner = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 16, 32, 24)
        layout.setSpacing(14)

        # --- header ---
        header = QHBoxLayout()
        header.setSpacing(12)

        title = QLabel("Приложения")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 20px; font-weight: 600;")
        header.addWidget(title)
        header.addStretch()

        self._count_label = QLabel("")
        self._count_label.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 12px;")
        header.addWidget(self._count_label)

        self._refresh_btn = SecondaryButton("Обновить")
        self._refresh_btn.clicked.connect(self._on_refresh)
        header.addWidget(self._refresh_btn)

        self._add_btn = PrimaryButton("Добавить .exe")
        self._add_btn.clicked.connect(self._on_add_clicked)
        header.addWidget(self._add_btn)
        layout.addLayout(header)

        # --- controls ---
        controls = QHBoxLayout()
        controls.setSpacing(12)

        self._search = SearchInput()
        self._search.setMaximumWidth(360)
        self._search.textChanged.connect(self._on_search)
        controls.addWidget(self._search, 1)

        controls.addStretch()

        self._filter_all = FilterButton("Все")
        self._filter_all.setChecked(True)
        self._filter_all.clicked.connect(lambda: self._set_filter("all"))
        controls.addWidget(self._filter_all)

        self._filter_protected = FilterButton("Защищенные")
        self._filter_protected.clicked.connect(lambda: self._set_filter("protected"))
        controls.addWidget(self._filter_protected)
        layout.addLayout(controls)

        # --- warning banner ---
        banner = _make_warning_banner(WARNING_TEXT)
        layout.addWidget(banner)

        # --- list ---
        self._model = AppListModel(config, self)
        self._delegate = AppDelegate(config, self)
        self._delegate.toggle_requested.connect(self._on_toggle)

        self._list = make_list_view()
        self._list.setModel(self._model)
        self._list.setItemDelegate(self._delegate)
        layout.addWidget(self._list, 1)

        self._empty = QLabel("")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 13px;")
        self._empty.hide()
        layout.addWidget(self._empty)

    # ------- public -------

    def attach_scanner(self, scanner):
        self._scanner = scanner

    def on_scanned(self, scanned):
        merged = {}

        for app in scanned:
            path_lower = app["path_lower"]
            merged[path_lower] = {
                "name": app["name"],
                "exe": app["exe"],
                "path_lower": path_lower,
            }

        for path_lower, app in self._manual_apps.items():
            if os.path.isfile(app["exe"]) and path_lower not in merged:
                merged[path_lower] = dict(app)

        for locked in self.config.locked_apps:
            if locked not in merged and os.path.isfile(locked):
                merged[locked] = {
                    "name": Path(locked).stem,
                    "exe": locked,
                    "path_lower": locked,
                }

        # Иконки НЕ загружаем здесь: делегат запросит QPixmap лениво через
        # модель и закэширует. Это держит 60+ FPS при 500+ приложениях.
        self._all_apps = sorted(merged.values(), key=lambda a: a["name"].lower())
        self._apply_filter()

    # ------- internal -------

    def _on_search(self, text: str):
        self._search_text = text.strip().lower()
        self._apply_filter()

    def _set_filter(self, mode: str):
        self._filter_mode = mode
        self._filter_all.setChecked(mode == "all")
        self._filter_protected.setChecked(mode == "protected")
        self._apply_filter()

    def _apply_filter(self):
        text = self._search_text
        mode = self._filter_mode

        def visible(app) -> bool:
            if mode == "protected" and not self.config.is_locked(app["path_lower"]):
                return False
            if text and text not in app["name"].lower() and text not in app["exe"].lower():
                return False
            return True

        shown = [a for a in self._all_apps if visible(a)]
        self._model.set_apps(shown)

        total = len(self._all_apps)
        locked = sum(1 for a in self._all_apps if self.config.is_locked(a["path_lower"]))
        self._count_label.setText(f"{locked} из {total} защищено")

        if shown:
            self._list.show()
            self._empty.hide()
        else:
            self._list.hide()
            if not self._all_apps:
                self._empty.setText(
                    "Список приложений пуст. Нажмите 'Добавить .exe' или запустите сканирование."
                )
            elif mode == "protected":
                self._empty.setText("Нет защищенных приложений")
            else:
                self._empty.setText("Ничего не найдено")
            self._empty.show()

    def _on_toggle(self, path_lower: str, new_locked: bool):
        app_name = ""
        for a in self._all_apps:
            if a["path_lower"] == path_lower:
                app_name = a["name"]
                break
        self.config.set_locked(path_lower, new_locked)
        action = (
            "Приложение добавлено в защиту" if new_locked
            else "Приложение убрано из защиты"
        )
        self.config.add_log(action, app_name, True)

        total = len(self._all_apps)
        locked = sum(1 for a in self._all_apps if self.config.is_locked(a["path_lower"]))
        self._count_label.setText(f"{locked} из {total} защищено")

        if self._filter_mode == "protected" and not new_locked:
            QTimer.singleShot(240, self._apply_filter)

    def _on_add_clicked(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите исполняемый файл", "", "Исполняемые файлы (*.exe)"
        )
        if not path:
            return
        path_lower = path.lower()

        app = {
            "name": Path(path).stem,
            "exe": path,
            "path_lower": path_lower,
        }
        self._manual_apps[path_lower] = app

        if not any(a["path_lower"] == path_lower for a in self._all_apps):
            self._all_apps.append(app)
            self._all_apps.sort(key=lambda a: a["name"].lower())

        self.config.add_locked(path_lower)
        self.config.add_log("Приложение добавлено вручную", app["name"], True)
        self._apply_filter()

    def _on_refresh(self):
        self._refresh_btn.setText("Сканирование...")
        self._refresh_btn.setEnabled(False)
        QTimer.singleShot(200, self._trigger_refresh)

    def _trigger_refresh(self):
        try:
            if self._scanner is not None:
                self._scanner.trigger_refresh()
        finally:
            self._refresh_btn.setText("Обновить")
            self._refresh_btn.setEnabled(True)


class LogPage(QWidget):
    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 16, 32, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("Журнал событий")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 20px; font-weight: 600;")
        header.addWidget(title)
        header.addStretch()

        clear_btn = SecondaryButton("Очистить")
        clear_btn.clicked.connect(self._on_clear)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        self._model = LogListModel(self)
        self._delegate = LogDelegate(self)

        self._list = make_list_view()
        self._list.setModel(self._model)
        self._list.setItemDelegate(self._delegate)
        layout.addWidget(self._list, 1)

        self._empty = QLabel("Журнал пуст")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 13px;")
        self._empty.hide()
        layout.addWidget(self._empty)

    def refresh(self):
        entries = self.config.log
        self._model.set_entries(entries)
        if entries:
            self._list.show()
            self._empty.hide()
        else:
            self._list.hide()
            self._empty.show()

    def _on_clear(self):
        self.config.clear_log()
        self.refresh()


class SecurityPage(QWidget):
    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(_scroll_area_style())
        scroll.viewport().setStyleSheet("background: transparent;")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 16, 32, 24)
        layout.setSpacing(20)

        title = QLabel("Безопасность")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 20px; font-weight: 600;")
        layout.addWidget(title)

        # --- password change card ---
        card = Card()
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 20, 22, 20)
        cl.setSpacing(12)

        t = QLabel("Смена мастер-пароля")
        t.setStyleSheet(f"color: {C.TEXT}; font-size: 14px; font-weight: 600;")
        cl.addWidget(t)

        d = QLabel(
            "Пароль используется для подтверждения запуска защищенных приложений "
            "и доступа к настройкам."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 12px;")
        cl.addWidget(d)

        self._old = PasswordField("Текущий пароль")
        cl.addWidget(self._old)

        self._new = PasswordField("Новый пароль")
        cl.addWidget(self._new)

        self._confirm = PasswordField("Подтвердите новый пароль")
        cl.addWidget(self._confirm)

        btn_row = QHBoxLayout()
        self._change_btn = PrimaryButton("Сменить пароль")
        self._change_btn.clicked.connect(self._on_change_password)
        btn_row.addWidget(self._change_btn)
        btn_row.addStretch()
        cl.addLayout(btn_row)

        self._status = QLabel("")
        self._status.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 12px;")
        self._status.setFixedHeight(18)
        cl.addWidget(self._status)

        card.adjustSize()
        layout.addWidget(card)

        # --- session card ---
        card2 = Card()
        card2.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        cl2 = QVBoxLayout(card2)
        cl2.setContentsMargins(22, 20, 22, 20)
        cl2.setSpacing(10)

        t2 = QLabel("Доверенная сессия")
        t2.setStyleSheet(f"color: {C.TEXT}; font-size: 14px; font-weight: 600;")
        cl2.addWidget(t2)

        d2 = QLabel(
            "Как часто запрашивать пароль при повторном запуске защищенного приложения."
        )
        d2.setWordWrap(True)
        d2.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 12px;")
        cl2.addWidget(d2)

        self._opt_always = OptionRow(
            "Спрашивать всегда",
            "Пароль запрашивается при каждом запуске защищенного приложения",
            "always",
        )
        self._opt_session = OptionRow(
            "Доверенная сессия",
            "Не спрашивать повторно в течение указанного времени",
            "session",
        )
        self._opt_forever = OptionRow(
            "До выхода",
            "Не спрашивать до закрытия приложения",
            "forever",
        )
        for opt in (self._opt_always, self._opt_session, self._opt_forever):
            opt.clicked.connect(self._on_option)
            opt.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            cl2.addWidget(opt)

        minutes_row = QHBoxLayout()
        minutes_row.setContentsMargins(0, 8, 0, 0)
        minutes_row.setSpacing(10)

        minutes_label = QLabel("Длительность сессии:")
        minutes_label.setStyleSheet(f"color: {C.TEXT_DIM}; font-size: 12.5px;")
        minutes_row.addWidget(minutes_label)

        self._minutes_spin = QSpinBox()
        self._minutes_spin.setRange(1, 240)
        self._minutes_spin.setSuffix(" мин")
        self._minutes_spin.setFixedSize(104, 32)
        self._minutes_spin.setStyleSheet(f"""
            QSpinBox {{
                background-color: {C.CARD_HOVER};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }}
            QSpinBox:disabled {{ color: {C.TEXT_MUTED}; }}
        """)
        self._minutes_spin.valueChanged.connect(self._on_minutes)
        minutes_row.addWidget(self._minutes_spin)
        minutes_row.addStretch()

        cl2.addLayout(minutes_row)
        card2.adjustSize()
        layout.addWidget(card2)
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.refresh()

    def refresh(self):
        mode = self.config.session_mode
        self._opt_always.setChecked(mode == "always")
        self._opt_session.setChecked(mode == "session")
        self._opt_forever.setChecked(mode == "forever")
        self._minutes_spin.blockSignals(True)
        self._minutes_spin.setValue(self.config.session_minutes)
        self._minutes_spin.blockSignals(False)
        self._minutes_spin.setEnabled(mode == "session")

    def _on_option(self, mode: str):
        self.config.session_mode = mode
        self.refresh()

    def _on_minutes(self, value: int):
        self.config.session_minutes = value

    def _on_change_password(self):
        old = self._old.text()
        new = self._new.text()
        confirm = self._confirm.text()

        def fail(msg: str):
            self._status.setText(msg)
            self._status.setStyleSheet(f"color: {C.DANGER}; font-size: 12px;")

        if not old or not new or not confirm:
            fail("Заполните все поля")
            return
        if len(new) < 4:
            fail("Пароль слишком короткий (минимум 4 символа)")
            return
        if new != confirm:
            fail("Пароли не совпадают")
            return
        if not self.config.verify_password(old):
            fail("Неверный текущий пароль")
            return

        self.config.set_password(new)
        self.config.add_log("Смена мастер-пароля", "", True)

        self._old.clear()
        self._new.clear()
        self._confirm.clear()
        self._status.setText("Пароль успешно изменен")
        self._status.setStyleSheet(f"color: {C.SUCCESS}; font-size: 12px;")


class SettingsPage(QWidget):
    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 16, 32, 24)
        layout.setSpacing(20)

        title = QLabel("Настройки")
        title.setStyleSheet(f"color: {C.TEXT}; font-size: 20px; font-weight: 600;")
        layout.addWidget(title)

        # --- autostart ---
        card = Card()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 16, 22, 16)
        cl.setSpacing(4)

        row = SettingRow(
            "Автозагрузка Windows",
            "Запускать Process Guard при входе в систему",
        )
        self._autostart_toggle = ToggleSwitch()
        self._autostart_toggle.setChecked(self.config.is_autostart_enabled(), animate=False)
        self._autostart_toggle.toggled.connect(self._on_autostart)
        row.addRight(self._autostart_toggle)
        cl.addWidget(row)
        layout.addWidget(card)

        # --- minimized ---
        card2 = Card()
        cl2 = QVBoxLayout(card2)
        cl2.setContentsMargins(22, 16, 22, 16)
        cl2.setSpacing(4)

        row2 = SettingRow(
            "Запуск в трей",
            "При старте окно не открывается, приложение работает в фоне",
        )
        self._min_toggle = ToggleSwitch()
        self._min_toggle.setChecked(self.config.start_minimized, animate=False)
        self._min_toggle.toggled.connect(self._on_start_minimized)
        row2.addRight(self._min_toggle)
        cl2.addWidget(row2)
        layout.addWidget(card2)

        # --- reset ---
        card3 = Card()
        cl3 = QVBoxLayout(card3)
        cl3.setContentsMargins(22, 16, 22, 16)
        cl3.setSpacing(4)

        row3 = SettingRow(
            "Сброс настроек",
            "Удалить все защищенные приложения, журнал и параметры сессии. "
            "Пароль сохраняется.",
        )
        reset_btn = DangerButton("Сбросить")
        reset_btn.clicked.connect(self._on_reset)
        row3.addRight(reset_btn)
        cl3.addWidget(row3)
        layout.addWidget(card3)

        layout.addStretch()

    def refresh(self):
        self._autostart_toggle.setChecked(self.config.is_autostart_enabled(), animate=False)
        self._min_toggle.setChecked(self.config.start_minimized, animate=False)

    def _on_autostart(self, checked: bool):
        self.config.set_autostart(checked)
        self.config.add_log(
            "Автозагрузка включена" if checked else "Автозагрузка отключена",
            "", True,
        )

    def _on_start_minimized(self, checked: bool):
        self.config.start_minimized = checked

    def _on_reset(self):
        dlg = LockDialog(self.config, "Подтвердите сброс настроек", self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.config.reset_all(keep_password=True)
        self.config.add_log("Настройки сброшены", "", True)
        self.refresh()


class MainWindow(QWidget):
    def __init__(self, config: Config, scanner, guard, parent=None):
        super().__init__(parent)
        self.config = config
        self.scanner = scanner
        self.guard = guard

        # Dialog dedup state:
        # - _active_auth_dialog: single auth dialog (tray / settings / exit)
        # - _active_dialogs: per-exe dialogs for launched protected apps
        self._active_auth_dialog = None
        self._active_dialogs: dict[str, LockDialog] = {}

        self._force_quit = False
        self._geometry_applied = False

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # Минимальный и стартовый размеры. Минимум не даёт Qt сжать окно
        # ниже читаемых габаритов при первом show(), а sizeHint + showEvent
        # гарантируют, что окно реально откроется в 1160x840.
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
        self.resize(STARTUP_WIDTH, STARTUP_HEIGHT)

        self._container = QWidget(self)
        self._container.setObjectName("container")
        self._container.setStyleSheet(f"""
            #container {{
                background-color: {C.BG};
                border: 1px solid {C.BORDER};
                border-radius: 12px;
            }}
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._container)

        main_layout = QHBoxLayout(self._container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- sidebar ---
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(224)
        sidebar.setStyleSheet(f"""
            #sidebar {{
                background-color: {C.BG};
                border-top-left-radius: 12px;
                border-bottom-left-radius: 12px;
            }}
        """)

        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(12, 14, 12, 14)
        sl.setSpacing(4)

        logo_row = QHBoxLayout()
        logo_row.setContentsMargins(10, 0, 0, 12)
        logo_row.setSpacing(10)

        logo_icon = QLabel()
        logo_icon.setPixmap(draw_icon("lock", 20, QColor(C.ACCENT)).pixmap(20, 20))
        logo_icon.setFixedSize(20, 20)
        logo_row.addWidget(logo_icon)

        logo_text = QLabel("Process Guard")
        logo_text.setStyleSheet(f"color: {C.TEXT}; font-size: 13px; font-weight: 600;")
        logo_row.addWidget(logo_text)
        logo_row.addStretch()
        sl.addLayout(logo_row)

        self._nav_buttons = []
        self._nav_apps = NavButton("apps", "Приложения")
        self._nav_log = NavButton("log", "Журнал событий")
        self._nav_security = NavButton("security", "Безопасность")
        self._nav_settings = NavButton("settings", "Настройки")

        for b in (self._nav_apps, self._nav_log, self._nav_security, self._nav_settings):
            sl.addWidget(b)
            self._nav_buttons.append(b)

        sl.addStretch()

        ver = QLabel("v1.0.0")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px;")
        sl.addWidget(ver)

        main_layout.addWidget(sidebar)

        # --- right side ---
        right = QWidget()
        right.setObjectName("right")
        right.setStyleSheet("#right { background-color: transparent; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        self._title_bar = TitleBar()
        self._title_bar.minimize_clicked.connect(self.showMinimized)
        self._title_bar.close_clicked.connect(self.close)
        rl.addWidget(self._title_bar)

        self._stack = QStackedWidget()
        self._apps_page = AppsPage(config)
        self._log_page = LogPage(config)
        self._security_page = SecurityPage(config)
        self._settings_page = SettingsPage(config)

        self._stack.addWidget(self._apps_page)
        self._stack.addWidget(self._log_page)
        self._stack.addWidget(self._security_page)
        self._stack.addWidget(self._settings_page)
        rl.addWidget(self._stack, 1)

        main_layout.addWidget(right, 1)

        # --- nav wiring ---
        self._nav_apps.clicked.connect(lambda: self._switch_tab(0))
        self._nav_log.clicked.connect(lambda: self._switch_tab(1))
        self._nav_security.clicked.connect(lambda: self._switch_tab(2))
        self._nav_settings.clicked.connect(self._on_nav_settings)

        self._current_tab = -1
        self._switch_tab(0)

        # --- scanner wiring ---
        self._apps_page.attach_scanner(self.scanner)
        self.scanner.apps_ready.connect(self._apps_page.on_scanned)

        # --- guard wiring ---
        self.guard.locked_process_detected.connect(self._on_locked_process)

        self._setup_tray()

    # ------- startup geometry -------

    def sizeHint(self) -> QSize:
        return QSize(STARTUP_WIDTH, STARTUP_HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(MIN_WIDTH, MIN_HEIGHT)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._geometry_applied:
            QTimer.singleShot(0, self.apply_startup_geometry)

    def apply_startup_geometry(self):
        """Принудительно ставит окно по центру экрана с размером 1160x840.
        Идемпотентно: повторные вызовы безопасны (флаг _geometry_applied)."""
        if self._geometry_applied:
            return

        screen = QApplication.primaryScreen()
        if screen is None:
            self._geometry_applied = True
            return

        geo = screen.availableGeometry()
        w = min(STARTUP_WIDTH, geo.width())
        h = min(STARTUP_HEIGHT, geo.height())
        x = geo.left() + (geo.width() - w) // 2
        y = geo.top() + (geo.height() - h) // 2

        self.setGeometry(x, y, w, h)

        if self.layout() is not None:
            self.layout().activate()
        if self._container.layout() is not None:
            self._container.layout().activate()

        self._geometry_applied = True

    # ------- tray -------

    def _setup_tray(self):
        self._tray = QSystemTrayIcon()
        self._tray.setIcon(draw_icon("lock", 32, QColor(C.ACCENT)))
        self._tray.setToolTip("Process Guard")
        self._tray.setVisible(True)

        menu = QMenu()
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {C.CARD};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 8px;
                padding: 6px;
            }}
            QMenu::item {{
                padding: 8px 18px;
                border-radius: 4px;
                font-size: 12.5px;
            }}
            QMenu::item:selected {{ background-color: {C.CARD_HOVER}; }}
            QMenu::separator {{
                height: 1px;
                background: {C.BORDER};
                margin: 4px 8px;
            }}
        """)

        open_action = menu.addAction("Открыть Process Guard")
        open_action.triggered.connect(self._on_tray_open)

        menu.addSeparator()

        lock_all_action = menu.addAction("Заблокировать все")
        lock_all_action.triggered.connect(self._on_lock_all)

        menu.addSeparator()

        exit_action = menu.addAction("Выход")
        exit_action.triggered.connect(self._on_exit_clicked)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)

    # ------- tray handlers -------

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self._on_tray_open()

    def _verify_password(self, reason: str) -> bool:
        """Modal password check for tray / settings / exit.
        Only one auth dialog can be open at a time: repeated calls (e.g. user
        double-clicks tray icon while the dialog is showing) raise the existing
        dialog and return False without creating a duplicate."""
        if self._active_auth_dialog is not None and self._active_auth_dialog.isVisible():
            self._active_auth_dialog.raise_()
            self._active_auth_dialog.activateWindow()
            return False
        if not self.config.has_password():
            return True
        dlg = LockDialog(self.config, reason, self)
        self._active_auth_dialog = dlg
        try:
            result = dlg.exec()
        finally:
            self._active_auth_dialog = None
        return result == QDialog.DialogCode.Accepted

    def _on_tray_open(self):
        if not self._verify_password("Доступ к Process Guard"):
            return
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_lock_all(self):
        if not self._verify_password("Сброс доверенных сессий"):
            return
        # Close any app-launch dialogs and kill their pending pids
        for exe_lower, dlg in list(self._active_dialogs.items()):
            try:
                dlg.reject()
            except Exception:
                pass
        self._active_dialogs.clear()
        self.guard.clear_approvals()
        self.config.add_log("Доверенные сессии сброшены", "", True)
        self._tray.showMessage(
            "Process Guard", "Доверенные сессии сброшены",
            QSystemTrayIcon.MessageIcon.Information, 2500,
        )

    def _on_exit_clicked(self):
        if not self._verify_password("Выход из Process Guard"):
            return
        self._force_quit = True
        # Reject open dialogs first (triggers deny_exe -> kills their pending pids)
        for exe_lower, dlg in list(self._active_dialogs.items()):
            try:
                dlg.reject()
            except Exception:
                pass
        self._active_dialogs.clear()
        # Safety net: kill any remaining pending pids so no frozen orphans survive
        try:
            self.guard.deny_all_pending()
        except Exception:
            pass
        self._tray.hide()
        self.scanner.stop()
        self.guard.stop()
        QApplication.instance().quit()

    # ------- navigation -------

    def _on_nav_settings(self):
        if not self._verify_password("Доступ к настройкам"):
            return
        self._switch_tab(3)

    def _switch_tab(self, index: int):
        if index == self._current_tab:
            return
        self._current_tab = index
        for i, btn in enumerate(self._nav_buttons):
            btn.setActive(i == index)
        self._stack.setCurrentIndex(index)

        if index == 1:
            self._log_page.refresh()
        elif index == 2:
            self._security_page.refresh()
        elif index == 3:
            self._settings_page.refresh()

    # ------- locked process handling -------

    def _on_locked_process(self, exe_lower: str, pid: int):
        """One dialog per locked .exe. Same app launched twice -> single dialog
        (raise existing, guard handles all pending pids on accept/deny).
        Different apps -> each gets its own dialog (window-modal, non-blocking)."""
        existing = self._active_dialogs.get(exe_lower)
        if existing is not None:
            if existing.isVisible():
                existing.raise_()
                existing.activateWindow()
                app_name = Path(exe_lower).stem
                self.config.add_log(
                    "Повторная попытка запуска (диалог уже открыт)", app_name, True
                )
                # Guard already suspended this pid; it sits in guard._pending.
                # When dialog resolves, approve_exe/deny_exe handles all pending pids.
                return
            else:
                # Stale reference - clean up and fall through to create new dialog
                self._active_dialogs.pop(exe_lower, None)

        app_name = Path(exe_lower).stem
        self.config.add_log(
            "Обнаружена попытка запуска защищенного приложения", app_name, True
        )

        dlg = LockDialog(
            self.config,
            f"Запуск защищенного приложения: {app_name}",
            self,
            exe_path=exe_lower,
            pid=pid,
        )
        dlg.accepted.connect(lambda e=exe_lower: self._on_app_dialog_accepted(e))
        dlg.rejected.connect(lambda e=exe_lower: self._on_app_dialog_rejected(e))
        self._active_dialogs[exe_lower] = dlg
        dlg.show_window_modal()

    def _on_app_dialog_accepted(self, exe_lower: str):
        self._active_dialogs.pop(exe_lower, None)
        app_name = Path(exe_lower).stem
        self.config.add_log("Запуск приложения разрешен", app_name, True)
        self.guard.approve_exe(exe_lower)

    def _on_app_dialog_rejected(self, exe_lower: str):
        self._active_dialogs.pop(exe_lower, None)
        app_name = Path(exe_lower).stem
        self.config.add_log("Запуск приложения запрещен", app_name, False)
        self.guard.deny_exe(exe_lower)

    # ------- close -------

    def closeEvent(self, e):
        if self._force_quit:
            e.accept()
            return
        e.ignore()
        self.hide()
        try:
            self._tray.showMessage(
                "Process Guard",
                "Приложение продолжает работать в фоне. "
                "Используйте меню трея для выхода.",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
        except Exception:
            pass