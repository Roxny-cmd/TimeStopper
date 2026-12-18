"""Тесты игровой системы: результаты дня, баллы, повторные начисления."""

import unittest
from datetime import date
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import config
from database import db
from database.models import Base
from services import day_results, points


class PointsTestCase(unittest.TestCase):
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


class PointsRuleTests(PointsTestCase):
    def test_met_limit_gives_configured_points(self):
        self.assertEqual(
            points.points_for_result(config.DAILY_RESULT_MET),
            config.POINTS_LIMIT_MET,
        )

    def test_exceeded_limit_takes_configured_points(self):
        self.assertEqual(
            points.points_for_result(config.DAILY_RESULT_EXCEEDED),
            config.POINTS_LIMIT_EXCEEDED,
        )

    def test_unknown_result_is_rejected(self):
        with self.assertRaises(ValueError):
            points.points_for_result("unknown")

    def test_evaluate_app_compares_seconds_with_limit(self):
        self.assertEqual(
            day_results.evaluate_app(90 * 60, 90),
            config.DAILY_RESULT_MET,
        )
        self.assertEqual(
            day_results.evaluate_app(91 * 60, 90),
            config.DAILY_RESULT_EXCEEDED,
        )

    def test_zero_limit_cannot_be_evaluated(self):
        with self.assertRaises(ValueError):
            day_results.evaluate_app(10, 0)


class PointBalanceTests(PointsTestCase):
    def test_balance_starts_at_zero(self):
        self.assertEqual(db.get_balance(), 0)

    def test_balance_is_sum_of_transactions(self):
        db.change_points(20, "Лимит соблюдён", "2026-12-17")
        self.assertEqual(db.get_balance(), 20)

        # Списание больше баланса ограничивается нулём.
        db.change_points(-30, "Лимит превышен", "2026-12-18")
        self.assertEqual(db.get_balance(), 0)

    def test_balance_never_goes_negative(self):
        delta = db.change_points(-30, "Штраф", "2026-12-18")
        self.assertEqual(delta, 0)
        self.assertEqual(db.get_balance(), 0)

    def test_negative_balance_allowed_explicitly(self):
        db.change_points(-30, "Штраф", "2026-12-18", allow_negative=True)
        self.assertEqual(db.get_balance(), -30)

    def test_invalid_amounts_are_rejected(self):
        for amount in (1.5, "20", True):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    db.change_points(amount, "Причина", "2026-12-18")

    def test_empty_reason_is_rejected(self):
        with self.assertRaises(ValueError):
            db.change_points(20, "  ", "2026-12-18")

    def test_transactions_are_recorded(self):
        db.change_points(20, "Лимит соблюдён", "2026-12-17")

        transactions = db.get_point_transactions()
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]["amount"], 20)
        self.assertEqual(transactions[0]["date_key"], "2026-12-17")


class GrantForResultTests(PointsTestCase):
    def _make_result(self, used_seconds, limit_minutes=90, result_date=date(2026, 12, 17)):
        app_id = db.configure_tracked_app("chrome.exe", "Google Chrome", limit_minutes)
        db.start_tracking_day(result_date)
        db.sync_daily_usage(
            "chrome.exe",
            "Google Chrome",
            used_seconds,
            result_date,
        )
        day_results.finalize_day(result_date)
        return app_id

    def test_met_limit_grants_once(self):
        self._make_result(60 * 60)

        report = points.process_unprocessed_results()
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]["delta"], config.POINTS_LIMIT_MET)
        self.assertEqual(db.get_balance(), config.POINTS_LIMIT_MET)

    def test_repeated_processing_does_not_grant_twice(self):
        self._make_result(60 * 60)

        points.process_unprocessed_results()
        points.process_unprocessed_results()
        points.process_unprocessed_results()

        self.assertEqual(db.get_balance(), config.POINTS_LIMIT_MET)
        self.assertEqual(len(db.get_point_transactions()), 1)

    def test_exceeded_limit_takes_points(self):
        db.change_points(100, "Стартовый баланс", "2026-12-16")
        self._make_result(120 * 60)

        points.process_unprocessed_results()

        self.assertEqual(db.get_balance(), 100 + config.POINTS_LIMIT_EXCEEDED)

    def test_processed_flag_is_set(self):
        self._make_result(60 * 60)
        points.process_unprocessed_results()

        results = db.get_daily_results(date(2026, 12, 17))
        self.assertTrue(results[0]["processed"])

    def test_day_without_tracking_is_not_finalized(self):
        db.configure_tracked_app("chrome.exe", "Google Chrome", 90)
        db.sync_daily_usage("chrome.exe", "Google Chrome", 3600, date(2026, 12, 17))

        created = day_results.finalize_day(date(2026, 12, 17))

        self.assertEqual(created, [])
        self.assertEqual(db.get_balance(), 0)

    def test_finalize_day_is_idempotent(self):
        self._make_result(60 * 60)

        again = day_results.finalize_day(date(2026, 12, 17))

        self.assertEqual(again, [])
        self.assertEqual(len(db.get_daily_results(date(2026, 12, 17))), 1)

    def test_result_is_created_for_each_active_target(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 90)
        db.configure_tracked_app("discord.exe", "Discord", 30)
        db.configure_tracked_app("steam.exe", "Steam", 60, is_enabled=False)
        db.start_tracking_day(date(2026, 12, 17))

        created = day_results.finalize_day(date(2026, 12, 17))

        self.assertEqual(len(created), 2)
        self.assertEqual(
            {item["app_identifier"] for item in created},
            {"chrome.exe", "discord.exe"},
        )

    def test_pending_days_are_processed_on_startup(self):
        app_id = db.configure_tracked_app("chrome.exe", "Chrome", 90)
        db.start_tracking_day(date(2026, 12, 16))
        db.sync_daily_usage("chrome.exe", "Chrome", 3600, date(2026, 12, 16))

        report = day_results.process_pending_days(today=date(2026, 12, 18))

        self.assertEqual(len(report["finalized"]), 1)
        self.assertEqual(report["finalized"][0]["result"], config.DAILY_RESULT_MET)
        self.assertEqual(db.get_balance(), config.POINTS_LIMIT_MET)

    def test_today_is_not_finalized_early(self):
        db.configure_tracked_app("chrome.exe", "Chrome", 90)
        db.start_tracking_day(date(2026, 12, 18))

        report = day_results.process_pending_days(today=date(2026, 12, 18))

        self.assertEqual(report["finalized"], [])


if __name__ == "__main__":
    unittest.main()