"""Миграции существующей базы TimeQuest.

Модуль приводит базу к актуальной схеме без потери накопленных данных:

* создаёт локальный профиль и привязывает к нему осиротевшие записи;
* объединяет исторические идентификаторы вида ``процесс::заголовок``
  в стабильный идентификатор процесса;
* сливает дубликаты ``daily_usage`` и добавляет уникальность
  «приложение + дата».

Все операции идемпотентны: повторный запуск ничего не меняет.
"""

import sqlite3
from collections import defaultdict
from datetime import datetime


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    ).fetchone()
    return row is not None


def _has_unique_index(
    conn: sqlite3.Connection,
    table: str,
    columns: tuple[str, ...],
) -> bool:
    for index_row in conn.execute(f'PRAGMA index_list("{table}")').fetchall():
        # sqlite_master: seq, name, unique, origin, partial
        index_name = index_row[1]
        is_unique = bool(index_row[2])
        if not is_unique:
            continue
        info = conn.execute(f'PRAGMA index_info("{index_name}")').fetchall()
        index_columns = tuple(row[2] for row in info)
        if index_columns == columns:
            return True
    return False


def _ensure_local_user(conn: sqlite3.Connection, user_id: int, username: str) -> None:
    if not _table_exists(conn, "users"):
        return

    row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is not None:
        return

    now = datetime.now().isoformat(sep=" ")
    conn.execute(
        "INSERT INTO users (id, username, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (user_id, username, "", now),
    )


def _attach_orphans(conn: sqlite3.Connection, user_id: int) -> None:
    if not _table_exists(conn, "tracked_apps"):
        return
    conn.execute(
        "UPDATE tracked_apps SET user_id = ? WHERE user_id NOT IN (SELECT id FROM users)",
        (user_id,),
    )


def _legacy_identifier(app_identifier: str) -> str:
    """``chrome.exe::YouTube`` -> ``chrome.exe``."""
    return app_identifier.split("::", 1)[0].strip().casefold()


def _merge_tracked_apps(conn: sqlite3.Connection) -> None:
    if not _table_exists(conn, "tracked_apps"):
        return

    rows = conn.execute(
        "SELECT id, user_id, app_identifier, display_name, daily_limit_minutes, is_enabled "
        "FROM tracked_apps ORDER BY id"
    ).fetchall()

    groups: dict[tuple[int, str], list[tuple]] = defaultdict(list)
    for row in rows:
        app_id, owner_id, identifier, display_name, limit_minutes, is_enabled = row
        groups[(owner_id, _legacy_identifier(identifier))].append(row)

    for (owner_id, identifier), group in groups.items():
        if not identifier:
            continue

        survivor = group[0]
        survivor_id = survivor[0]

        limit_minutes = max(int(row[4] or 0) for row in group)
        is_active = any(bool(row[5]) for row in group) and limit_minutes > 0
        display_name = next(
            (row[3] for row in group if row[3]),
            survivor[3] or identifier,
        )

        # Сначала переносим данные и удаляем дубликаты: иначе обновление
        # идентификатора нарушит UNIQUE (user_id, app_identifier).
        for duplicate in group[1:]:
            duplicate_id = duplicate[0]
            _merge_daily_usage(conn, duplicate_id, survivor_id)
            _reassign_sessions(conn, duplicate_id, survivor_id)
            _reset_conflicting_results(conn, duplicate_id, survivor_id)
            _reassign_notifications(conn, duplicate_id, survivor_id)
            conn.execute("DELETE FROM tracked_apps WHERE id = ?", (duplicate_id,))

        conn.execute(
            "UPDATE tracked_apps SET app_identifier = ?, display_name = ?, "
            "daily_limit_minutes = ?, is_enabled = ? WHERE id = ?",
            (
                identifier,
                display_name,
                limit_minutes,
                1 if is_active else 0,
                survivor_id,
            ),
        )


def _merge_daily_usage(conn: sqlite3.Connection, from_id: int, to_id: int) -> None:
    if not _table_exists(conn, "daily_usage"):
        return

    rows = conn.execute(
        "SELECT date, total_seconds FROM daily_usage WHERE tracked_app_id = ?",
        (from_id,),
    ).fetchall()

    for usage_date, total_seconds in rows:
        existing = conn.execute(
            "SELECT id, total_seconds FROM daily_usage "
            "WHERE tracked_app_id = ? AND date = ?",
            (to_id, usage_date),
        ).fetchone()
        if existing is None:
            conn.execute(
                "UPDATE daily_usage SET tracked_app_id = ? WHERE tracked_app_id = ? AND date = ?",
                (to_id, from_id, usage_date),
            )
        else:
            conn.execute(
                "UPDATE daily_usage SET total_seconds = ? WHERE id = ?",
                (int(existing[1] or 0) + int(total_seconds or 0), existing[0]),
            )
            conn.execute(
                "DELETE FROM daily_usage WHERE tracked_app_id = ? AND date = ?",
                (from_id, usage_date),
            )


