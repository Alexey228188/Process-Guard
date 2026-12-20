import math
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QLabel, QLineEdit, QFrame, QHBoxLayout,
    QVBoxLayout, QListView, QStyledItemDelegate, QAbstractItemView,
    QSpinBox, QFileIconProvider, QStyle, QSizePolicy,
)
from PyQt6.QtCore import (
    Qt, QSize, QRectF, QRect, QPoint, QPointF, QTimer, QEvent,
    QAbstractListModel, QModelIndex, QFileInfo, pyqtSignal,
    pyqtProperty, QPropertyAnimation, QEasingCurve,
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QIcon, QPixmap, QFont,
    QPainterPath, QFontMetrics, QRegion,
)


class C:
    """Палитра. Матовый графит, без градиентов и неона."""
    BG = "#121214"
    CARD = "#18181B"
    CARD_HOVER = "#1E1E22"
    BORDER = "#27272A"
    BORDER_LIGHT = "#313136"
    TEXT = "#FAFAFA"
    TEXT_DIM = "#A1A1AA"
    TEXT_MUTED = "#71717A"
    ACCENT = "#3B82F6"
    ACCENT_HOVER = "#2563EB"
    DANGER = "#EF4444"
    SUCCESS = "#22C55E"
    WARNING = "#D97706"
    TRACK_OFF = "#3F3F46"


# ---------------- Icon caches ----------------

_icon_provider = QFileIconProvider()
_icon_cache = {}
_pixmap_cache = {}


def get_file_icon(path: str) -> QIcon:
    if path in _icon_cache:
        return _icon_cache[path]
    try:
        icon = _icon_provider.icon(QFileInfo(path))
    except Exception:
        icon = QIcon()
    _icon_cache[path] = icon
    return icon


def get_file_pixmap(path: str, size: int = 32) -> QPixmap:
    """Ленивая загрузка QPixmap с кэшем по (путь, размер).
    Делегат QListView рисует pixmap напрямую: это значительно быстрее QIcon.paint."""
    key = (path, size)
    cached = _pixmap_cache.get(key)
    if cached is not None:
        return cached

    pm = None
    try:
        icon = _icon_provider.icon(QFileInfo(path))
        if not icon.isNull():
            pm = icon.pixmap(size, size)
    except Exception:
        pm = None

    if pm is None or pm.isNull():
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)

    _pixmap_cache[key] = pm
    return pm


# ---------------- Vector icons ----------------

