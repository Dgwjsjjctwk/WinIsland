"""Собственные виджеты острова: иконки, вкладки, эквалайзер, обложка, кольцо таймера.

Всё рисуется вручную через QPainter: чётко на любом масштабе экрана и без зависимости
от эмодзи-шрифтов.
"""

import math

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QAbstractButton, QWidget

from .theme import mix, theme


def _c(value: str) -> QColor:
    return QColor(value)


# ---------------------------------------------------------------- иконки
def draw_icon(p: QPainter, name: str, color: QColor) -> None:
    """Рисует иконку на сетке 24x24 (painter уже сдвинут и отмасштабирован)."""
    pen = QPen(color, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()

    if name == "play":
        path.moveTo(8, 5.5)
        path.lineTo(18.5, 12)
        path.lineTo(8, 18.5)
        path.closeSubpath()
        p.setBrush(color)
    elif name == "pause":
        path.addRoundedRect(6.5, 5, 3.6, 14, 1.4, 1.4)
        path.addRoundedRect(13.9, 5, 3.6, 14, 1.4, 1.4)
        p.setBrush(color)
    elif name == "next":
        path.moveTo(6, 5.5)
        path.lineTo(15, 12)
        path.lineTo(6, 18.5)
        path.closeSubpath()
        path.addRoundedRect(16.4, 5.5, 2.6, 13, 1.2, 1.2)
        p.setBrush(color)
    elif name == "prev":
        path.moveTo(18, 5.5)
        path.lineTo(9, 12)
        path.lineTo(18, 18.5)
        path.closeSubpath()
        path.addRoundedRect(5, 5.5, 2.6, 13, 1.2, 1.2)
        p.setBrush(color)
    elif name == "chevron_up":
        path.moveTo(6.5, 14.5)
        path.lineTo(12, 9)
        path.lineTo(17.5, 14.5)
    elif name == "music":
        path.addEllipse(QPointF(8.6, 17.2), 3.0, 2.5)
        path.moveTo(11.6, 17.2)
        path.lineTo(11.6, 5.5)
        path.cubicTo(13, 7.5, 17.5, 7.5, 17.5, 11)
        p.setBrush(color)
        p.drawPath(path)
        return
    elif name == "timer":
        path.addEllipse(QPointF(12, 13.2), 7.2, 7.2)
        path.moveTo(12, 13.2)
        path.lineTo(12, 9.4)
        path.moveTo(9.7, 3.6)
        path.lineTo(14.3, 3.6)
    elif name == "note":
        path.addRoundedRect(5.5, 4, 13, 16, 3, 3)
        for y, x2 in ((9, 15.5), (12.7, 15.5), (16.4, 11.5)):
            path.moveTo(8.5, y)
            path.lineTo(x2, y)
    elif name == "reset":
        # Дуга почти в полный круг со стрелкой на конце (классический «повтор»)
        rect = QRectF(5.5, 5.5, 13, 13)
        start = 45
        path.arcMoveTo(rect, start)
        path.arcTo(rect, start, 285)
        a = math.radians(start)
        px, py = 12 + 6.5 * math.cos(a), 12 - 6.5 * math.sin(a)
        dx, dy = math.sin(a), math.cos(a)  # направление «по часовой» в точке старта
        nx, ny = -dy, dx
        head = QPainterPath()
        head.moveTo(px + dx * 3.6, py + dy * 3.6)
        head.lineTo(px - dx * 0.8 + nx * 3.2, py - dy * 0.8 + ny * 3.2)
        head.lineTo(px - dx * 0.8 - nx * 3.2, py - dy * 0.8 - ny * 3.2)
        head.closeSubpath()
        p.drawPath(path)
        p.setBrush(color)
        p.drawPath(head)
        return
    p.drawPath(path)


class IconButton(QAbstractButton):
    """Круглая кнопка с иконкой и плавной подсветкой при наведении."""

    def __init__(self, icon: str, size: int = 34, icon_size: int = 18, filled: bool = False) -> None:
        super().__init__()
        self.icon_name = icon
        self.icon_px = icon_size
        self.filled = filled
        self._hover = 0.0
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.valueChanged.connect(self._set_hover)

    def set_icon(self, name: str) -> None:
        if name != self.icon_name:
            self.icon_name = name
            self.update()

    def _set_hover(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _animate(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._animate(1.0)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate(0.0)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        scale = 0.92 if self.isDown() else 1.0
        p.translate(rect.center())
        p.scale(scale, scale)
        p.translate(-rect.center())

        p.setPen(Qt.PenStyle.NoPen)
        if self.filled:
            p.setBrush(mix(_c("#e6e6ea"), _c("#ffffff"), self._hover))
            p.drawEllipse(rect)
            icon_color = _c("#0a0a0b")
        else:
            p.setBrush(QColor(255, 255, 255, int(22 * self._hover)))
            p.drawEllipse(rect)
            icon_color = mix(_c(theme.text_dim), _c(theme.text), self._hover)

        k = self.icon_px / 24
        p.translate(rect.center())
        p.scale(k, k)
        p.translate(-12, -12)
        draw_icon(p, self.icon_name, icon_color)


# ---------------------------------------------------------------- вкладки
class SegmentedTabs(QWidget):
    """Переключатель вкладок с плавно «переезжающей» подсветкой."""

    changed = pyqtSignal(int)

    def __init__(self, items: list[tuple[str, str]], seg_w: int = 96, seg_h: int = 32) -> None:
        super().__init__()
        self.items = items
        self.seg_w, self.seg_h, self.pad = seg_w, seg_h, 4
        self.index = 0
        self._x = 0.0
        self.setFixedSize(seg_w * len(items) + 2 * self.pad, seg_h + 2 * self.pad)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._set_x)

    def _set_x(self, value) -> None:
        self._x = float(value)
        self.update()

    def set_index(self, index: int, animate: bool = True) -> None:
        if index == self.index and self._x == index * self.seg_w:
            return
        self.index = index
        target = index * self.seg_w
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._x)
            self._anim.setEndValue(float(target))
            self._anim.start()
        else:
            self._x = float(target)
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        index = int((event.position().x() - self.pad) // self.seg_w)
        if 0 <= index < len(self.items) and index != self.index:
            self.set_index(index)
            self.changed.emit(index)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawRoundedRect(QRectF(self.rect()), self.height() / 2, self.height() / 2)
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(
            QRectF(self.pad + self._x, self.pad, self.seg_w, self.seg_h), self.seg_h / 2, self.seg_h / 2
        )

        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        fm = QFontMetrics(font)
        for i, (icon, label) in enumerate(self.items):
            t = 1 - min(1.0, abs(self._x - i * self.seg_w) / self.seg_w)
            color = mix(_c(theme.text_dim), _c(theme.text), t)
            text_w = fm.horizontalAdvance(label)
            group_w = 16 + 6 + text_w
            left = self.pad + i * self.seg_w + (self.seg_w - group_w) / 2
            top = self.pad + (self.seg_h - 16) / 2

            p.save()
            p.translate(left, top)
            p.scale(16 / 24, 16 / 24)
            draw_icon(p, icon, color)
            p.restore()

            p.setPen(color)
            p.drawText(
                QRectF(left + 22, self.pad, text_w + 4, self.seg_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                label,
            )
            p.setPen(Qt.PenStyle.NoPen)


# ---------------------------------------------------------------- эквалайзер
class EqualizerBars(QWidget):
    """Маленький анимированный эквалайзер. Позже получит реальные данные звука."""

    def __init__(self, bars: int = 4, width: int = 20, height: int = 14) -> None:
        super().__init__()
        self.setFixedSize(width, height)
        self.levels = [0.25] * bars
        self._t = 0
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._step)

    def set_levels(self, levels: list[float]) -> None:
        """Для реального аудио: значения 0..1, по одному на столбик."""
        self.levels = list(levels)
        self.update()

    def set_active(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        if active:
            self._timer.start()
        else:
            self._timer.stop()
            self.levels = [0.25] * len(self.levels)
            self.update()

    def _step(self) -> None:
        self._t += 1
        for i in range(len(self.levels)):
            target = 0.3 + 0.7 * abs(math.sin(self._t * 0.17 + i * 1.7)) * (
                0.65 + 0.35 * math.sin(self._t * 0.06 + i)
            )
            self.levels[i] += (target - self.levels[i]) * 0.45
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(theme.accent))
        n = len(self.levels)
        gap = 2.5
        bar_w = (self.width() - gap * (n - 1)) / n
        for i, level in enumerate(self.levels):
            h = max(3.0, level * self.height())
            x = i * (bar_w + gap)
            p.drawRoundedRect(QRectF(x, self.height() - h, bar_w, h), bar_w / 2, bar_w / 2)


# ---------------------------------------------------------------- обложка
class CoverArt(QWidget):
    def __init__(self, size: int, radius: int) -> None:
        super().__init__()
        self.setFixedSize(size, size)
        self.radius = radius
        self.pixmap: QPixmap | None = None

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        self.pixmap = pixmap if pixmap and not pixmap.isNull() else None
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, self.radius, self.radius)
        p.setClipPath(clip)

        if self.pixmap:
            scaled = self.pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            p.drawPixmap(
                (self.width() - scaled.width()) // 2, (self.height() - scaled.height()) // 2, scaled
            )
            return

        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, _c("#2c2c33"))
        grad.setColorAt(1, _c("#18181c"))
        p.fillRect(rect, grad)
        size = self.width() * 0.42
        p.translate(rect.center())
        p.scale(size / 24, size / 24)
        p.translate(-12, -12)
        draw_icon(p, "music", _c("#5a5a62"))


