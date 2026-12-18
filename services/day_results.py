"""Расчёт результата дня.

По завершении дня для каждой цели сравнивается фактическое время с
дневным лимитом. Результат создаётся один раз: уникальность
«пользователь + приложение + дата» защищает от повторной выдачи баллов.

День считается проверяемым только при наличии отметки о работе трекера
(``tracking_days``): если данные не наблюдались, баллы не начисляются.
"""

from datetime import date, timedelta

import config
from database import db
from services import points


def evaluate_app(used_seconds: float, limit_minutes: int) -> str:
    """Результат для одной цели: соблюдён или превышен."""
    if limit_minutes <= 0:
        raise ValueError("Лимит должен быть положительным.")
    return (
        config.DAILY_RESULT_MET
        if used_seconds <= limit_minutes * 60
        else config.DAILY_RESULT_EXCEEDED
    )


def finalize_day(target_date: date, user_id: int = None) -> list[dict]:
    """Фиксирует результаты дня для всех настроенных целей.

    Возвращает список созданных результатов. Повторный вызов для той же
    даты не создаёт дубликатов.
    """
    if not db.is_day_covered(target_date, user_id=user_id):
        return []

    apps = db.get_tracked_apps(user_id=user_id, only_active=True)
    usage_rows = {
        row['tracked_app_id']: row['total_seconds']
        for row in db.get_day_usage_rows(target_date, user_id=user_id)
    }

    created = []
    for app in apps:
        used_seconds = usage_rows.get(app['id'], 0)
        result = evaluate_app(used_seconds, app['daily_limit_minutes'])
        payload, was_created = db.create_daily_result(
            tracked_app_id=app['id'],
            target_date=target_date,
            result=result,
            user_id=user_id,
        )
        if was_created:
            created.append({
                **payload,
                'app_identifier': app['app_identifier'],
                'display_name': app['display_name'],
                'used_seconds': used_seconds,
                'limit_minutes': app['daily_limit_minutes'],
            })
    return created


def process_pending_days(today: date = None, user_id: int = None) -> dict:
    """Обрабатывает все завершённые дни, которые ещё не рассчитаны.

    Вызывается при запуске приложения: если оно не работало в полночь,
    расчёт всё равно произойдёт при следующем старте.
    """
    current = today or date.today()
    covered = db.get_covered_dates_before(current, user_id=user_id)

    created_results = []
    for covered_date in sorted(covered):
        created_results.extend(finalize_day(covered_date, user_id=user_id))

    granted = points.process_unprocessed_results(user_id=user_id)
    return {
        'finalized': created_results,
        'granted': granted,
    }


def finalize_yesterday(user_id: int = None) -> dict:
    """Фиксирует и оплачивает вчерашний день."""
    yesterday = date.today() - timedelta(days=1)
    created = finalize_day(yesterday, user_id=user_id)
    granted = points.process_unprocessed_results(user_id=user_id)
    return {'finalized': created, 'granted': granted}