def draw_icon(kind: str, size: int, color: QColor) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color)
    pen.setWidthF(max(1.4, size * 0.09))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    s = float(size)

    if kind == "apps":
        g = s * 0.16
        cell = (s - g * 3) / 2.0
        for i in range(2):
            for j in range(2):
                x = g + j * (cell + g)
                y = g + i * (cell + g)
                p.drawRoundedRect(QRectF(x, y, cell, cell), cell * 0.18, cell * 0.18)

    elif kind == "log":
        for i in range(4):
            y = s * 0.20 + i * s * 0.20
            x1 = s * 0.22
            x2 = s * 0.78 if i % 2 == 0 else s * 0.62
            p.drawLine(QPointF(x1, y), QPointF(x2, y))

    elif kind == "security":
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.14)
        path.lineTo(s * 0.82, s * 0.26)
        path.lineTo(s * 0.82, s * 0.56)
        path.cubicTo(s * 0.82, s * 0.78, s * 0.66, s * 0.90, s * 0.50, s * 0.94)
        path.cubicTo(s * 0.34, s * 0.90, s * 0.18, s * 0.78, s * 0.18, s * 0.56)
        path.lineTo(s * 0.18, s * 0.26)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.36, s * 0.52), QPointF(s * 0.47, s * 0.63))
        p.drawLine(QPointF(s * 0.47, s * 0.63), QPointF(s * 0.66, s * 0.42))

    elif kind == "settings":
        cx, cy = s * 0.5, s * 0.5
        r_inner = s * 0.14
        r_mid = s * 0.26
        for i in range(8):
            ang = i * math.pi / 4.0
            x1 = cx + math.cos(ang) * r_mid
            y1 = cy + math.sin(ang) * r_mid
            x2 = cx + math.cos(ang) * (r_mid * 1.42)
            y2 = cy + math.sin(ang) * (r_mid * 1.42)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.drawEllipse(QPointF(cx, cy), r_mid, r_mid)
        p.drawEllipse(QPointF(cx, cy), r_inner, r_inner)

    elif kind == "search":
        p.drawEllipse(QPointF(s * 0.43, s * 0.43), s * 0.22, s * 0.22)
        p.drawLine(QPointF(s * 0.59, s * 0.59), QPointF(s * 0.79, s * 0.79))

    elif kind == "minimize":
        p.drawLine(QPointF(s * 0.26, s * 0.52), QPointF(s * 0.74, s * 0.52))

    elif kind == "close":
        p.drawLine(QPointF(s * 0.30, s * 0.30), QPointF(s * 0.70, s * 0.70))
        p.drawLine(QPointF(s * 0.70, s * 0.30), QPointF(s * 0.30, s * 0.70))

    elif kind == "lock":
        p.drawRoundedRect(QRectF(s * 0.26, s * 0.46, s * 0.48, s * 0.38), s * 0.06, s * 0.06)
        path = QPainterPath()
        path.moveTo(s * 0.36, s * 0.46)
        path.lineTo(s * 0.36, s * 0.34)
        path.cubicTo(s * 0.36, s * 0.22, s * 0.64, s * 0.22, s * 0.64, s * 0.34)
        path.lineTo(s * 0.64, s * 0.46)
        p.drawPath(path)
        p.drawEllipse(QPointF(s * 0.50, s * 0.65), s * 0.045, s * 0.045)

    elif kind == "add":
        p.drawLine(QPointF(s * 0.50, s * 0.24), QPointF(s * 0.50, s * 0.76))
        p.drawLine(QPointF(s * 0.24, s * 0.50), QPointF(s * 0.76, s * 0.50))

    elif kind == "refresh":
        p.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 40 * 16, 280 * 16)
        p.drawLine(QPointF(s * 0.74, s * 0.36), QPointF(s * 0.76, s * 0.20))
        p.drawLine(QPointF(s * 0.74, s * 0.36), QPointF(s * 0.60, s * 0.32))

    elif kind == "warning":
        # Треугольник с восклицательным знаком
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.12)
        path.lineTo(s * 0.90, s * 0.86)
        path.lineTo(s * 0.10, s * 0.86)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.50, s * 0.40), QPointF(s * 0.50, s * 0.62))
        p.drawEllipse(QPointF(s * 0.50, s * 0.74), s * 0.024, s * 0.024)

    p.end()
    return QIcon(pm)


# ---------------- ToggleSwitch ----------------

class ToggleSwitch(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._checked = False
        self._offset = 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    @pyqtProperty(float)
    def offset(self):
        return self._offset

    @offset.setter
    def offset(self, v):
        self._offset = float(v)
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animate: bool = True):
        if self._checked == bool(checked):
            self.offset = 1.0 if checked else 0.0
            return
        self._checked = bool(checked)
        target = 1.0 if self._checked else 0.0
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._offset)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._anim.stop()
            self.offset = target
        self.toggled.emit(self._checked)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0, 0, self.width(), self.height())
        off, on = QColor(C.TRACK_OFF), QColor(C.ACCENT)
        pos = self._offset
        track = QColor(
            int(off.red() + (on.red() - off.red()) * pos),
            int(off.green() + (on.green() - off.green()) * pos),
            int(off.blue() + (on.blue() - off.blue()) * pos),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)

        margin = 2.5
        d = r.height() - margin * 2
        x = r.left() + margin + (r.width() - d - margin * 2) * pos
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, r.top() + margin, d, d))
        p.end()


