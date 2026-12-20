"""Окно-остров: компактная «пилюля» сверху экрана, раскрывается по клику."""

import sys
from datetime import datetime

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QPushButton,
    QStackedLayout,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import media
from .pages import NotesPage, PlayerPage, TimerPage, short
from .style import STYLE
from .winapi import is_fullscreen_app_running

COLLAPSED = (230, 38)
EXPANDED = (460, 220)
TOP_MARGIN = 8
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
        self.setStyleSheet(STYLE)

        self.expanded = False
        self.hidden_by_fullscreen = False
        self.fullscreen_hits = 0

        self._build_ui()
        self.setGeometry(self._target_rect(COLLAPSED))

        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(260)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._on_anim_finished)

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

    # --- интерфейс ---
    def _build_ui(self) -> None:
        # Компактная страница: [трек]  [время]
        compact = QWidget()
        self.track_label = QLabel("")
        self.track_label.setObjectName("compact")
        self.time_label = QLabel("")
        self.time_label.setObjectName("compact")
        row = QHBoxLayout(compact)
        row.setContentsMargins(16, 0, 16, 0)
        row.addWidget(self.track_label, 1)
        row.addWidget(self.time_label, 0, Qt.AlignmentFlag.AlignRight)

        # Раскрытая страница: вкладки + содержимое
        expanded = QWidget()
        self.pages = QStackedWidget()
        self.player = PlayerPage()
        self.timer_page = TimerPage()
        self.notes = NotesPage()
        self.timer_page.finished.connect(self._on_timer_finished)
        for page in (self.player, self.timer_page, self.notes):
            self.pages.addWidget(page)

        tabs = QHBoxLayout()
        self.tab_buttons = []
        for index, name in enumerate(("Плеер", "Таймер", "Заметки")):
            button = QPushButton(name)
            button.setObjectName("tab")
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, i=index: self._select_tab(i))
            tabs.addWidget(button)
            self.tab_buttons.append(button)
        tabs.addStretch()
        close = QPushButton("⌃")
        close.setFixedWidth(34)
        close.clicked.connect(self.collapse)
        tabs.addWidget(close)
        self._select_tab(0)

        column = QVBoxLayout(expanded)
        column.setContentsMargins(18, 14, 18, 16)
        column.addLayout(tabs)
        column.addSpacing(8)
        column.addWidget(self.pages, 1)

        self.stack = QStackedLayout(self)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.stack.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.stack.addWidget(compact)
        self.stack.addWidget(expanded)
        self.stack.addWidget(QWidget())  # пустая страница на время анимации
        self.stack.setCurrentIndex(PAGE_COMPACT)

    def _select_tab(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for i, button in enumerate(self.tab_buttons):
            button.setChecked(i == index)

    # --- отрисовка ---
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 250))
        radius = min(self.height() / 2, 28)
        painter.drawRoundedRect(self.rect(), radius, radius)

    # --- геометрия и анимация ---
    def _target_rect(self, size: tuple[int, int]) -> QRect:
        screen = (self.screen() or QApplication.primaryScreen()).geometry()
        width, height = size
        return QRect(screen.center().x() - width // 2, screen.top() + TOP_MARGIN, width, height)

    def expand(self) -> None:
        if self.expanded:
            return
        self.expanded = True
        self._animate_to(EXPANDED)

    def collapse(self) -> None:
        if not self.expanded:
            return
        self.expanded = False
        self._animate_to(COLLAPSED)

    def _animate_to(self, size: tuple[int, int]) -> None:
        self.stack.setCurrentIndex(PAGE_BLANK)
        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(self._target_rect(size))
        self.anim.start()

    def _on_anim_finished(self) -> None:
        self.stack.setCurrentIndex(PAGE_EXPANDED if self.expanded else PAGE_COMPACT)

    def _collapse_if_idle(self) -> None:
        # Пока пользователь печатает заметку, остров не сворачиваем
        if self.notes.edit.hasFocus() and self.pages.currentWidget() is self.notes:
            return
        self.collapse()

    # --- события мыши ---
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

    # --- данные ---
    def _update_clock(self) -> None:
        self.time_label.setText(datetime.now().strftime("%H:%M"))

    def _on_media(self, state: dict | None) -> None:
        self.player.update_state(state)
        if state and state["title"]:
            icon = "▶" if state["playing"] else "⏸"
            self.track_label.setText(f"{icon}  {short(state['title'], 20)}")
        else:
            self.track_label.setText("")

    def _on_timer_finished(self) -> None:
        QApplication.beep()
        self.show()
        self._select_tab(1)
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
