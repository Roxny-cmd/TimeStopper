"""Тесты миграций существующей базы TimeQuest."""

import shutil
import sqlite3
import unittest
from pathlib import Path

from sqlalchemy import create_engine

from database import migrations


LEGACY_SCHEMA = """
CREATE TABLE users (
    id INTEGER NOT NULL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(400) NOT NULL,
    created_at DATETIME NOT NULL
);
CREATE TABLE tracked_apps (
    id INTEGER NOT NULL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    app_identifier VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    daily_limit_minutes INTEGER NOT NULL,
    is_enabled BOOLEAN NOT NULL,
    CONSTRAINT unique_user_app UNIQUE (user_id, app_identifier)
);
CREATE TABLE daily_usage (
    id INTEGER NOT NULL PRIMARY KEY,
    tracked_app_id INTEGER NOT NULL,
    date DATE NOT NULL,
    total_seconds INTEGER NOT NULL
);
CREATE TABLE usage_sessions (
    id INTEGER NOT NULL PRIMARY KEY,
    tracked_app_id INTEGER NOT NULL,
    started_at DATETIME NOT NULL,
    ended_at DATETIME,
    duration_seconds INTEGER NOT NULL
);
CREATE TABLE daily_results (
    id INTEGER NOT NULL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    tracked_app_id INTEGER NOT NULL,
    date DATE NOT NULL,
    result VARCHAR(50) NOT NULL,
    processed BOOLEAN NOT NULL,
    CONSTRAINT unique_daily_result UNIQUE (user_id, tracked_app_id, date)
);
"""