# ---------------- IconButton / NavButton ----------------

class IconButton(QPushButton):
    def __init__(self, kind: str, size: int = 32, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C.CARD_HOVER))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 6, 6)
        color = QColor(C.TEXT) if self._hover else QColor(C.TEXT_DIM)
        icon = draw_icon(self._kind, 16, color)
        icon.paint(p, self.rect(), Qt.AlignmentFlag.AlignCenter)
        p.end()


class NavButton(QPushButton):
    def __init__(self, kind: str, text: str, parent=None):
        super().__init__(text, parent)
        self._kind = kind
        self._active = False
        self._indicator = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(40)
        self._anim = QPropertyAnimation(self, b"indicator", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    @pyqtProperty(float)
    def indicator(self):
        return self._indicator

    @indicator.setter
    def indicator(self, v):
        self._indicator = float(v)
        self.update()

    def setActive(self, active: bool):
        if self._active == bool(active):
            return
        self._active = bool(active)
        self._anim.stop()
        self._anim.setStartValue(self._indicator)
        self._anim.setEndValue(1.0 if self._active else 0.0)
        self._anim.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect()
        pos = self._indicator
        if pos > 0.005:
            tint = QColor(59, 130, 246, int(30 * pos))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(QRectF(rect).adjusted(6, 2, -6, -2), 6, 6)
            bar_h = (rect.height() - 16) * pos
            bar_rect = QRectF(2.0, (rect.height() - bar_h) / 2.0, 3.0, bar_h)
            p.setBrush(QColor(C.ACCENT))
            p.drawRoundedRect(bar_rect, 1.5, 1.5)

        text_color = QColor(C.TEXT) if self._active else QColor(C.TEXT_DIM)
        icon = draw_icon(self._kind, 18, text_color)
        icon.paint(p, QRect(14, (rect.height() - 18) // 2, 18, 18))

        f = QFont("Segoe UI", 9)
        f.setWeight(QFont.Weight.Medium if self._active else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(text_color)
        p.drawText(rect.adjusted(42, 0, -8, 0),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   self.text())
        p.end()


# ---------------- Cards / Buttons / Inputs ----------------

class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(f"""
            #card {{
                background-color: {C.CARD};
                border: 1px solid {C.BORDER};
                border-radius: 10px;
            }}
        """)


class PrimaryButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {C.ACCENT};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 0 18px;
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {C.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: #1D4ED8; }}
            QPushButton:disabled {{ background-color: {C.TRACK_OFF}; color: {C.TEXT_MUTED}; }}
        """)


class SecondaryButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {C.CARD};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background-color: {C.CARD_HOVER};
                border: 1px solid {C.BORDER_LIGHT};
            }}
        """)


class DangerButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {C.DANGER};
                border: 1px solid {C.DANGER};
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12.5px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {C.DANGER};
                color: white;
            }}
        """)


class FilterButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {C.TEXT_DIM};
                border: 1px solid transparent;
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                color: {C.TEXT};
                background-color: {C.CARD};
            }}
            QPushButton:checked {{
                background-color: {C.CARD};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
            }}
        """)


class PasswordField(QLineEdit):
    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setFixedHeight(36)
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {C.CARD_HOVER};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 8px;
                padding: 0 12px;
                font-size: 12.5px;
            }}
            QLineEdit:focus {{ border: 1px solid {C.ACCENT}; }}
            QLineEdit:disabled {{ color: {C.TEXT_MUTED}; }}
        """)


class SearchInput(QFrame):
    textChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self._focused = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(8)

        icon = QLabel()
        icon.setPixmap(draw_icon("search", 16, QColor(C.TEXT_MUTED)).pixmap(16, 16))
        icon.setFixedSize(16, 16)
        layout.addWidget(icon)

        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Поиск приложений")
        self._edit.setFrame(False)
        self._edit.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                color: {C.TEXT};
                border: none;
                font-size: 13px;
                selection-background-color: {C.ACCENT};
            }}
        """)
        self._edit.installEventFilter(self)
        self._edit.textChanged.connect(self.textChanged)
        layout.addWidget(self._edit, 1)

    def eventFilter(self, obj, event):
        if obj is self._edit:
            et = event.type()
            if et == QEvent.Type.FocusIn:
                self._focused = True
                self.update()
            elif et == QEvent.Type.FocusOut:
                self._focused = False
                self.update()
        return super().eventFilter(obj, event)

    def text(self) -> str:
        return self._edit.text()

    def clear(self):
        self._edit.clear()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        border = QColor(C.ACCENT) if self._focused else QColor(C.BORDER)
        p.setPen(QPen(border, 1))
        p.setBrush(QColor(C.CARD))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        p.end()


