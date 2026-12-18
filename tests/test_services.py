"""Тесты наград, уведомлений и статистики."""

import unittest
from datetime import date, datetime
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import config
from database import db
from database.db import InsufficientPointsError
from database.models import Base
from services import notifications, rewards, statistics


class ServiceTestCase(unittest.TestCase):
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


class RewardTests(ServiceTestCase):
    def test_default_catalog_is_created_once(self):
        created = rewards.ensure_default_rewards()
        again = rewards.ensure_default_rewards()

        self.assertGreater(created, 0)
        self.assertEqual(again, 0)
        self.assertEqual(len(db.list_rewards()), created)

    def test_reward_validation(self):
        for price in (0, -5, True, 1.5):
            with self.subTest(price=price):
                with self.assertRaises(ValueError):
                    db.create_reward("Награда", "Описание", price)

        with self.assertRaises(ValueError):
            db.create_reward("   ", "Описание", 10)

    def test_catalog_shows_affordability(self):
        reward_id = db.create_reward("Тема", "Описание", 100)
        db.change_points(40, "Начисление", "2026-12-18")

        catalog = rewards.get_catalog()

        item = next(row for row in catalog if row["id"] == reward_id)
        self.assertFalse(item["affordable"])
        self.assertEqual(item["shortage"], 60)

    def test_purchase_deducts_points_and_records_history(self):
        reward_id = db.create_reward("Тема", "Описание", 50)
        db.change_points(120, "Начисление", "2026-12-18")

        purchase = rewards.buy_reward(reward_id)

        self.assertEqual(purchase["points_spent"], 50)
        self.assertEqual(purchase["balance"], 70)
        self.assertEqual(db.get_balance(), 70)
        self.assertTrue(rewards.has_reward(reward_id))

        history = db.get_point_transactions()
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["amount"], -50)

    def test_purchase_fails_without_enough_points(self):
        reward_id = db.create_reward("Дорогая тема", "Описание", 500)
        db.change_points(30, "Начисление", "2026-12-18")

        with self.assertRaises(InsufficientPointsError):
            rewards.buy_reward(reward_id)

        self.assertEqual(db.get_balance(), 30)
        self.assertEqual(db.get_purchased_rewards(), [])

    def test_unknown_reward_is_rejected(self):
        with self.assertRaises(ValueError):
            rewards.buy_reward(999)


class NotificationTests(ServiceTestCase):
    def test_thresholds_are_progressive(self):
        self.assertEqual(notifications.thresholds_for(0, 1000), [])
        self.assertEqual(notifications.thresholds_for(760, 1000), [75])
        self.assertEqual(notifications.thresholds_for(920, 1000), [75, 90])
        self.assertEqual(notifications.thresholds_for(1000, 1000), [75, 90, 100])

    def test_zero_limit_produces_no_notifications(self):
        self.assertEqual(notifications.thresholds_for(10, 0), [])

    def test_notification_is_emitted_once_per_threshold(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 10)
        db.sync_daily_usage("chrome.exe", "Chrome", 8 * 60, date(2026, 12, 18))

        first = notifications.collect_pending_notifications(date(2026, 12, 18))
        second = notifications.collect_pending_notifications(date(2026, 12, 18))

        self.assertEqual([item["threshold_percent"] for item in first], [75])
        self.assertEqual(second, [])

    def test_new_threshold_is_reported_later(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 10)
        db.sync_daily_usage("chrome.exe", "Chrome", 8 * 60, date(2026, 12, 18))
        notifications.collect_pending_notifications(date(2026, 12, 18))

        db.sync_daily_usage("chrome.exe", "Chrome", 9.5 * 60, date(2026, 12, 18))
        later = notifications.collect_pending_notifications(date(2026, 12, 18))

        self.assertEqual([item["threshold_percent"] for item in later], [90])

    def test_notifications_can_be_disabled(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 10)
        db.sync_daily_usage("chrome.exe", "Chrome", 9.5 * 60, date(2026, 12, 18))

        with patch.object(config, "NOTIFICATIONS_ENABLED", False):
            result = notifications.collect_pending_notifications(date(2026, 12, 18))

        self.assertEqual(result, [])

    def test_notification_has_readable_text(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 10)
        db.sync_daily_usage("chrome.exe", "Chrome", 10 * 60, date(2026, 12, 18))

        items = notifications.collect_pending_notifications(date(2026, 12, 18))
        text = notifications.format_notification(items[-1])

        self.assertIn("Лимит достигнут", text)


class StatisticsTests(ServiceTestCase):
    def _seed(self):
        chrome = db.configure_tracked_app("chrome.exe", "Chrome", 60)
        discord = db.configure_tracked_app("discord.exe", "Discord", 30)
        db.sync_daily_usage("chrome.exe", "Chrome", 1800, date(2026, 12, 16))
        db.sync_daily_usage("discord.exe", "Discord", 600, date(2026, 12, 16))
        db.sync_daily_usage("chrome.exe", "Chrome", 3600, date(2026, 12, 17))
        return chrome, discord

    def test_daily_overview_shows_progress(self):
        self._seed()

        overview = statistics.daily_overview(date(2026, 12, 17))

        self.assertEqual(overview["date"], date(2026, 12, 17))
        self.assertEqual(overview["total_used_seconds"], 3600)
        self.assertEqual(len(overview["apps"]), 2)

    def test_daily_overview_reports_exceeded_limit(self):
        self._seed()
        db.sync_daily_usage("chrome.exe", "Chrome", 3600 + 60, date(2026, 12, 17))

        overview = statistics.daily_overview(date(2026, 12, 17))
        chrome = next(
            row for row in overview["apps"] if row["app_identifier"] == "chrome.exe"
        )

        self.assertTrue(chrome["exceeded"])
        self.assertEqual(chrome["remaining_seconds"], 0)

    def test_daily_summary_includes_empty_days(self):
        self._seed()

        totals = statistics.totals_by_days(days=3)

        self.assertEqual(len(totals), 3)
        self.assertEqual(
            [row["date"] for row in totals],
            [date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 18)],
        )

    def test_week_overview_aggregates_apps(self):
        self._seed()

        week = statistics.week_overview(date(2026, 12, 18))
        by_identifier = {
            row["app_identifier"]: row["total_seconds"]
            for row in week["app_totals"]
        }

        self.assertEqual(by_identifier["chrome.exe"], 1800 + 3600)
        self.assertEqual(by_identifier["discord.exe"], 600)

    def test_period_overview_rejects_reversed_range(self):
        with self.assertRaises(ValueError):
            statistics.period_overview(date(2026, 12, 18), date(2026, 12, 16))

    def test_totals_by_days_validates_argument(self):
        with self.assertRaises(ValueError):
            statistics.totals_by_days(days=0)

    def test_day_sessions_returns_recorded_sessions(self):
        app_id = db.configure_tracked_app("chrome.exe", "Chrome", 60)
        session_id = db.start_usage_session(
            app_id,
            datetime(2026, 12, 18, 10, 0, 0),
        )
        db.close_usage_session(session_id, datetime(2026, 12, 18, 10, 10, 0), 600)

        sessions = statistics.day_sessions(date(2026, 12, 18))

        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["duration_seconds"], 600)


if __name__ == "__main__":
    unittest.main()