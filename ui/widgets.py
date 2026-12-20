import math
from datetime import datetime
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtCore import QByteArray

from PyQt6.QtWidgets import (
    QWidget, QPushButton, QLabel, QLineEdit, QFrame, QHBoxLayout,
    QVBoxLayout, QListView, QStyledItemDelegate, QAbstractItemView,
    QSpinBox, QAbstractSpinBox, QFileIconProvider, QStyle, QSizePolicy,
)
from PyQt6.QtCore import (
    Qt, QSize, QRectF, QRect, QPoint, QPointF, QTimer, QEvent, QObject,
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
    # Официальные векторные контуры логотипов. fill="currentColor" заменяется
# на актуальный цвет при отрисовке через SvgIconButton._render_icon.
GITHUB_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
    'fill="currentColor">'
    '<path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 '
    '8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04'
    '-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7'
    'c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 '
    '1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605'
    '-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22'
    '-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 '
    '1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 '
    '3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 '
    '0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 '
    '2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 '
    '12.297c0-6.627-5.373-12-12-12"/>'
    '</svg>'
)

DISCORD_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
    'fill="currentColor">'
    '<path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 '
    '0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 '
    '0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 '
    '19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 '
    '13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 '
    '3.03.078.078 0 0 0 .084-.028c.462-.63.874-1.295 1.226-1.994a.076'
    '.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 '
    '1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 '
    '1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198'
    '.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892'
    '.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 '
    '0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032'
    '-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03z'
    'M8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 '
    '2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418'
    '-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333'
    '.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 '
    '2.418-2.157 2.418z"/>'
    '</svg>'
)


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

    elif kind == "maximize":
        p.drawRect(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52))

    elif kind == "restore":
        p.drawRect(QRectF(s * 0.16, s * 0.32, s * 0.52, s * 0.52))
        path = QPainterPath()
        path.moveTo(s * 0.32, s * 0.32)
        path.lineTo(s * 0.32, s * 0.16)
        path.lineTo(s * 0.84, s * 0.16)
        path.lineTo(s * 0.84, s * 0.68)
        p.drawPath(path)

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
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.12)
        path.lineTo(s * 0.90, s * 0.86)
        path.lineTo(s * 0.10, s * 0.86)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.50, s * 0.40), QPointF(s * 0.50, s * 0.62))
        p.drawEllipse(QPointF(s * 0.50, s * 0.74), s * 0.024, s * 0.024)

    elif kind == "github":
        # Упрощенный GitHub mark: круг + силуэт кота (голова + уши + изгиб тела)
        cx, cy = s * 0.5, s * 0.5
        r = s * 0.42
        p.drawEllipse(QPointF(cx, cy), r, r)
        # Голова (круг в верхней части)
        p.drawEllipse(QPointF(cx, cy - r * 0.10), r * 0.45, r * 0.45)
        # Левое ухо
        p.drawLine(QPointF(cx - r * 0.32, cy - r * 0.35),
                   QPointF(cx - r * 0.52, cy - r * 0.82))
        p.drawLine(QPointF(cx - r * 0.52, cy - r * 0.82),
                   QPointF(cx - r * 0.05, cy - r * 0.52))
        # Правое ухо
        p.drawLine(QPointF(cx + r * 0.32, cy - r * 0.35),
                   QPointF(cx + r * 0.52, cy - r * 0.82))
        p.drawLine(QPointF(cx + r * 0.52, cy - r * 0.82),
                   QPointF(cx + r * 0.05, cy - r * 0.52))
        # Нижняя часть (тело/хвост)
        p.drawArc(QRectF(cx - r * 0.55, cy + r * 0.10, r * 1.10, r * 0.70),
                  180 * 16, 180 * 16)

    elif kind == "discord":
        # Упрощенный Discord mark: контроллер-подобная форма + два глаза
        cx, cy = s * 0.5, s * 0.5
        bw = s * 0.72
        bh = s * 0.52
        p.drawRoundedRect(
            QRectF(cx - bw / 2, cy - bh / 2, bw, bh),
            bh * 0.45, bh * 0.45,
        )
        # Левый и правый "рожки" контроллера
        p.drawArc(QRectF(cx - bw / 2 - bh * 0.18, cy - bh * 0.30,
                         bh * 0.45, bh * 0.60),
                  90 * 16, 180 * 16)
        p.drawArc(QRectF(cx + bw / 2 - bh * 0.27, cy - bh * 0.30,
                         bh * 0.45, bh * 0.60),
                  -90 * 16, 180 * 16)
        # Два глаза
        eye_r = s * 0.05
        eye_y = cy - s * 0.02
        p.drawEllipse(QPointF(cx - s * 0.13, eye_y), eye_r, eye_r)
        p.drawEllipse(QPointF(cx + s * 0.13, eye_y), eye_r, eye_r)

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

    def set_kind(self, kind: str):
        self._kind = kind
        self.update()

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
class SvgIconButton(QPushButton):
    """Квадратная кнопка с векторной SVG-иконкой и hover-подсветкой.
    SVG-контент должен использовать fill="currentColor" - цвет подменяется
    перед рендерингом. Иконка рендерится через QSvgRenderer в QPixmap с
    учетом devicePixelRatio() для четкости на 100/125/150% DPI Windows."""

    def __init__(self, svg_data: str, color: str, hover_color: str,
                 hover_bg, hover_border: str, size: int = 28,
                 icon_size: int = 16, parent=None):
        super().__init__(parent)
        self._svg_data = svg_data
        self._color = color
        self._hover_color = hover_color
        self._hover_bg = QColor(hover_bg) if isinstance(hover_bg, str) else hover_bg
        self._hover_border = hover_border
        self._icon_size = icon_size
        self._hover = False
        self._icon_cache: dict = {}
        self._last_dpr = 0.0

        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)

    def _render_icon(self, color: str) -> QPixmap:
        cached = self._icon_cache.get(color)
        if cached is not None:
            return cached

        dpr = self.devicePixelRatioF() or 1.0
        physical = max(1, int(round(self._icon_size * dpr)))

        svg_colored = self._svg_data.replace("currentColor", color)
        renderer = QSvgRenderer()
        renderer.load(QByteArray(svg_colored.encode("utf-8")))

        pm = QPixmap(physical, physical)
        pm.fill(Qt.GlobalColor.transparent)
        pm.setDevicePixelRatio(dpr)

        painter = QPainter(pm)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        # Painter в логических координатах (DPR применён к pm)
        renderer.render(painter, QRectF(0, 0, self._icon_size, self._icon_size))
        painter.end()

        self._icon_cache[color] = pm
        return pm

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        # Если окно переместили на монитор с другим DPI - сбрасываем кэш
        current_dpr = self.devicePixelRatioF() or 1.0
        if current_dpr != self._last_dpr:
            self._icon_cache.clear()
            self._last_dpr = current_dpr

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if self._hover:
            bg = self._hover_bg
            border = QColor(self._hover_border)
        else:
            bg = QColor(C.CARD)
            border = QColor(C.BORDER)

        p.setPen(QPen(border, 1))
        p.setBrush(bg)
        p.drawRoundedRect(r, 6, 6)

        color = self._hover_color if self._hover else self._color
        pm = self._render_icon(color)

        x = (self.width() - self._icon_size) // 2
        y = (self.height() - self._icon_size) // 2

        # pixmap имеет DPR - drawPixmap отрисует в логических координатах
        p.drawPixmap(QPointF(x, y), pm)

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
            QPushButton:disabled {{ color: {C.TEXT_MUTED}; }}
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