# ---------------- OptionRow (исправлен: без фиксированной высоты, с wordWrap) ----------------

class OptionRow(QWidget):
    clicked = pyqtSignal(str)

    def __init__(self, title: str, description: str, mode: str, parent=None):
        super().__init__(parent)
        self._mode = mode
        self._checked = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(44, 12, 16, 14)
        layout.setSpacing(4)

        t = QLabel(title)
        t.setStyleSheet(f"color: {C.TEXT}; font-size: 12.5px; font-weight: 500;")
        t.setWordWrap(True)
        layout.addWidget(t)

        d = QLabel(description)
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px; line-height: 1.3;")
        layout.addWidget(d)

    def setChecked(self, checked: bool):
        if self._checked == checked:
            return
        self._checked = checked
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._mode)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._checked:
            p.setPen(QPen(QColor(C.ACCENT), 1))
            p.setBrush(QColor(59, 130, 246, 22))
        else:
            p.setPen(QPen(QColor(C.BORDER), 1))
            p.setBrush(QColor(C.CARD_HOVER))
        p.drawRoundedRect(r, 8, 8)

        # Радио-индикатор: строго по вертикали заголовка (отступ сверху 12 + половина строки ~10)
        cx, cy = 22.0, 22.0
        ring = QColor(C.ACCENT) if self._checked else QColor(C.TEXT_MUTED)
        p.setPen(QPen(ring, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(cx - 8, cy - 8, 16, 16))
        if self._checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C.ACCENT))
            p.drawEllipse(QRectF(cx - 4, cy - 4, 8, 8))
        p.end()


class SettingRow(QWidget):
    def __init__(self, title: str, description: str, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color: {C.TEXT}; font-size: 13px; font-weight: 500;")
        text_col.addWidget(t)
        d = QLabel(description)
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11.5px;")
        text_col.addWidget(d)
        layout.addLayout(text_col, 1)

    def addRight(self, w):
        self.layout().addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)


# ---------------- TitleBar ----------------

class TitleBar(QWidget):
    minimize_clicked = pyqtSignal()
    close_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(48)
        self._drag_pos = None
        self.setObjectName("titlebar")
        self.setStyleSheet("#titlebar { background: transparent; }")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 10, 0)
        layout.setSpacing(4)
        layout.addStretch()

        self._min_btn = IconButton("minimize", 32)
        self._min_btn.clicked.connect(self.minimize_clicked)
        layout.addWidget(self._min_btn)

        self._close_btn = IconButton("close", 32)
        self._close_btn.clicked.connect(self.close_clicked)
        layout.addWidget(self._close_btn)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.window().frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            self.window().move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None


# ---------------- App list model / delegate (виртуализация + pixmap cache) ----------------