class MigrationTests(unittest.TestCase):
    def setUp(self):
        # Каталог внутри проекта: временный каталог ОС может быть
        # недоступен для записи в ограниченном окружении.
        self.temp_dir = Path(__file__).resolve().parent / "_tmp_migrations"
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.temp_dir / "test.db"
        self.conn = sqlite3.connect(self.db_path)
        self.conn.executescript(LEGACY_SCHEMA)

    def tearDown(self):
        try:
            self.conn.close()
        finally:
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def run_migrations(self):
        self.conn.commit()
        self.conn.close()
        engine = create_engine(f"sqlite:///{self.db_path.as_posix()}")
        try:
            migrations.run_migrations(engine, user_id=1, username="local")
        finally:
            engine.dispose()
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        return self.conn

    def _apps(self):
        return self.conn.execute(
            "SELECT id, app_identifier, display_name, daily_limit_minutes, is_enabled "
            "FROM tracked_apps ORDER BY id"
        ).fetchall()

    def test_legacy_identifiers_are_merged_into_process(self):
        self.conn.executemany(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (?, 1, ?, ?, ?, ?)",
            [
                (1, "pycharm64.exe::main.py", "TimeStopper - main.py", 0, 1),
                (2, "pycharm64.exe::daily_reset.py", "TimeStopper - daily_reset.py", 0, 1),
                (3, "chrome.exe", "Google Chrome", 60, 1),
            ],
        )

        self.run_migrations()
        apps = self._apps()

        identifiers = [row["app_identifier"] for row in apps]
        self.assertEqual(sorted(identifiers), ["chrome.exe", "pycharm64.exe"])
        pycharm = next(row for row in apps if row["app_identifier"] == "pycharm64.exe")
        self.assertFalse(bool(pycharm["is_enabled"]))

    def test_usage_of_merged_apps_is_summed(self):
        self.conn.executemany(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (?, 1, ?, ?, ?, ?)",
            [
                (1, "pycharm64.exe::main.py", "main", 0, 1),
                (2, "pycharm64.exe::other.py", "other", 0, 1),
            ],
        )
        self.conn.executemany(
            "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
            "VALUES (?, ?, '2026-12-05', ?)",
            [(1, 1, 30), (2, 2, 12)],
        )

        self.run_migrations()

        rows = self.conn.execute(
            "SELECT tracked_app_id, date, total_seconds FROM daily_usage ORDER BY id"
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["total_seconds"], 42)

    def test_local_user_is_created_and_orphans_attached(self):
        self.conn.execute(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (1, 1, 'chrome.exe', 'Chrome', 60, 1)"
        )

        self.run_migrations()

        users = self.conn.execute("SELECT id, username FROM users").fetchall()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["username"], "local")
        self.assertEqual(self.conn.execute("SELECT user_id FROM tracked_apps").fetchone()[0], 1)

    def test_duplicate_daily_usage_rows_are_collapsed(self):
        self.conn.execute(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (1, 1, 'chrome.exe', 'Chrome', 60, 1)"
        )
        self.conn.executemany(
            "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
            "VALUES (?, 1, '2026-12-05', ?)",
            [(1, 10), (2, 20)],
        )

        self.run_migrations()

        rows = self.conn.execute(
            "SELECT total_seconds FROM daily_usage WHERE tracked_app_id = 1"
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["total_seconds"], 30)

    def test_unique_index_is_created(self):
        self.run_migrations()

        indexes = self.conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'index' AND tbl_name = 'daily_usage' AND name = 'unique_app_date'"
        ).fetchall()
        self.assertEqual(len(indexes), 1)

    def test_duplicate_insert_is_rejected_after_migration(self):
        self.conn.execute(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (1, 1, 'chrome.exe', 'Chrome', 60, 1)"
        )
        self.conn.execute(
            "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
            "VALUES (1, 1, '2026-12-05', 10)"
        )

        conn = self.run_migrations()

        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
                "VALUES (2, 1, '2026-12-05', 20)"
            )

    def test_migrations_are_idempotent(self):
        self.conn.execute(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (1, 1, 'chrome.exe', 'Chrome', 60, 1)"
        )
        self.conn.execute(
            "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
            "VALUES (1, 1, '2026-12-05', 10)"
        )

        self.run_migrations()
        first = [tuple(row) for row in self._apps()]
        usage_first = self.conn.execute("SELECT COUNT(*) FROM daily_usage").fetchone()[0]

        self.conn.commit()
        self.conn.close()
        engine = create_engine(f"sqlite:///{self.db_path.as_posix()}")
        try:
            migrations.run_migrations(engine, user_id=1, username="local")
        finally:
            engine.dispose()

        self.conn = sqlite3.connect(self.db_path)
        self.assertEqual([tuple(row) for row in self._apps()], first)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM daily_usage").fetchone()[0],
            usage_first,
        )

    def test_merge_handles_existing_plain_identifier(self):
        """Случай реальной базы: есть и ``exe``, и ``exe::заголовок``."""
        self.conn.executemany(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (?, 1, ?, ?, ?, ?)",
            [
                (1, "pycharm64.exe::main.py", "main", 0, 1),
                (2, "pycharm64.exe::daily_reset.py", "daily_reset", 0, 1),
                (3, "pycharm64.exe", "plain", 0, 1),
            ],
        )

        self.run_migrations()

        apps = self._apps()
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["app_identifier"], "pycharm64.exe")

    def test_merge_sums_usage_across_plain_and_legacy_rows(self):
        self.conn.executemany(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (?, 1, ?, ?, ?, ?)",
            [
                (1, "pycharm64.exe::main.py", "main", 0, 1),
                (2, "pycharm64.exe", "plain", 0, 1),
            ],
        )
        self.conn.executemany(
            "INSERT INTO daily_usage (id, tracked_app_id, date, total_seconds) "
            "VALUES (?, ?, '2026-12-18', ?)",
            [(1, 1, 12), (2, 2, 6)],
        )

        self.run_migrations()

        rows = self.conn.execute(
            "SELECT tracked_app_id, total_seconds FROM daily_usage ORDER BY id"
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["total_seconds"], 18)

    def test_absolute_limits_are_preserved_on_merge(self):
        self.conn.executemany(
            "INSERT INTO tracked_apps "
            "(id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled) "
            "VALUES (?, 1, ?, ?, ?, ?)",
            [
                (1, "chrome.exe::A", "A", 30, 1),
                (2, "chrome.exe::B", "B", 120, 0),
            ],
        )

        self.run_migrations()

        apps = self._apps()
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["daily_limit_minutes"], 120)
        self.assertTrue(bool(apps[0]["is_enabled"]))


if __name__ == "__main__":
    unittest.main()