# ---------------- OptionRow ----------------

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
        d.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px;")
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
    maximize_clicked = pyqtSignal()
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

        self._max_btn = IconButton("maximize", 32)
        self._max_btn.clicked.connect(self.maximize_clicked)
        layout.addWidget(self._max_btn)

        self._close_btn = IconButton("close", 32)
        self._close_btn.clicked.connect(self.close_clicked)
        layout.addWidget(self._close_btn)

    def set_maximized(self, maximized: bool):
        self._max_btn.set_kind("restore" if maximized else "maximize")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                e.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            if self.window().isMaximized():
                return
            self.window().move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.maximize_clicked.emit()


# ---------------- Frameless resizer ----------------

class _ResizeHandle(QWidget):
    """Невидимый виджет-полоса на краю окна. Перехватывает mouse press и
    запускает системный ресайз (startSystemResize) либо fallback на ручной
    ресайз через setGeometry, если платформа не поддерживает системный."""

    def __init__(self, window, edges):
        super().__init__(window)
        self._edges = edges
        self._window = window
        self._pressed = False
        self._start_geo = None
        self._start_mouse = None
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setStyleSheet("background: transparent;")

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        handle = self._window.windowHandle()
        if handle is not None:
            try:
                if handle.startSystemResize(self._edges):
                    return
            except Exception:
                pass
        # Fallback: manual resize
        self._pressed = True
        self._start_geo = self._window.geometry()
        self._start_mouse = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if not self._pressed:
            return
        dx = e.globalPosition().toPoint().x() - self._start_mouse.x()
        dy = e.globalPosition().toPoint().y() - self._start_mouse.y()
        g = self._start_geo
        x, y, w, h = g.x(), g.y(), g.width(), g.height()

        if self._edges & Qt.Edge.LeftEdge:
            x += dx
            w -= dx
        if self._edges & Qt.Edge.RightEdge:
            w += dx
        if self._edges & Qt.Edge.TopEdge:
            y += dy
            h -= dy
        if self._edges & Qt.Edge.BottomEdge:
            h += dy

        min_w = self._window.minimumWidth()
        min_h = self._window.minimumHeight()
        if w < min_w:
            if self._edges & Qt.Edge.LeftEdge:
                x = g.x() + g.width() - min_w
            w = min_w
        if h < min_h:
            if self._edges & Qt.Edge.TopEdge:
                y = g.y() + g.height() - min_h
            h = min_h

        self._window.setGeometry(x, y, w, h)

    def mouseReleaseEvent(self, e):
        self._pressed = False