class AppListModel(QAbstractListModel):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self._config = config
        self._apps = []

    def set_apps(self, apps):
        self.beginResetModel()
        self._apps = list(apps)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._apps)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._apps):
            return None
        app = self._apps[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return app.get("name", "")
        if role == Qt.ItemDataRole.DecorationRole:
            # Ленивая загрузка pixmap + кэш: главный источник 60+ FPS при скролле
            exe = app.get("exe", "")
            if not exe:
                return None
            return get_file_pixmap(exe, 32)
        if role == Qt.ItemDataRole.UserRole:
            return app.get("path_lower", "")
        if role == Qt.ItemDataRole.UserRole + 1:
            return self._config.is_locked(app.get("path_lower", ""))
        if role == Qt.ItemDataRole.UserRole + 2:
            return app.get("exe", "")
        return None


# Кэшированные шрифты (создание QFont в paint() дорогое)
_FONT_TITLE = QFont("Segoe UI", 9)
_FONT_TITLE.setWeight(QFont.Weight.Medium)
_FONT_SUB = QFont("Segoe UI", 8)


class AppDelegate(QStyledItemDelegate):
    toggle_requested = pyqtSignal(str, bool)

    ROW_H = 60
    TOGGLE_W = 40
    TOGGLE_H = 22

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self._anim = {}
        self._target = {}
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def _toggle_pos(self, path_lower: str, locked: bool) -> float:
        if path_lower in self._anim:
            return self._anim[path_lower]
        return 1.0 if locked else 0.0

    def _start_anim(self, path_lower: str, target: float):
        self._target[path_lower] = target
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self):
        done = True
        for k in list(self._target.keys()):
            cur = self._anim.get(k, 0.0)
            tgt = self._target[k]
            diff = tgt - cur
            if abs(diff) > 0.01:
                self._anim[k] = cur + diff * 0.28
                done = False
            else:
                self._anim[k] = tgt
                del self._target[k]
        view = self.parent()
        try:
            if view is not None:
                view.viewport().update()
        except Exception:
            pass
        if done and not self._target:
            self._timer.stop()

    def sizeHint(self, option, index):
        return QSize(0, self.ROW_H)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = option.rect
        path_lower = index.data(Qt.ItemDataRole.UserRole) or ""
        locked = bool(index.data(Qt.ItemDataRole.UserRole + 1))
        name = index.data(Qt.ItemDataRole.DisplayRole) or ""
        exe = index.data(Qt.ItemDataRole.UserRole + 2) or ""
        pixmap = index.data(Qt.ItemDataRole.DecorationRole)

        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, QColor(C.CARD_HOVER))

        icon_rect = QRect(rect.left() + 14, rect.center().y() - 15, 30, 30)
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            painter.drawPixmap(icon_rect, pixmap)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(C.BORDER))
            painter.drawRoundedRect(icon_rect, 6, 6)

        text_left = rect.left() + 56
        text_width = max(60, rect.width() - 56 - 14 - self.TOGGLE_W - 16)

        painter.setFont(_FONT_TITLE)
        painter.setPen(QColor(C.TEXT))
        fm = painter.fontMetrics()
        elided_name = fm.elidedText(name, Qt.TextElideMode.ElideRight, text_width)
        painter.drawText(QRect(text_left, rect.top() + 10, text_width, 20),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         elided_name)

        painter.setFont(_FONT_SUB)
        painter.setPen(QColor(C.TEXT_MUTED))
        fm2 = painter.fontMetrics()
        elided_path = fm2.elidedText(exe, Qt.TextElideMode.ElideMiddle, text_width)
        painter.drawText(QRect(text_left, rect.top() + 30, text_width, 18),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         elided_path)

        toggle_rect = self._toggle_rect(rect)
        pos = self._toggle_pos(path_lower, locked)
        self._paint_toggle(painter, QRectF(toggle_rect), pos)

        painter.setPen(QPen(QColor(C.BORDER), 1))
        painter.drawLine(rect.left() + 56, rect.bottom() - 1, rect.right() - 14, rect.bottom() - 1)

        painter.restore()

    def _toggle_rect(self, item_rect: QRect) -> QRect:
        return QRect(
            item_rect.right() - 14 - self.TOGGLE_W,
            item_rect.center().y() - self.TOGGLE_H // 2,
            self.TOGGLE_W,
            self.TOGGLE_H,
        )

    def _paint_toggle(self, p: QPainter, rect: QRectF, pos: float):
        off, on = QColor(C.TRACK_OFF), QColor(C.ACCENT)
        track = QColor(
            int(off.red() + (on.red() - off.red()) * pos),
            int(off.green() + (on.green() - off.green()) * pos),
            int(off.blue() + (on.blue() - off.blue()) * pos),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)
        margin = 2.5
        d = rect.height() - margin * 2
        x = rect.left() + margin + (rect.width() - d - margin * 2) * pos
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, rect.top() + margin, d, d))

    def editorEvent(self, event, model, option, index):
        if event.type() == QEvent.Type.MouseButtonRelease:
            pos = event.position().toPoint()
            toggle_rect = self._toggle_rect(option.rect)
            if toggle_rect.contains(pos):
                path_lower = index.data(Qt.ItemDataRole.UserRole) or ""
                locked = bool(index.data(Qt.ItemDataRole.UserRole + 1))
                new_state = not locked
                if path_lower not in self._anim:
                    self._anim[path_lower] = 1.0 if locked else 0.0
                self._start_anim(path_lower, 1.0 if new_state else 0.0)
                self.toggle_requested.emit(path_lower, new_state)
                return True
        return False


