"""Дизайн-система WinIsland: все цвета, шрифты и размеры в одном месте.

Новые функции берут цвета и стили отсюда, а не придумывают свои. Чтобы поменять
внешний вид всего острова (в будущем — пользовательские темы), достаточно подменить
значения в `theme`.
"""

from dataclasses import dataclass

from PyQt6.QtGui import QColor


def mix(a: QColor, b: QColor, t: float) -> QColor:
    """Смешивает два цвета: t=0 даёт a, t=1 даёт b."""
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


@dataclass
class Theme:
    # Поверхности
    card_top: str = "#141416"
    card_bottom: str = "#0a0a0b"
    surface: str = "#1c1c1f"  # кнопки, поля ввода
    surface_hover: str = "#28282c"
    # Текст
    text: str = "#f5f5f7"
    text_dim: str = "#8e8e93"
    # Акцент
    accent: str = "#4c8dff"
    accent_hover: str = "#6aa0ff"
    # Размеры
    radius_card: int = 30
    radius_control: int = 12
    # Шрифты (первый найденный в системе)
    font_family: str = "'Segoe UI Variable Text', 'Segoe UI', 'Inter', sans-serif"

    def qss(self) -> str:
        return f"""
        QWidget {{ font-family: {self.font_family}; }}
        QLabel {{ color: {self.text}; font-size: 13px; background: transparent; }}
        QLabel#dim {{ color: {self.text_dim}; }}
        QLabel#title {{ font-size: 17px; font-weight: 600; }}
        QLabel#artist {{ font-size: 13px; color: {self.text_dim}; }}
        QLabel#clock {{ font-size: 13px; font-weight: 600; }}
        QLabel#timeSmall {{ font-size: 11px; color: {self.text_dim}; }}

        QPushButton {{
            background: {self.surface}; color: {self.text}; border: none;
            border-radius: {self.radius_control}px; padding: 7px 14px; font-size: 13px;
        }}
        QPushButton:hover {{ background: {self.surface_hover}; }}
        QPushButton:pressed {{ background: {self.surface}; }}
        QPushButton#accent {{ background: {self.accent}; color: white; font-weight: 600; }}
        QPushButton#accent:hover {{ background: {self.accent_hover}; }}
        QPushButton#ghost {{ background: transparent; color: {self.text_dim}; }}
        QPushButton#ghost:hover {{ color: {self.text}; background: {self.surface}; }}
        QPushButton#chip {{
            background: {self.surface}; color: {self.text_dim};
            border-radius: 11px; padding: 4px 0; font-size: 12px;
        }}
        QPushButton#chip:hover {{ color: {self.text}; }}
        QPushButton#chip:checked {{ background: {self.accent}; color: white; }}

        QLineEdit {{
            background: {self.surface}; color: {self.text}; border: 1px solid {self.accent};
            border-radius: 10px; padding: 2px 6px; font-size: 20px;
            selection-background-color: {self.accent};
        }}
        QLineEdit[invalid="true"] {{ border: 1px solid #ff5a5f; }}
        QPlainTextEdit {{
            background: {self.surface}; color: {self.text}; border: none;
            border-radius: 14px; padding: 8px 10px; font-size: 13px;
            selection-background-color: {self.accent};
        }}
        QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px; }}
        QScrollBar::handle:vertical {{ background: #3a3a3f; border-radius: 2px; min-height: 24px; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        """


theme = Theme()