# ---------------------------------------------------------------- прогресс и кольцо
class ProgressBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(6)
        self.value = 0.0

    def set_value(self, value: float) -> None:
        self.value = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        r = QRectF(0, 1, self.width(), 4)
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(r, 2, 2)
        if self.value > 0:
            p.setBrush(_c(theme.accent))
            p.drawRoundedRect(QRectF(0, 1, max(4.0, self.width() * self.value), 4), 2, 2)


class RingTimer(QWidget):
    """Кольцо с прогрессом и временем в центре."""

    clicked = pyqtSignal()

    def __init__(self, size: int = 132) -> None:
        super().__init__()
        self.setFixedSize(size, size)
        self.text = "00:00"
        self.fraction = 1.0

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def set_state(self, text: str, fraction: float) -> None:
        self.text = text
        self.fraction = max(0.0, min(1.0, fraction))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = 7
        rect = QRectF(self.rect()).adjusted(width, width, -width, -width)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 24), width, cap=Qt.PenCapStyle.RoundCap))
        p.drawEllipse(rect)
        if self.fraction > 0:
            p.setPen(QPen(_c(theme.accent), width, cap=Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90 * 16, -int(self.fraction * 359.9 * 16))

        font = QFont(self.font())
        font.setPixelSize(26 if len(self.text) <= 5 else 20)
        font.setWeight(QFont.Weight.Light)
        p.setFont(font)
        p.setPen(_c(theme.text))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text)
