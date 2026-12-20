"""Небольшие обёртки над Windows API. На других ОС безопасно возвращают значения по умолчанию."""

import ctypes
import sys

# Значения QUERY_USER_NOTIFICATION_STATE
QUNS_BUSY = 2  # полноэкранное приложение (но также и рабочий стол!)
QUNS_RUNNING_D3D_FULL_SCREEN = 3  # полноэкранная игра (Direct3D)
QUNS_PRESENTATION_MODE = 4  # режим презентации

# Окна оболочки Windows: рабочий стол и панель задач. Windows сообщает QUNS_BUSY,
# когда в фокусе рабочий стол, поэтому такие окна полноэкранными не считаем.
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def _foreground_is_shell() -> bool:
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return True  # фокуса нет (например, кликнули по рабочему столу)
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value in _SHELL_CLASSES


def is_fullscreen_app_running() -> bool:
    """True, если на переднем плане полноэкранное приложение или игра."""
    if sys.platform != "win32":
        return False
    try:
        state = ctypes.c_int()
        result = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        if result != 0:
            return False
        if state.value in (QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE):
            return True
        if state.value == QUNS_BUSY:
            return not _foreground_is_shell()
        return False
    except Exception:
        return False
