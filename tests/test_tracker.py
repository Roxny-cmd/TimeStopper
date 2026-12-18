"""Тесты трекера и работы с приложениями (учёт времени)."""

import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import db
from database.models import Base
from services import desktop_tracker
from services.daily_reset import ActiveTimeTracker, process_key
from services.desktop_tracker import WindowInfo


class FakeClock:
    """Управляемые часы для детерминированных тестов трекера."""

    def __init__(self, start_wall: datetime = datetime(2026, 12, 18, 12, 0, 0)):
        self.wall = start_wall
        self.mono = 0.0

    def now(self) -> datetime:
        return self.wall

    def monotonic(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += timedelta(seconds=seconds)


class ProcessKeyTests(unittest.TestCase):
    def test_key_depends_only_on_process_name(self):
        first = WindowInfo(process="chrome.exe", title="YouTube", timestamp=1.0)
        second = WindowInfo(process="chrome.exe", title="GitHub", timestamp=2.0)

        self.assertEqual(process_key(first), "chrome.exe")
        self.assertEqual(process_key(first), process_key(second))

    def test_process_name_is_case_insensitive(self):
        self.assertEqual(
            process_key(WindowInfo(process="Chrome.EXE", title="x", timestamp=1.0)),
            "chrome.exe",
        )

    def test_missing_or_blank_process_is_not_tracked(self):
        self.assertIsNone(process_key(None))
        self.assertIsNone(
            process_key(WindowInfo(process="  ", title="x", timestamp=1.0))
        )


class ActiveWindowTests(unittest.TestCase):
    def test_browser_is_returned_as_process_with_title_only(self):
        with (
            patch.object(desktop_tracker.win32gui, "GetForegroundWindow", return_value=10),
            patch.object(
                desktop_tracker.win32process,
                "GetWindowThreadProcessId",
                return_value=(0, 20),
            ),
            patch.object(desktop_tracker.psutil, "Process") as process_class,
            patch.object(
                desktop_tracker.win32gui,
                "GetWindowText",
                return_value="YouTube — Google Chrome",
            ),
            patch.object(desktop_tracker.time, "time", return_value=123.0),
        ):
            process_class.return_value.name.return_value = "chrome.exe"
            info = desktop_tracker.get_active_window()

        self.assertEqual(
            info,
            WindowInfo(
                process="chrome.exe",
                title="YouTube — Google Chrome",
                timestamp=123.0,
            ),
        )

    def test_ignored_process_is_skipped(self):
        with (
            patch.object(desktop_tracker.win32gui, "GetForegroundWindow", return_value=10),
            patch.object(
                desktop_tracker.win32process,
                "GetWindowThreadProcessId",
                return_value=(0, 20),
            ),
            patch.object(desktop_tracker.psutil, "Process") as process_class,
        ):
            process_class.return_value.name.return_value = "explorer.exe"
            self.assertIsNone(desktop_tracker.get_active_window())


class TrackerTestCase(unittest.TestCase):
    """Общая тестовая база: изолированная SQLite в памяти."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.session_patch = patch(
            "database.db.get_session", return_value=self.session
        )
        self.session_patch.start()

        db.ensure_local_user(user_id=1)

    def tearDown(self):
        self.session_patch.stop()
        self.session.close()
        self.engine.dispose()

    def make_tracker(self, clock, on_notification=None, idle=0.0):
        with patch("services.daily_reset.get_idle_seconds", return_value=idle):
            tracker = ActiveTimeTracker(
                idle_threshold=60,
                clock=clock,
                on_notification=on_notification,
            )
        return tracker


class TrackerTimeAccountingTests(TrackerTestCase):
    def test_titles_do_not_split_time_for_same_program(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)

            tracker.tick(WindowInfo("chrome.exe", "YouTube", 0.0))
            clock.advance(10)
            tracker.tick(WindowInfo("chrome.exe", "GitHub", 10.0))
            clock.advance(5)
            tracker.tick(WindowInfo("discord.exe", "Discord", 15.0))

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(set(sessions), {"chrome.exe"})
        self.assertEqual(sessions["chrome.exe"]["seconds"], 10.0)
        self.assertEqual(sessions["chrome.exe"]["title"], "GitHub")

    def test_unselected_program_is_not_tracked(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            clock.advance(30)
            tracker.tick(WindowInfo("discord.exe", "Discord", 0.0))

        self.assertEqual(tracker.get_sessions(), [])
        self.assertIsNone(tracker._current_key)

    def test_idle_time_is_not_counted(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))

        with patch("services.daily_reset.get_idle_seconds", return_value=600.0):
            clock.advance(10)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 10.0))

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(sessions["chrome.exe"]["seconds"], 0.0)

    def test_large_gap_after_sleep_is_not_counted(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))

            # Компьютер «спал» восемь часов.
            clock.advance(8 * 3600)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 1.0))

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(sessions["chrome.exe"]["seconds"], 0.0)

    def test_clock_jump_is_not_counted(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))

            # Монотонное время идёт на 10 секунд, а настенные часы
            # перескочили на час вперёд.
            clock.mono += 10
            clock.wall = clock.wall.replace(hour=13)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 10.0))

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(sessions["chrome.exe"]["seconds"], 0.0)

    def test_normal_interval_is_counted(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))
            clock.advance(60)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 60.0))

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(sessions["chrome.exe"]["seconds"], 60.0)

    def test_disabling_target_saves_accumulated_time(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))
            clock.advance(10)
            db.set_tracked_app_enabled("chrome.exe", False)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 10.0))

        self.assertEqual(tracker.get_sessions(), [])
        usage = db.get_daily_usage(date(2026, 12, 18))
        self.assertEqual(usage["chrome.exe"]["seconds"], 10.0)


class TrackerPersistenceTests(TrackerTestCase):
    def test_state_is_loaded_from_database(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        db.sync_daily_usage("chrome.exe", "Chrome", 120, date(2026, 12, 18))

        tracker = self.make_tracker(FakeClock())

        sessions = {s["key"]: s for s in tracker.get_sessions()}
        self.assertEqual(sessions["chrome.exe"]["seconds"], 120.0)

    def test_force_save_writes_time(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))
            clock.advance(30)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 30.0))

        tracker.force_save()

        usage = db.get_daily_usage(date(2026, 12, 18))
        self.assertEqual(usage["chrome.exe"]["seconds"], 30.0)

    def test_tracking_day_is_recorded(self):
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))

        self.assertTrue(db.is_day_covered(date(2026, 12, 18)))

    def test_sessions_are_recorded(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 60)
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(idle_threshold=60, clock=clock)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))
            clock.advance(30)
            tracker.tick(WindowInfo("discord.exe", "Discord", 30.0))
            tracker.stop()

        sessions = db.get_usage_sessions(date(2026, 12, 18))
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["app_identifier"], "chrome.exe")
        self.assertEqual(sessions[0]["duration_seconds"], 30)

    def test_notifications_are_emitted_once(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 1)
        received = []
        clock = FakeClock()

        with patch("services.daily_reset.get_idle_seconds", return_value=0.0):
            tracker = ActiveTimeTracker(
                idle_threshold=60,
                clock=clock,
                on_notification=received.append,
            )
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 0.0))
            clock.advance(60)
            tracker.tick(WindowInfo("chrome.exe", "Chrome", 60.0))
            # Проверка уведомлений идёт после сохранения состояния.
            tracker.force_save()
            tracker._emit_notifications()
            tracker._emit_notifications()

        thresholds = [item["threshold_percent"] for item in received]
        self.assertEqual(thresholds, [75, 90, 100])


if __name__ == "__main__":
    unittest.main()
