"""Уведомления о приближении к дневному лимиту.

Сервис не зависит от способа показа: он определяет, какие напоминания
нужно выдать, и запоминает их, чтобы одно и то же уведомление не
показывалось повторно. Показ (системный тост, окно или консоль)
реализуется на уровне вызывающего кода.
"""

from datetime import date

import config
from database import db


def thresholds_for(used_seconds: float, limit_seconds: float) -> list[int]:
    """Пороги, которые уже пройдены при текущем использовании."""
    if limit_seconds <= 0:
        return []

    percent = used_seconds / limit_seconds * 100
    return [
        threshold
        for threshold in config.NOTIFICATION_THRESHOLDS
        if percent >= threshold
    ]


def collect_pending_notifications(
    target_date: date = None,
    user_id: int = None,
) -> list[dict]:
    """Возвращает новые уведомления и регистрирует их показ.

    Каждое уведомление выдаётся один раз за день и цель.
    """
    moment = target_date or date.today()
    if not config.NOTIFICATIONS_ENABLED:
        return []

    pending = []
    for row in db.get_daily_summary(moment, user_id=user_id):
        limit_seconds = row['limit_seconds']
        used_seconds = row['used_seconds']

        for threshold in thresholds_for(used_seconds, limit_seconds):
            already_registered = db.has_notification_event(
                tracked_app_id=row['tracked_app_id'],
                target_date=moment,
                threshold_percent=threshold,
                user_id=user_id,
            )

            if already_registered:
                continue

            pending.append({
                'tracked_app_id': row['tracked_app_id'],
                'app_identifier': row['app_identifier'],
                'display_name': row['display_name'],
                'threshold_percent': threshold,
                'used_seconds': used_seconds,
                'limit_seconds': limit_seconds,
                'target_date': moment,
                'title': _title(row['display_name'], threshold),
                'message': _message(row['display_name'], threshold, row),
            })
    return pending


def _title(display_name: str, threshold: int) -> str:
    if threshold >= 100:
        return f"Лимит достигнут: {display_name}"
    return f"Приближение к лимиту: {display_name}"


def _message(display_name: str, threshold: int, row: dict) -> str:
    from services.daily_reset import format_duration

    used = format_duration(row['used_seconds'])
    limit = format_duration(row['limit_seconds'])

    if threshold >= 100:
        return (
            f"Вы использовали {used} из {limit}. "
            f"Дальнейшее время приведёт к превышению лимита."
        )
    if threshold >= 90:
        return f"Использовано {used} из {limit} — осталось совсем немного."
    return f"Использовано {used} из {limit} ({threshold}% лимита)."


def format_notification(notification: dict) -> str:
    """Текстовая форма для консоли или лога."""
    return f"{notification['title']}: {notification['message']}"