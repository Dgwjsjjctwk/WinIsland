"""Страницы раскрытого острова: плеер, таймер/секундомер, заметки."""

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .widgets import CoverArt, IconButton, ProgressBar, RingTimer

DATA_DIR = Path.home() / ".winisland"


def short(text: str, limit: int = 30) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def fmt_time(seconds: float) -> str:
    seconds = int(seconds)
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{sec:02d}" if hours else f"{minutes}:{sec:02d}"


class PlayerPage(QWidget):
    command = pyqtSignal(str)  # "prev" | "toggle" | "next"

    def __init__(self) -> None:
        super().__init__()
        self.cover = CoverArt(124, 20)

        self.title = QLabel("Ничего не играет")
        self.title.setObjectName("title")
        self.artist = QLabel("Запусти музыку в любом плеере")
        self.artist.setObjectName("artist")

        self.progress = ProgressBar()
        self.pos_label = QLabel("0:00")
        self.pos_label.setObjectName("timeSmall")
        self.dur_label = QLabel("0:00")
        self.dur_label.setObjectName("timeSmall")
        times = QHBoxLayout()
        times.setContentsMargins(0, 0, 0, 0)
        times.addWidget(self.pos_label)
        times.addStretch()
        times.addWidget(self.dur_label)

        self.btn_prev = IconButton("prev", 36, 20)
        self.btn_toggle = IconButton("play", 46, 22, filled=True)
        self.btn_next = IconButton("next", 36, 20)
        for button, name in (
            (self.btn_prev, "prev"),
            (self.btn_toggle, "toggle"),
            (self.btn_next, "next"),
        ):
            button.clicked.connect(lambda _=False, n=name: self.command.emit(n))
        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addStretch()
        controls.addWidget(self.btn_prev)
        controls.addWidget(self.btn_toggle)
        controls.addWidget(self.btn_next)
        controls.addStretch()

        column = QVBoxLayout()
        column.setSpacing(0)
        column.addWidget(self.title)
        column.addSpacing(2)
        column.addWidget(self.artist)
        column.addStretch()
        column.addWidget(self.progress)
        column.addSpacing(2)
        column.addLayout(times)
        column.addSpacing(4)
        column.addLayout(controls)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        root.addWidget(self.cover)
        root.addLayout(column, 1)

    def update_state(self, state: dict | None, pixmap: QPixmap | None) -> None:
        if not state or not state["title"]:
            self.title.setText("Ничего не играет")
            self.artist.setText("Запусти музыку в любом плеере")
            self.btn_toggle.set_icon("play")
            self.cover.set_pixmap(None)
            self.progress.set_value(0)
            self.pos_label.setText("0:00")
            self.dur_label.setText("0:00")
            return
        self.title.setText(short(state["title"]))
        self.artist.setText(short(state["artist"]) or "Неизвестный исполнитель")
        self.btn_toggle.set_icon("pause" if state["playing"] else "play")
        self.cover.set_pixmap(pixmap)
        duration = state.get("duration", 0.0)
        position = state.get("position", 0.0)
        self.progress.set_value(position / duration if duration else 0)
        self.pos_label.setText(fmt_time(position))
        self.dur_label.setText(fmt_time(duration) if duration else "")


class TimerPage(QWidget):
    finished = pyqtSignal()  # таймер дошёл до нуля

    def __init__(self) -> None:
        super().__init__()
        self.mode = "timer"  # "timer" | "stopwatch"
        self.preset = 25 * 60
        self.seconds = self.preset
        self.running = False

        self.tick = QTimer(self)
        self.tick.setInterval(1000)
        self.tick.timeout.connect(self._on_tick)

        self.ring = RingTimer(132)

        # Пресеты
        self.chips: list[QPushButton] = []
        group = QButtonGroup(self)
        grid = QGridLayout()
        grid.setSpacing(8)
        for i, minutes in enumerate((5, 15, 25, 50)):
            chip = QPushButton(f"{minutes} мин")
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.setChecked(minutes == 25)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, m=minutes: self._set_preset(m))
            group.addButton(chip)
            grid.addWidget(chip, i // 2, i % 2)
            self.chips.append(chip)

        self.btn_mode = QPushButton("Секундомер")
        self.btn_mode.setObjectName("ghost")
        self.btn_mode.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode.clicked.connect(self._toggle_mode)

        self.btn_start = QPushButton("Старт")
        self.btn_start.setObjectName("accent")
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._toggle_run)
        self.btn_reset = IconButton("reset", 36, 18)
        self.btn_reset.clicked.connect(self._reset)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self.btn_start, 1)
        actions.addWidget(self.btn_reset)

        column = QVBoxLayout()
        column.setSpacing(10)
        column.addLayout(grid)
        column.addStretch()
        column.addLayout(actions)
        column.addWidget(self.btn_mode)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(22)
        root.addStretch()
        root.addWidget(self.ring)
        root.addLayout(column)
        root.addStretch()
        self._render()

    def _render(self) -> None:
        if self.mode == "stopwatch":
            fraction = (self.seconds % 60) / 60 if self.seconds else 0
        else:
            fraction = self.seconds / self.preset if self.preset else 0
        minutes, sec = divmod(self.seconds, 60)
        hours, minutes = divmod(minutes, 60)
        text = f"{hours}:{minutes:02d}:{sec:02d}" if hours else f"{minutes:02d}:{sec:02d}"
        self.ring.set_state(text, fraction)
        self.btn_start.setText("Пауза" if self.running else "Старт")
        self.btn_mode.setText("Таймер" if self.mode == "stopwatch" else "Секундомер")
        for chip in self.chips:
            chip.setEnabled(self.mode == "timer")

    def _on_tick(self) -> None:
        if self.mode == "stopwatch":
            self.seconds += 1
        else:
            self.seconds -= 1
            if self.seconds <= 0:
                self.seconds = 0
                self.running = False
                self.tick.stop()
                self.finished.emit()
        self._render()

    def _toggle_run(self) -> None:
        if self.mode == "timer" and self.seconds == 0:
            self.seconds = self.preset
        self.running = not self.running
        if self.running:
            self.tick.start()
        else:
            self.tick.stop()
        self._render()

    def _reset(self) -> None:
        self.running = False
        self.tick.stop()
        self.seconds = 0 if self.mode == "stopwatch" else self.preset
        self._render()

    def _set_preset(self, minutes: int) -> None:
        self.preset = minutes * 60
        self._reset()

    def _toggle_mode(self) -> None:
        self.mode = "stopwatch" if self.mode == "timer" else "timer"
        self._reset()


class NotesPage(QWidget):
    """Быстрые заметки с автосохранением в ~/.winisland/notes.txt."""

    def __init__(self) -> None:
        super().__init__()
        self.path = DATA_DIR / "notes.txt"
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Быстрые заметки…")
        if self.path.exists():
            self.edit.setPlainText(self.path.read_text(encoding="utf-8"))

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        self.save_timer.timeout.connect(self.save)
        self.edit.textChanged.connect(self.save_timer.start)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.edit)

    def save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.path.write_text(self.edit.toPlainText(), encoding="utf-8")
