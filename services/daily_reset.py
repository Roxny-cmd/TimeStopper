import time
from typing import Optional

from services.desktop_tracker import (
    WindowInfo, get_idle_seconds, get_active_window,
)
import config


def tab_key(info: Optional[WindowInfo]) -> Optional[str]:
    if info is None:
        return None
    identity = (info.url or info.title) if info.is_browser else info.title
    return f"{info.process}::{identity}"


class ActiveTimeTracker:
    def __init__(self, idle_threshold: float = None):
        self.idle_threshold = idle_threshold if idle_threshold is not None else config.IDLE_THRESHOLD
        self.sessions: dict[str, dict] = {}
        self._current_key: Optional[str] = None
        self._last_active_tick: Optional[float] = None

    def tick(self, info: Optional[WindowInfo]) -> None:
        now = time.time()
        key = tab_key(info)
        user_active = get_idle_seconds() < self.idle_threshold

        if key is not None and info is not None:
            sess = self.sessions.setdefault(key, {
                'process': info.process,
                'title': info.title,
                'domain': info.domain,
                'url': info.url,
                'is_browser': info.is_browser,
                'seconds': 0.0,
            })
            sess['title'] = info.title
            sess['domain'] = info.domain
            sess['url'] = info.url

        if (self._current_key is not None
                and self._current_key == key
                and user_active
                and self._last_active_tick is not None):
            delta = now - self._last_active_tick
            if delta > 0:
                self.sessions[self._current_key]['seconds'] += delta

        self._current_key = key
        self._last_active_tick = now if user_active else None

    def get_all(self) -> dict[str, float]:
        return {k: v['seconds'] for k, v in self.sessions.items()}

    def get_sessions(self) -> list[dict]:
        return sorted(
            ({'key': k, **v} for k, v in self.sessions.items()),
            key=lambda s: s['seconds'],
            reverse=True,
        )


def format_duration(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"