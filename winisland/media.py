"""Текущий трек и управление плеером через системный медиа-API Windows (SMTC).

Работает со всем, что показывает мини-плеер Windows: Spotify, Яндекс Музыка,
браузеры, VLC и т. д. Если пакеты winrt не установлены, остров просто работает без плеера.
"""

import asyncio

from PyQt6.QtCore import QThread, pyqtSignal

try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    )
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winrt.windows.storage.streams import Buffer, InputStreamOptions

    AVAILABLE = True
except ImportError:  # не Windows или нет пакетов winrt
    AVAILABLE = False


class MediaWorker(QThread):
    """Раз в секунду опрашивает Windows и шлёт состояние плеера в интерфейс.

    Сигнал updated отправляет словарь {title, artist, playing, cover} или None,
    если сейчас ничего не играет и медиасессии нет.
    """

    updated = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._manager = None
        self._stopping = False
        self._last_key = None
        self._last_cover: bytes | None = None

    # --- жизненный цикл потока ---
    def run(self) -> None:
        if not AVAILABLE:
            return
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._main())
        finally:
            self._loop.close()

    def stop(self) -> None:
        self._stopping = True
        self.wait(2000)

    async def _main(self) -> None:
        try:
            self._manager = await MediaManager.request_async()
        except Exception:
            return
        while not self._stopping:
            try:
                await self._poll()
            except Exception:
                self.updated.emit(None)
            await asyncio.sleep(1)

    # --- опрос ---
    async def _poll(self) -> None:
        session = self._manager.get_current_session()
        if session is None:
            self.updated.emit(None)
            return
        props = await session.try_get_media_properties_async()
        info = session.get_playback_info()
        key = (props.title, props.artist)
        if key != self._last_key:
            self._last_key = key
            self._last_cover = await self._read_cover(props)
        position, duration = 0.0, 0.0
        try:
            timeline = session.get_timeline_properties()
            start = timeline.start_time.total_seconds()
            duration = max(0.0, timeline.end_time.total_seconds() - start)
            position = max(0.0, timeline.position.total_seconds() - start)
        except Exception:
            pass
        self.updated.emit(
            {
                "title": props.title or "",
                "artist": props.artist or "",
                "playing": info.playback_status == PlaybackStatus.PLAYING,
                "cover": self._last_cover,
                "position": position,
                "duration": duration,
            }
        )

    @staticmethod
    async def _read_cover(props) -> bytes | None:
        thumb = props.thumbnail
        if thumb is None:
            return None
        try:
            stream = await thumb.open_read_async()
            size = stream.size
            if not size:
                return None
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(buf))
        except Exception:
            return None

    # --- команды (вызываются из GUI-потока) ---
    def send_command(self, name: str) -> None:
        if self._loop is None or self._manager is None:
            return
        asyncio.run_coroutine_threadsafe(self._command(name), self._loop)

    async def _command(self, name: str) -> None:
        session = self._manager.get_current_session()
        if session is None:
            return
        if name == "toggle":
            await session.try_toggle_play_pause_async()
        elif name == "next":
            await session.try_skip_next_async()
        elif name == "prev":
            await session.try_skip_previous_async()
