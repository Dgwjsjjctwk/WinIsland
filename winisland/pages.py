"""Страницы раскрытого острова: плеер, таймер/секундомер, заметки."""

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

DATA_DIR = Path.home() / ".winisland"


def short(text: str, limit: int = 34) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class PlayerPage(QWidget):
    command = pyqtSignal(str)  # "prev" | "toggle" | "next"

    def __init__(self) -> None:
        super().__init__()
        self.cover = QLabel()
        self.cover.setFixedSize(100, 100)
        self.cover.setObjectName("cover")
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setText("♪")

        self.title = QLabel("Ничего не играет")
        self.title.setObjectName("trackTitle")
        self.artist = QLabel("")
        self.artist.setObjectName("trackArtist")

        self.btn_prev = QPushButton("⏮")
        self.btn_toggle = QPushButton("▶")
        self.btn_next = QPushButton("⏭")
        for button, name in (
            (self.btn_prev, "prev"),
            (self.btn_toggle, "toggle"),
            (self.btn_next, "next"),
        ):
            button.setObjectName("round")
            button.setFixedSize(40, 40)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, n=name: self.command.emit(n))

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.btn_prev)
        controls.addWidget(self.btn_toggle)
        controls.addWidget(self.btn_next)
        controls.addStretch()

        text = QVBoxLayout()
        text.addStretch()
        text.addWidget(self.title)
        text.addWidget(self.artist)
        text.addSpacing(8)
        text.addLayout(controls)
        text.addStretch()

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        root.addWidget(self.cover)
        root.addLayout(text, 1)

    def update_state(self, state: dict | None) -> None:
        if not state or not state["title"]:
            self.title.setText("Ничего не играет")
            self.artist.setText("")
            self.btn_toggle.setText("▶")
            self.cover.setPixmap(QPixmap())
            self.cover.setText("♪")
            return
        self.title.setText(short(state["title"]))
        self.artist.setText(short(state["artist"]))
        self.btn_toggle.setText("⏸" if state["playing"] else "▶")
        pixmap = QPixmap()
        if state["cover"] and pixmap.loadFromData(state["cover"]):
            self.cover.setPixmap(
                pixmap.scaled(
                    self.cover.size(),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.cover.setPixmap(QPixmap())
            self.cover.setText("♪")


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

        self.display = QLabel()
        self.display.setObjectName("bigTime")
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_mode = QPushButton("Секундомер")
        self.btn_start = QPushButton("Старт")
        self.btn_reset = QPushButton("Сброс")
        self.btn_start.setObjectName("accent")
        self.btn_mode.clicked.connect(self._toggle_mode)
        self.btn_start.clicked.connect(self._toggle_run)
        self.btn_reset.clicked.connect(self._reset)

        self.presets = []
        presets_row = QHBoxLayout()
        for minutes in (5, 15, 25, 50):
            button = QPushButton(f"{minutes} мин")
            button.clicked.connect(lambda _=False, m=minutes: self._set_preset(m))
            presets_row.addWidget(button)
            self.presets.append(button)

        buttons = QHBoxLayout()
        buttons.addWidget(self.btn_mode)
        buttons.addStretch()
        buttons.addWidget(self.btn_reset)
        buttons.addWidget(self.btn_start)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.display, 1)
        root.addLayout(presets_row)
        root.addLayout(buttons)
        self._render()

    def _render(self) -> None:
        minutes, seconds = divmod(self.seconds, 60)
        hours, minutes = divmod(minutes, 60)
        text = f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"
        self.display.setText(text)
        self.btn_start.setText("Пауза" if self.running else "Старт")
        self.btn_mode.setText("Таймер" if self.mode == "stopwatch" else "Секундомер")
        for button in self.presets:
            button.setVisible(self.mode == "timer")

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