# ---------------- Log list ----------------

class LogListModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries = []

    def set_entries(self, entries):
        self.beginResetModel()
        self._entries = list(entries)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._entries)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._entries):
            return None
        if role == Qt.ItemDataRole.UserRole:
            return self._entries[index.row()]
        return None


class LogDelegate(QStyledItemDelegate):
    ROW_H = 62

    def sizeHint(self, option, index):
        return QSize(0, self.ROW_H)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        entry = index.data(Qt.ItemDataRole.UserRole) or {}
        rect = option.rect

        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, QColor(C.CARD_HOVER))

        success = bool(entry.get("success"))
        dot = QColor(C.SUCCESS) if success else QColor(C.DANGER)
        cx = rect.left() + 20
        cy = rect.center().y()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot)
        painter.drawEllipse(QRectF(cx - 4, cy - 4, 8, 8))

        painter.setFont(_FONT_TITLE)
        painter.setPen(QColor(C.TEXT))
        event_text = entry.get("event", "")
        painter.drawText(QRect(rect.left() + 40, rect.top() + 10, rect.width() - 130, 22),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         event_text)

        painter.setFont(_FONT_SUB)
        painter.setPen(QColor(C.TEXT_MUTED))

        raw_time = entry.get("time", "")
        short_time = raw_time
        try:
            short_time = raw_time.split("T")[1].replace(":", ".")
        except Exception:
            pass
        app = entry.get("app", "")
        subtitle = f"{app}  {short_time}".strip() if app else short_time
        painter.drawText(QRect(rect.left() + 40, rect.top() + 32, rect.width() - 60, 18),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         subtitle)

        painter.setPen(QPen(QColor(C.BORDER), 1))
        painter.drawLine(rect.left() + 40, rect.bottom() - 1, rect.right() - 14, rect.bottom() - 1)

        painter.restore()


# ---------------- Reusable list view ----------------

def make_list_view() -> QListView:
    v = QListView()
    v.setUniformItemSizes(True)  # оптимизация: делегат возвращает единый sizeHint
    v.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    v.setMouseTracking(True)
    v.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    v.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    v.setFrameShape(QFrame.Shape.NoFrame)
    v.setStyleSheet("""
        QListView {
            background: transparent;
            border: none;
            outline: none;
        }
        QScrollBar:vertical {
            background: transparent;
            width: 10px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #3F3F46;
            border-radius: 5px;
            min-height: 30px;
        }
        QScrollBar::handle:vertical:hover { background: #52525B; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    """)
    v.viewport().setStyleSheet("background: transparent;")
    return v