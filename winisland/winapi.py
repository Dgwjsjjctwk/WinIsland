"""Небольшие обёртки над Windows API. На других ОС безопасно возвращают значения по умолчанию."""

import ctypes
import sys

# Значения QUERY_USER_NOTIFICATION_STATE
QUNS_BUSY = 2  # полноэкранное приложение
QUNS_RUNNING_D3D_FULL_SCREEN = 3  # полноэкранная игра (Direct3D)
QUNS_PRESENTATION_MODE = 4  # режим презентации

_FULLSCREEN_STATES = {QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE}


def is_fullscreen_app_running() -> bool:
    """True, если на переднем плане полноэкранное приложение или игра."""
    if sys.platform != "win32":
        return False
    try:
        state = ctypes.c_int()
        result = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        return result == 0 and state.value in _FULLSCREEN_STATES
    except Exception:
        return False
