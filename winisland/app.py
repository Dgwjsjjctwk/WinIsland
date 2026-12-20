"""Окно-остров: компактная «пилюля» сверху экрана, раскрывается при наведении мыши."""

import sys
from datetime import datetime

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QStackedLayout,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import media
from .pages import NotesPage, PlayerPage, TimerPage, short
from .theme import theme
from .widgets import CoverArt, EqualizerBars, IconButton, SegmentedTabs
from .winapi import is_fullscreen_app_running

# Размеры самой «карточки» острова (без места под тень)
COMPACT = (244, 42)
EXPANDED = (492, 250)

# Прозрачные поля вокруг карточки: в них рисуется тень
SHADOW_X, SHADOW_TOP, SHADOW_BOTTOM = 16, 6, 18

HOVER_EXPAND_MS = 120  # задержка перед раскрытием при наведении
HOVER_COLLAPSE_MS = 400  # задержка перед сворачиванием после ухода мыши

PAGE_COMPACT, PAGE_EXPANDED, PAGE_BLANK = 0, 1, 2


class Island(QWidget):
    def __init__(self, autohide: bool = True) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(theme.qss())

        self.expanded = False
        self.hidden_by_fullscreen = False
        self.fullscreen_hits = 0
        self._cover_bytes: bytes | None = None
        self._cover_pixmap: QPixmap | None = None

        self._build_ui()
        self.setGeometry(self._target_rect(COMPACT))

        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(300)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._on_anim_finished)

        self.fade_effect = QGraphicsOpacityEffect(self.expanded_page)
        self.fade_effect.setEnabled(False)
        self.expanded_page.setGraphicsEffect(self.fade_effect)
        self.fade = QPropertyAnimation(self.fade_effect, b"opacity", self)
        self.fade.setDuration(180)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.finished.connect(lambda: self.fade_effect.setEnabled(False))

        self.leave_timer = QTimer(self)
        self.leave_timer.setSingleShot(True)
        self.leave_timer.setInterval(HOVER_COLLAPSE_MS)
        self.leave_timer.timeout.connect(self._collapse_if_idle)

        self.hover_timer = QTimer(self)
        self.hover_timer.setSingleShot(True)
        self.hover_timer.setInterval(HOVER_EXPAND_MS)
        self.hover_timer.timeout.connect(self.expand)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_clock()

        self.fullscreen_timer = QTimer(self)
        self.fullscreen_timer.timeout.connect(self._check_fullscreen)
        if autohide:
            self.fullscreen_timer.start(1000)

        self.media = media.MediaWorker()
        self.media.updated.connect(self._on_media)
        self.player.command.connect(self.media.send_command)
        self.media.start()

    # ------------------------------------------------------------ интерфейс
    def _build_ui(self) -> None:
        # --- компактная страница: [обложка] [трек] ... [эквалайзер] [время]
        compact = QWidget()
        self.mini_cover = CoverArt(24, 7)
        self.track_label = QLabel("")
        self.track_label.setMaximumWidth(112)
        self.eq = EqualizerBars()
        self.time_label = QLabel("")
        self.time_label.setObjectName("clock")
        self.idle_label = QLabel("")  # время по центру, когда музыка не играет
        self.idle_label.setObjectName("clock")
        self.idle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        row = QHBoxLayout(compact)
        row.setContentsMargins(SHADOW_X + 12, SHADOW_TOP, SHADOW_X + 16, SHADOW_BOTTOM)
        row.setSpacing(8)
        row.addWidget(self.mini_cover)
        row.addWidget(self.track_label)
        self.spacer = QWidget()
        row.addWidget(self.spacer, 1)
        row.addWidget(self.eq)
        row.addWidget(self.time_label)
        row.addWidget(self.idle_label, 1)
        self._set_compact_playing(False)

        # --- раскрытая страница: вкладки + содержимое
        self.expanded_page = QWidget()
        self.pages = QStackedWidget()
        self.player = PlayerPage()
        self.timer_page = TimerPage()
        self.notes = NotesPage()
        self.timer_page.finished.connect(self._on_timer_finished)
        for page in (self.player, self.timer_page, self.notes):
            self.pages.addWidget(page)

        self.tabs = SegmentedTabs([("music", "Плеер"), ("timer", "Таймер"), ("note", "Заметки")])
        self.tabs.changed.connect(self.pages.setCurrentIndex)
        close = IconButton("chevron_up", 34, 18)
        close.clicked.connect(self.collapse)

        top = QHBoxLayout()
        top.addWidget(self.tabs)
        top.addStretch()
        top.addWidget(close)

        column = QVBoxLayout(self.expanded_page)
        column.setContentsMargins(
            SHADOW_X + 18, SHADOW_TOP + 14, SHADOW_X + 18, SHADOW_BOTTOM + 16
        )
        column.addLayout(top)
        column.addSpacing(10)
        column.addWidget(self.pages, 1)

        self.stack = QStackedLayout(self)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.stack.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.stack.addWidget(compact)
        self.stack.addWidget(self.expanded_page)
        self.stack.addWidget(QWidget())  # пустая страница на время анимации
        self.stack.setCurrentIndex(PAGE_COMPACT)

    def _set_compact_playing(self, playing: bool) -> None:
        """Переключает компактный вид: «трек + эквалайзер» или просто время по центру."""
        for widget in (self.mini_cover, self.track_label, self.spacer, self.eq, self.time_label):
            widget.setVisible(playing)
        self.idle_label.setVisible(not playing)

    # ------------------------------------------------------------ отрисовка
    def _card_rect(self) -> QRectF:
        return QRectF(self.rect()).adjusted(SHADOW_X, SHADOW_TOP, -SHADOW_X, -SHADOW_BOTTOM)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = self._card_rect()
        radius = min(card.height() / 2, theme.radius_card)

        # Мягкая тень: несколько полупрозрачных слоёв
        p.setPen(Qt.PenStyle.NoPen)
        layers = 12
        for i in range(layers, 0, -1):
            alpha = int(46 * (1 - i / (layers + 1)) ** 2.2)
            p.setBrush(QColor(0, 0, 0, alpha))
            grow = i * 1.1
            p.drawRoundedRect(
                card.adjusted(-grow, -grow * 0.3, grow, grow * 1.5), radius + grow, radius + grow
            )

        # Корпус с лёгким градиентом и тонкой светлой окантовкой
        gradient = QLinearGradient(card.topLeft(), card.bottomLeft())
        gradient.setColorAt(0, QColor(theme.card_top))
        gradient.setColorAt(1, QColor(theme.card_bottom))
        p.setBrush(gradient)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

    # ------------------------------------------------------------ геометрия и анимация
    def _target_rect(self, card_size: tuple[int, int]) -> QRect:
        screen = (self.screen() or QApplication.primaryScreen()).geometry()
        width = card_size[0] + 2 * SHADOW_X
        height = card_size[1] + SHADOW_TOP + SHADOW_BOTTOM
        return QRect(screen.center().x() - width // 2, screen.top(), width, height)

    def expand(self) -> None:
        if self.expanded:
            return
        self.expanded = True
        self._animate_to(EXPANDED)

    def collapse(self) -> None:
        if not self.expanded:
            return
        self.expanded = False
        self._animate_to(COMPACT)

    def _animate_to(self, card_size: tuple[int, int]) -> None:
        self.fade.stop()
        self.stack.setCurrentIndex(PAGE_BLANK)
        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(self._target_rect(card_size))
        self.anim.start()

    def _on_anim_finished(self) -> None:
        if self.expanded:
            self.fade_effect.setEnabled(True)
            self.fade_effect.setOpacity(0.0)
            self.stack.setCurrentIndex(PAGE_EXPANDED)
            self.fade.start()
        else:
            self.stack.setCurrentIndex(PAGE_COMPACT)

    def _collapse_if_idle(self) -> None:
        # Пока пользователь что-то вводит (заметку или время таймера), остров не сворачиваем
        focus = QApplication.focusWidget()
        if isinstance(focus, (QPlainTextEdit, QLineEdit)) and self.isAncestorOf(focus):
            return
        self.collapse()

    # ------------------------------------------------------------ мышь
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self.expanded and event.button() == Qt.MouseButton.LeftButton:
            self.expand()

    def enterEvent(self, event) -> None:  # noqa: N802
        self.leave_timer.stop()
        if not self.expanded:
            self.hover_timer.start()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.hover_timer.stop()
        if self.expanded:
            self.leave_timer.start()

    # ------------------------------------------------------------ данные
    def _update_clock(self) -> None:
        now = datetime.now().strftime("%H:%M")
        self.time_label.setText(now)
        self.idle_label.setText(now)

    def _cover_for(self, state: dict | None) -> QPixmap | None:
        """Декодирует обложку один раз на трек (media отдаёт один и тот же объект bytes)."""
        data = state["cover"] if state else None
        if data is not self._cover_bytes:
            self._cover_bytes = data
            pixmap = QPixmap()
            self._cover_pixmap = pixmap if data and pixmap.loadFromData(data) else None
        return self._cover_pixmap

    def _on_media(self, state: dict | None) -> None:
        pixmap = self._cover_for(state)
        self.player.update_state(state, pixmap)
        has_track = bool(state and state["title"])
        self._set_compact_playing(has_track)
        if has_track:
            self.track_label.setText(short(state["title"], 18))
            self.mini_cover.set_pixmap(pixmap)
            self.eq.set_active(bool(state["playing"]))
        else:
            self.eq.set_active(False)

    def _on_timer_finished(self) -> None:
        QApplication.beep()
        self.show()
        self.tabs.set_index(1)
        self.pages.setCurrentIndex(1)
        self.expand()

    def _check_fullscreen(self) -> None:
        # Прячем только после двух проверок подряд, чтобы не мигать на коротких сменах фокуса
        if is_fullscreen_app_running():
            self.fullscreen_hits += 1
            if self.fullscreen_hits >= 2 and self.isVisible():
                self.hidden_by_fullscreen = True
                self.hide()
        else:
            self.fullscreen_hits = 0
            if self.hidden_by_fullscreen:
                self.hidden_by_fullscreen = False
                self.show()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.media.stop()
        super().closeEvent(event)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("WinIsland")
    app.setQuitOnLastWindowClosed(False)

    island = Island(autohide="--no-autohide" not in sys.argv)
    island.show()

    tray = QSystemTrayIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon), app)
    tray.setToolTip("WinIsland")
    menu = QMenu()
    menu.addAction("Показать", island.show)
    menu.addAction("Выход", app.quit)
    tray.setContextMenu(menu)
    tray.show()
    app.aboutToQuit.connect(island.media.stop)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