class FramelessResizer(QObject):
    """8 невидимых краевых виджетов для ресайза безрамочного окна."""

    def __init__(self, window, margin: int = 6):
        super().__init__(window)
        self._window = window
        self._margin = margin
        self._widgets = {}
        self._build()
        window.installEventFilter(self)
        self._reposition()

    def _build(self):
        specs = [
            ("top", Qt.Edge.TopEdge, Qt.CursorShape.SizeVerCursor),
            ("bottom", Qt.Edge.BottomEdge, Qt.CursorShape.SizeVerCursor),
            ("left", Qt.Edge.LeftEdge, Qt.CursorShape.SizeHorCursor),
            ("right", Qt.Edge.RightEdge, Qt.CursorShape.SizeHorCursor),
            ("tl", Qt.Edge.TopEdge | Qt.Edge.LeftEdge, Qt.CursorShape.SizeFDiagCursor),
            ("tr", Qt.Edge.TopEdge | Qt.Edge.RightEdge, Qt.CursorShape.SizeBDiagCursor),
            ("bl", Qt.Edge.BottomEdge | Qt.Edge.LeftEdge, Qt.CursorShape.SizeBDiagCursor),
            ("br", Qt.Edge.BottomEdge | Qt.Edge.RightEdge, Qt.CursorShape.SizeFDiagCursor),
        ]
        for name, edges, cursor in specs:
            w = _ResizeHandle(self._window, edges)
            w.setCursor(cursor)
            w.show()
            self._widgets[name] = w

    def _reposition(self):
        if self._window.isMaximized() or self._window.isFullScreen():
            for w in self._widgets.values():
                w.hide()
            return
        for w in self._widgets.values():
            w.show()

        w = self._window.width()
        h = self._window.height()
        m = self._margin
        c = m * 2

        geo = {
            "top": (m, 0, w - 2 * m, m),
            "bottom": (m, h - m, w - 2 * m, m),
            "left": (0, m, m, h - 2 * m),
            "right": (w - m, m, m, h - 2 * m),
            "tl": (0, 0, c, c),
            "tr": (w - c, 0, c, c),
            "bl": (0, h - c, c, c),
            "br": (w - c, h - c, c, c),
        }
        for name, widget in self._widgets.items():
            x, y, ww, hh = geo[name]
            widget.setGeometry(x, y, ww, hh)
            widget.raise_()

    def eventFilter(self, obj, event):
        if obj is self._window and event.type() == QEvent.Type.Resize:
            self._reposition()
        return super().eventFilter(obj, event)


