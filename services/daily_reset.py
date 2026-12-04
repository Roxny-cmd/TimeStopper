import time
from datetime import datetime, time as dt_time, date
from typing import Optional

from services.desktop_tracker import (
    WindowInfo, get_idle_seconds
)
import config
from database.db import sync_daily_usage, get_daily_usage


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
        self._current_date = date.today()

        self._last_db_sync = time.time()
        self._db_sync_interval = 60.0

        self._load_state()

    def _load_state(self):
        saved_sessions = get_daily_usage(self._current_date)
        if saved_sessions:
            self.sessions = saved_sessions
            print(f"[Tracker] Загружено {len(saved_sessions)} сессий из БД за {self._current_date}")

    def _save_state(self, target_date: date):
        for key, data in self.sessions.items():
            sync_daily_usage(
                app_identifier=key,
                display_name=data.get('domain') or data.get('title', 'Unknown'),
                total_seconds=data['seconds'],
                target_date=target_date
            )

    def tick(self, info: Optional[WindowInfo]) -> None:
        now = datetime.now()
        key = tab_key(info)
        user_active = get_idle_seconds() < self.idle_threshold

        if now.date() != self._current_date:
            self._handle_midnight_split(now)
            self._current_date = now.date()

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
            delta = (now - self._last_active_tick).total_seconds()
            if delta > 0:
                self.sessions[self._current_key]['seconds'] += delta

        self._current_key = key
        self._last_active_tick = now if user_active else None

        if time.time() - self._last_db_sync > self._db_sync_interval:
            self._save_state(self._current_date)
            self._last_db_sync = time.time()

    def _handle_midnight_split(self, now: datetime):
        midnight = datetime.combine(now.date(), dt_time.min)

        if self._current_key and self._last_active_tick and self._last_active_tick < midnight:
            delta_old = (midnight - self._last_active_tick).total_seconds()
            if delta_old > 0:
                self.sessions[self._current_key]['seconds'] += delta_old

            self._last_active_tick = midnight

        self._save_state(self._current_date)

        print(f"[Tracker] Наступила полночь. Данные за {self._current_date} сохранены. Таймеры сброшены.")
        self.sessions.clear()

    def get_all(self) -> dict[str, float]:
        return {k: v['seconds'] for k, v in self.sessions.items()}

    def get_sessions(self) -> list[dict]:
        return sorted(
            ({'key': k, **v} for k, v in self.sessions.items()),
            key=lambda s: s['seconds'],
            reverse=True,
        )

    def force_save(self):
        self._save_state(self._current_date)


def format_duration(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"