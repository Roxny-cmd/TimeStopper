"""Статистика: дневная сводка, периоды, история результатов."""

from datetime import date, timedelta

from database import db


def daily_overview(target_date: date = None, user_id: int = None) -> dict:
    """Сводка за день: цели, прогресс, баллы, уведомления-кандидаты."""
    moment = target_date or date.today()
    summary = db.get_daily_summary(moment, user_id=user_id)
    results = db.get_daily_results(moment, user_id=user_id)

    return {
        'date': moment,
        'apps': summary,
        'results': results,
        'balance': db.get_balance(user_id=user_id),
        'total_used_seconds': sum(row['used_seconds'] for row in summary),
    }


def week_overview(end_date: date = None, user_id: int = None) -> dict:
    """Статистика за последние семь дней включая указанный день."""
    last_day = end_date or date.today()
    first_day = last_day - timedelta(days=6)

    return {
        'start_date': first_day,
        'end_date': last_day,
        'daily_totals': db.get_period_totals(first_day, last_day, user_id=user_id),
        'app_totals': db.get_app_totals(first_day, last_day, user_id=user_id),
        'results': db.get_daily_result_summary(first_day, last_day, user_id=user_id),
    }


def period_overview(
    start_date: date,
    end_date: date,
    user_id: int = None,
) -> dict:
    """Статистика за произвольный период включительно."""
    if start_date > end_date:
        raise ValueError("Начало периода не может быть позже конца.")

    return {
        'start_date': start_date,
        'end_date': end_date,
        'daily_totals': db.get_period_totals(start_date, end_date, user_id=user_id),
        'app_totals': db.get_app_totals(start_date, end_date, user_id=user_id),
        'results': db.get_daily_result_summary(start_date, end_date, user_id=user_id),
    }


def day_sessions(target_date: date = None, user_id: int = None) -> list[dict]:
    """Сеансы использования за день."""
    return db.get_usage_sessions(target_date or date.today(), user_id=user_id)


def totals_by_days(days: int = 7, user_id: int = None) -> list[dict]:
    """Суммарное время по дням за последние ``days`` дней."""
    if days <= 0:
        raise ValueError("Количество дней должно быть положительным.")

    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    return db.get_period_totals(start_date, end_date, user_id=user_id)