# ---------------- App list model / delegate ----------------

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


_FONT_TITLE = QFont("Segoe UI", 9)
_FONT_TITLE.setWeight(QFont.Weight.Medium)
_FONT_SUB = QFont("Segoe UI", 8)


class AppDelegate(QStyledItemDelegate):
    toggle_requested = pyqtSignal(str, bool)
    row_clicked = pyqtSignal(str)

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
        self._press_in_toggle = False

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
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            toggle_rect = self._toggle_rect(option.rect)
            self._press_in_toggle = toggle_rect.contains(pos)
            return False

        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            path_lower = index.data(Qt.ItemDataRole.UserRole) or ""
            if self._press_in_toggle:
                pos = event.position().toPoint()
                toggle_rect = self._toggle_rect(option.rect)
                if toggle_rect.contains(pos):
                    locked = bool(index.data(Qt.ItemDataRole.UserRole + 1))
                    new_state = not locked
                    if path_lower not in self._anim:
                        self._anim[path_lower] = 1.0 if locked else 0.0
                    self._start_anim(path_lower, 1.0 if new_state else 0.0)
                    self.toggle_requested.emit(path_lower, new_state)
                    return True
            else:
                self.row_clicked.emit(path_lower)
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
        # Формат ДД.ММ.ГГГГ ЧЧ:ММ
        formatted_time = raw_time
        try:
            dt = datetime.fromisoformat(raw_time)
            formatted_time = dt.strftime("%d.%m.%Y %H:%M")
        except Exception:
            pass

        app = entry.get("app", "")
        subtitle = f"{app}  {formatted_time}".strip() if app else formatted_time
        painter.drawText(QRect(rect.left() + 40, rect.top() + 32, rect.width() - 60, 18),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         subtitle)

        painter.setPen(QPen(QColor(C.BORDER), 1))
        painter.drawLine(rect.left() + 40, rect.bottom() - 1, rect.right() - 14, rect.bottom() - 1)

        painter.restore()


# ---------------- Reusable list view ----------------

def make_list_view() -> QListView:
    v = QListView()
    v.setUniformItemSizes(True)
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


# ---------------- +/- step buttons (для длительности сессии) ----------------

def make_step_button(text: str) -> QPushButton:
    btn = QPushButton(text)
    btn.setFixedSize(32, 32)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setAutoRepeat(False)
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {C.CARD_HOVER};
            color: {C.TEXT};
            border: 1px solid {C.BORDER};
            border-radius: 6px;
            font-size: 16px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {C.BORDER};
            border: 1px solid {C.BORDER_LIGHT};
        }}
        QPushButton:pressed {{
            background-color: {C.ACCENT};
            color: white;
        }}
        QPushButton:disabled {{
            color: {C.TEXT_MUTED};
        }}
    """)
    return btn