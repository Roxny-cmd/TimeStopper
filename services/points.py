"""Игровая система баллов.

Правила (см. ТЗ):
* лимит соблюдён  -> начисление ``config.POINTS_LIMIT_MET``;
* лимит превышен  -> списание ``config.POINTS_LIMIT_EXCEEDED``.

Начисление выполняется не более одного раза за день и цель: за это
отвечают уникальный результат дня и отметка ``processed``.
"""

from datetime import date

import config
from database import db


def explain_result(result: str, display_name: str) -> str:
    """Человекочитаемая причина операции."""
    if result == config.DAILY_RESULT_MET:
        return f"Лимит соблюдён: {display_name}"
    return f"Лимит превышен: {display_name}"


def points_for_result(result: str) -> int:
    """Сколько баллов начисляется или списывается за результат дня."""
    if result == config.DAILY_RESULT_MET:
        return config.POINTS_LIMIT_MET
    if result == config.DAILY_RESULT_EXCEEDED:
        return config.POINTS_LIMIT_EXCEEDED
    raise ValueError(f"Неизвестный результат дня: {result!r}")


def get_balance(user_id: int = None) -> int:
    return db.get_balance(user_id=user_id)


def grant_for_result(
    daily_result: dict,
    user_id: int = None,
) -> int:
    """Начисляет или списывает баллы за результат дня ровно один раз.

    Возвращает фактическое изменение баланса (0, если результат уже
    обработан). Отметка ``processed`` ставится только после успешной
    записи транзакции, поэтому сбой не приведёт к двойному начислению.
    """
    if daily_result.get('processed'):
        return 0

    amount = points_for_result(daily_result['result'])
    reason = explain_result(
        daily_result['result'],
        daily_result.get('display_name') or daily_result.get('app_identifier', ''),
    )

    result_date = daily_result['date']
    if isinstance(result_date, str):
        result_date = date.fromisoformat(result_date)

    delta = db.change_points(
        amount=amount,
        reason=reason,
        date_key=result_date.isoformat(),
        user_id=user_id,
    )

    db.mark_daily_result_processed(daily_result['id'])
    return delta


def process_unprocessed_results(user_id: int = None) -> list[dict]:
    """Доначисляет баллы за все необработанные результаты дней."""
    granted = []
    for result in db.get_unprocessed_daily_results(user_id=user_id):
        delta = grant_for_result(result, user_id=user_id)
        granted.append({
            'result_id': result['id'],
            'app_identifier': result.get('app_identifier'),
            'date': result['date'],
            'result': result['result'],
            'delta': delta,
        })
    return granted


def get_transactions(user_id: int = None, limit: int = 100) -> list[dict]:
    return db.get_point_transactions(user_id=user_id, limit=limit)