def _reassign_sessions(conn: sqlite3.Connection, from_id: int, to_id: int) -> None:
    if _table_exists(conn, "usage_sessions"):
        conn.execute(
            "UPDATE usage_sessions SET tracked_app_id = ? WHERE tracked_app_id = ?",
            (to_id, from_id),
        )


def _reset_conflicting_results(conn: sqlite3.Connection, from_id: int, to_id: int) -> None:
    if not _table_exists(conn, "daily_results"):
        return

    rows = conn.execute(
        "SELECT id, user_id, date FROM daily_results WHERE tracked_app_id = ?",
        (from_id,),
    ).fetchall()

    for result_id, owner_id, result_date in rows:
        conflict = conn.execute(
            "SELECT id FROM daily_results "
            "WHERE user_id = ? AND tracked_app_id = ? AND date = ?",
            (owner_id, to_id, result_date),
        ).fetchone()
        if conflict is not None:
            conn.execute("DELETE FROM daily_results WHERE id = ?", (result_id,))
        else:
            conn.execute(
                "UPDATE daily_results SET tracked_app_id = ? WHERE id = ?",
                (to_id, result_id),
            )


def _reassign_notifications(conn: sqlite3.Connection, from_id: int, to_id: int) -> None:
    if not _table_exists(conn, "notification_events"):
        return

    rows = conn.execute(
        "SELECT id, user_id, date, threshold_percent FROM notification_events "
        "WHERE tracked_app_id = ?",
        (from_id,),
    ).fetchall()

    for event_id, owner_id, event_date, threshold in rows:
        conflict = conn.execute(
            "SELECT id FROM notification_events "
            "WHERE user_id = ? AND tracked_app_id = ? AND date = ? AND threshold_percent = ?",
            (owner_id, to_id, event_date, threshold),
        ).fetchone()
        if conflict is not None:
            conn.execute("DELETE FROM notification_events WHERE id = ?", (event_id,))
        else:
            conn.execute(
                "UPDATE notification_events SET tracked_app_id = ? WHERE id = ?",
                (to_id, event_id),
            )


def _deduplicate_daily_usage(conn: sqlite3.Connection) -> None:
    if not _table_exists(conn, "daily_usage"):
        return

    rows = conn.execute(
        "SELECT tracked_app_id, date, SUM(total_seconds) AS total, COUNT(*) AS amount "
        "FROM daily_usage GROUP BY tracked_app_id, date HAVING amount > 1"
    ).fetchall()

    for tracked_app_id, usage_date, total, _amount in rows:
        keep = conn.execute(
            "SELECT MIN(id) FROM daily_usage WHERE tracked_app_id = ? AND date = ?",
            (tracked_app_id, usage_date),
        ).fetchone()[0]
        conn.execute(
            "UPDATE daily_usage SET total_seconds = ? WHERE id = ?",
            (int(total or 0), keep),
        )
        conn.execute(
            "DELETE FROM daily_usage WHERE tracked_app_id = ? AND date = ? AND id != ?",
            (tracked_app_id, usage_date, keep),
        )


def _ensure_daily_usage_unique(conn: sqlite3.Connection) -> None:
    if not _table_exists(conn, "daily_usage"):
        return
    if _has_unique_index(conn, "daily_usage", ("tracked_app_id", "date")):
        return
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS unique_app_date "
        "ON daily_usage (tracked_app_id, date)"
    )


def run_migrations(engine, user_id: int = 1, username: str = "local") -> None:
    """Применяет миграции к файловой базе SQLite."""
    database = engine.url.database
    if not database:
        # База в памяти: схема создаётся с нуля через create_all.
        return

    conn = sqlite3.connect(database)
    try:
        conn.execute("BEGIN")
        _ensure_local_user(conn, user_id, username)
        _attach_orphans(conn, user_id)
        _merge_tracked_apps(conn)
        _deduplicate_daily_usage(conn)
        _ensure_daily_usage_unique(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()