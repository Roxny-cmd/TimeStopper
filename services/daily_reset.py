"""Учёт времени активных программ.

Особенности реализации:

* интервалы считаются по монотонным часам, поэтому перевод системного
  времени не влияет на длительность;
* интервал больше ``MAX_TICK_GAP_SECONDS`` (сон, гибернация, зависание)
  не начисляется: иначе пользователь получил бы часы «работы» за ночь;
* настенное время используется только для даты, полуночи и сеансов;
* учитываются только включённые приложения с положительным лимитом.
"""

import time
from datetime import datetime, time as dt_time, date
from typing import Callable, Optional

import config
from database import db
from services.desktop_tracker import WindowInfo, get_idle_seconds


class SystemClock:
    """Источник времени. Вынесен отдельно, чтобы трекер был тестируемым."""

    def now(self) -> datetime:
        return datetime.now()

    def monotonic(self) -> float:
        return time.monotonic()


def process_key(info: Optional[WindowInfo]) -> Optional[str]:
    """Ключ учёта — стабильное имя процесса."""
    if info is None:
        return None
    return db.normalize_app_identifier(info.process) or None


def format_duration(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"


class ActiveTimeTracker:
    def __init__(
        self,
        idle_threshold: float = None,
        clock: Optional[SystemClock] = None,
        on_notification: Optional[Callable[[dict], None]] = None,
        user_id: int = None,
    ):
        self.idle_threshold = idle_threshold if idle_threshold is not None else config.IDLE_THRESHOLD
        self.clock = clock or SystemClock()
        self.on_notification = on_notification
        self.user_id = user_id if user_id is not None else config.LOCAL_USER_ID

        self.sessions: dict[str, dict] = {}
        self._current_key: Optional[str] = None
        self._last_active_tick: Optional[float] = None
        self._last_wall_tick: Optional[datetime] = None
        self._current_date = self.clock.now().date()

        self._session_id: Optional[int] = None
        self._session_mono_start: Optional[float] = None
        self._session_tracked_app_id: Optional[int] = None

        self._last_db_sync = self.clock.monotonic()
        self._db_sync_interval = config.DB_SYNC_INTERVAL
        self._marked_day: Optional[date] = None

        self._load_state()

    # -- состояние ---------------------------------------------------------

    def _load_state(self):
        saved_sessions = db.get_daily_usage(
            self._current_date,
            user_id=self.user_id,
            only_configured=True,
        )
        if saved_sessions:
            self.sessions = saved_sessions

    def _save_state(self, target_date: date):
        for key, data in list(self.sessions.items()):
            db.sync_daily_usage(
                app_identifier=key,
                display_name=data.get('title') or key,
                total_seconds=data['seconds'],
                target_date=target_date,
                user_id=self.user_id,
            )

    def _drop_inactive_sessions(self, active_targets: set[str], target_date: date):
        for session_key in set(self.sessions) - active_targets:
            data = self.sessions.pop(session_key)
            if self._current_key == session_key:
                self._current_key = None
                self._last_active_tick = None
                self._last_wall_tick = None

            db.sync_daily_usage(
                app_identifier=session_key,
                display_name=data.get('title') or session_key,
                total_seconds=data['seconds'],
                target_date=target_date,
                user_id=self.user_id,
                require_enabled=False,
            )

    # -- сеансы ------------------------------------------------------------

    def _open_session(self, tracked_app_id: int, started_at: datetime, mono: float):
        try:
            self._session_id = db.start_usage_session(tracked_app_id, started_at)
            self._session_mono_start = mono
            self._session_tracked_app_id = tracked_app_id
        except Exception:
            # Сбой журнала сеансов не должен останавливать учёт времени.
            self._session_id = None
            self._session_mono_start = None
            self._session_tracked_app_id = None

    def _close_session(self, ended_at: datetime, mono: float):
        if self._session_id is None:
            return

        duration = 0.0
        if self._session_mono_start is not None:
            duration = max(0.0, mono - self._session_mono_start)
        try:
            db.close_usage_session(self._session_id, ended_at, duration)
        except Exception:
            pass
        finally:
            self._session_id = None
            self._session_mono_start = None
            self._session_tracked_app_id = None

    # -- отметка дня -------------------------------------------------------

    def _mark_day(self, target_date: date):
        if self._marked_day == target_date:
            return
        try:
            db.start_tracking_day(target_date, user_id=self.user_id)
            self._marked_day = target_date
        except Exception:
            pass

    # -- основной цикл -----------------------------------------------------

    def tick(self, info: Optional[WindowInfo]) -> None:
        wall_now = self.clock.now()
        mono_now = self.clock.monotonic()
        raw_key = process_key(info)

        self._mark_day(self._current_date)

        if wall_now.date() != self._current_date:
            self._handle_midnight_split(wall_now, mono_now)
            self._current_date = wall_now.date()
            self._marked_day = None
            self._mark_day(self._current_date)

        active_apps = {
            app['app_identifier']: app
            for app in db.get_tracked_apps(user_id=self.user_id, only_active=True)
        }
        active_targets = set(active_apps)
        key = raw_key if raw_key in active_targets else None

        if key is not None and info is not None:
            sess = self.sessions.setdefault(key, {
                'process': info.process,
                'title': info.title,
                'seconds': 0.0,
            })
            sess['process'] = info.process
            sess['title'] = info.title

        user_active = get_idle_seconds() < self.idle_threshold
        self._apply_elapsed(key, raw_key, wall_now, mono_now, user_active)

        self._sync_session(key, wall_now, mono_now, active_apps, user_active)

        self._drop_inactive_sessions(active_targets, self._current_date)

        if mono_now - self._last_db_sync > self._db_sync_interval:
            self._save_state(self._current_date)
            self._last_db_sync = mono_now
            self._emit_notifications()

    def _apply_elapsed(self, key, raw_key, wall_now, mono_now, user_active):
        """Начисляет время за интервал, отбрасывая разрывы и скачки часов.

        Интервал относится к исходному процессу (``raw_key``), даже если
        цель уже исключена из активных: время, накопленное до отключения,
        не должно теряться.
        """
        if (self._current_key is None
                or self._current_key != raw_key
                or self._current_key not in self.sessions
                or not user_active
                or self._last_active_tick is None):
            self._current_key = key
            self._last_active_tick = mono_now if user_active else None
            self._last_wall_tick = wall_now
            return

        delta = mono_now - self._last_active_tick
        if 0 < delta <= config.MAX_TICK_GAP_SECONDS:
            wall_delta = 0.0
            if self._last_wall_tick is not None:
                wall_delta = (wall_now - self._last_wall_tick).total_seconds()
            # Расхождение монотонного и настенного времени — признак
            # перевода часов; длительность в этом случае не начисляется.
            if abs(wall_delta - delta) <= config.CLOCK_SKEW_TOLERANCE_SECONDS:
                self.sessions[self._current_key]['seconds'] += delta

        self._current_key = key
        self._last_active_tick = mono_now if user_active else None
        self._last_wall_tick = wall_now

    def _sync_session(self, key, wall_now, mono_now, active_apps, user_active):
        """Ведёт журнал сеансов при переключении программ."""
        if key is None or not user_active:
            if self._session_id is not None:
                self._close_session(wall_now, mono_now)
            return

        app = active_apps.get(key)
        if app is None:
            return

        if self._session_id is not None and self._session_tracked_app_id != app['id']:
            self._close_session(wall_now, mono_now)

        if self._session_id is None:
            self._open_session(app['id'], wall_now, mono_now)

    def _handle_midnight_split(self, wall_now: datetime, mono_now: float):
        midnight = datetime.combine(wall_now.date(), dt_time.min)

        if self._current_key and self._last_wall_tick and self._last_wall_tick < midnight:
            delta_old = (midnight - self._last_wall_tick).total_seconds()
            if 0 < delta_old <= config.MAX_TICK_GAP_SECONDS:
                self.sessions[self._current_key]['seconds'] += delta_old

        self._close_session(midnight, mono_now)
        self._save_state(self._current_date)
        self.sessions.clear()

    def _emit_notifications(self):
        if self.on_notification is None:
            return
        try:
            from services import notifications

            for notification in notifications.collect_pending_notifications(
                self._current_date,
                user_id=self.user_id,
            ):
                self.on_notification(notification)
        except Exception:
            # Уведомления не должны ломать учёт времени.
            pass

    # -- публичный интерфейс ----------------------------------------------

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

    def stop(self):
        """Завершает учёт: закрывает сеанс и сохраняет состояние."""
        mono_now = self.clock.monotonic()
        self._close_session(self.clock.now(), mono_now)
        self._save_state(self._current_date)