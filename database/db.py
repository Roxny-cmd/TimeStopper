
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

import config
from config import DATABASE_URL
from database.models import (
    Base,
    DailyResult,
    DailyUsage,
    NotificationEvent,
    PointTransaction,
    Reward,
    TrackedApp,
    TrackingDay,
    UsageSession,
    User,
    UserReward,
)


class InsufficientPointsError(ValueError):
    """Недостаточно баллов для покупки награды."""


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def normalize_app_identifier(app_identifier: str) -> str:
    return app_identifier.strip().casefold()


def init_db() -> None:
    """Создаёт таблицы и применяет миграции."""
    Base.metadata.create_all(bind=engine)

    from database.migrations import run_migrations

    run_migrations(
        engine,
        user_id=config.LOCAL_USER_ID,
        username=config.LOCAL_USERNAME,
    )
    ensure_local_user()


def get_session():
    return SessionLocal()


# ---------------------------------------------------------------------------
# Пользователь
# ---------------------------------------------------------------------------

def ensure_local_user(user_id: int = None) -> int:
    """Создаёт локальный профиль, если его ещё нет.

    Для MVP регистрация не нужна: приложение рассчитано на одного
    пользователя устройства.
    """
    target_id = config.LOCAL_USER_ID if user_id is None else user_id

    db = get_session()
    try:
        user = db.query(User).filter(User.id == target_id).first()
        if user is not None:
            return user.id

        user = User(id=target_id, username=config.LOCAL_USERNAME, password_hash="")
        db.add(user)
        db.commit()
        return user.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_user(user_id: int = None) -> Optional[dict]:
    target_id = config.LOCAL_USER_ID if user_id is None else user_id

    db = get_session()
    try:
        user = db.query(User).filter(User.id == target_id).first()
        if user is None:
            return None
        return {
            'id': user.id,
            'username': user.username,
            'created_at': user.created_at,
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Отслеживаемые приложения
# ---------------------------------------------------------------------------

def _owner(user_id: Optional[int]) -> int:
    return config.LOCAL_USER_ID if user_id is None else user_id


def configure_tracked_app(
    app_identifier: str,
    display_name: str,
    daily_limit_minutes: int,
    user_id: int = None,
    is_enabled: bool = True,
) -> int:
    """Создаёт или обновляет отслеживаемое приложение.

    Приложение попадает в учёт только после явной настройки:
    у него должен быть положительный дневной лимит.
    """
    identifier = normalize_app_identifier(app_identifier)
    if not identifier:
        raise ValueError("Идентификатор приложения не может быть пустым.")
    if (
        isinstance(daily_limit_minutes, bool)
        or not isinstance(daily_limit_minutes, int)
        or daily_limit_minutes <= 0
    ):
        raise ValueError("Дневной лимит должен быть положительным целым числом минут.")
    if not isinstance(display_name, str) or not display_name.strip():
        raise ValueError("Название приложения не может быть пустым.")
    if not isinstance(is_enabled, bool):
        raise ValueError("Признак включения должен быть логическим значением.")

    owner_id = _owner(user_id)
    db = get_session()
    try:
        app = db.query(TrackedApp).filter_by(
            user_id=owner_id,
            app_identifier=identifier,
        ).first()
        if app is None:
            app = TrackedApp(
                user_id=owner_id,
                app_identifier=identifier,
                display_name=display_name.strip(),
                daily_limit_minutes=daily_limit_minutes,
                is_enabled=is_enabled,
            )
            db.add(app)
        else:
            app.display_name = display_name.strip()
            app.daily_limit_minutes = daily_limit_minutes
            app.is_enabled = is_enabled

        db.commit()
        db.refresh(app)
        return app.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def set_tracked_app_enabled(
    app_identifier: str,
    is_enabled: bool,
    user_id: int = None,
) -> bool:
    if not isinstance(is_enabled, bool):
        raise ValueError("Признак включения должен быть логическим значением.")

    identifier = normalize_app_identifier(app_identifier)
    db = get_session()
    try:
        app = db.query(TrackedApp).filter_by(
            user_id=_owner(user_id),
            app_identifier=identifier,
        ).first()
        if app is None:
            return False
        if is_enabled and app.daily_limit_minutes <= 0:
            raise ValueError("Нельзя включить приложение без положительного дневного лимита.")

        app.is_enabled = is_enabled
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_tracked_apps(user_id: int = None, only_active: bool = False) -> list[dict]:
    db = get_session()
    try:
        query = db.query(TrackedApp).filter(TrackedApp.user_id == _owner(user_id))
        if only_active:
            query = query.filter(
                TrackedApp.is_enabled.is_(True),
                TrackedApp.daily_limit_minutes > 0,
            )

        apps = query.order_by(TrackedApp.id).all()
        return [
            {
                'id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'daily_limit_minutes': app.daily_limit_minutes,
                'is_enabled': bool(app.is_enabled),
            }
            for app in apps
        ]
    finally:
        db.close()


def get_tracked_app(app_identifier: str, user_id: int = None) -> Optional[dict]:
    for app in get_tracked_apps(user_id=user_id):
        if app['app_identifier'] == normalize_app_identifier(app_identifier):
            return app
    return None


def get_active_tracked_app_identifiers(user_id: int = None) -> set[str]:
    return {
        normalize_app_identifier(app['app_identifier'])
        for app in get_tracked_apps(user_id=user_id, only_active=True)
    }


def delete_tracked_app(app_identifier: str, user_id: int = None) -> bool:
    """Удаляет программу и связанные с ней записи из базы данных."""

    identifier = normalize_app_identifier(app_identifier)

    db = get_session()
    try:
        app = db.query(TrackedApp).filter_by(
            user_id=_owner(user_id),
            app_identifier=identifier,
        ).first()

        if app is None:
            return False

        db.query(DailyUsage).filter_by(
            tracked_app_id=app.id
        ).delete(synchronize_session=False)

        db.query(UsageSession).filter_by(
            tracked_app_id=app.id
        ).delete(synchronize_session=False)

        db.query(DailyResult).filter_by(
            user_id=_owner(user_id),
            tracked_app_id=app.id
        ).delete(synchronize_session=False)

        db.query(NotificationEvent).filter_by(
            user_id=_owner(user_id),
            tracked_app_id=app.id
        ).delete(synchronize_session=False)

        db.delete(app)

        db.commit()
        return True

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ---------------------------------------------------------------------------
# Использование времени
# ---------------------------------------------------------------------------

def sync_daily_usage(
    app_identifier: str,
    display_name: str,
    total_seconds: float,
    target_date: date,
    user_id: int = None,
    require_enabled: bool = True,
):
    """Сохраняет накопленное за день время приложения.

    Возвращает ``True``, если время записано. Неизвестные, ненастроенные
    и отключённые приложения не создаются и не включаются.
    """
    if total_seconds <= 0:
        return False

    db = get_session()
    try:
        app = db.query(TrackedApp).filter_by(
            user_id=_owner(user_id),
            app_identifier=normalize_app_identifier(app_identifier),
        ).first()
        if app is None or app.daily_limit_minutes <= 0:
            return False
        if require_enabled and not app.is_enabled:
            return False

        usage = db.query(DailyUsage).filter_by(
            tracked_app_id=app.id,
            date=target_date,
        ).first()
        if usage:
            usage.total_seconds = int(total_seconds)
        else:
            usage = DailyUsage(
                tracked_app_id=app.id,
                date=target_date,
                total_seconds=int(total_seconds)
            )
            db.add(usage)

        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_daily_usage(
    target_date: date,
    user_id: int = None,
    only_configured: bool = False,
) -> dict[str, dict]:
    db = get_session()
    try:
        query = db.query(DailyUsage, TrackedApp).join(TrackedApp).filter(
            TrackedApp.user_id == _owner(user_id),
            DailyUsage.date == target_date
        )
        if only_configured:
            query = query.filter(
                TrackedApp.is_enabled.is_(True),
                TrackedApp.daily_limit_minutes > 0,
            )
        usages = query.all()

        result = {}
        for usage, app in usages:
            result[app.app_identifier] = {
                'process': app.app_identifier.split('::', 1)[0],
                'title': app.display_name,
                'seconds': float(usage.total_seconds)
            }
        return result
    finally:
        db.close()


def get_day_usage_rows(target_date: date, user_id: int = None) -> list[dict]:
    """Использование за день вместе с настройками приложения."""
    db = get_session()
    try:
        rows = db.query(DailyUsage, TrackedApp).join(TrackedApp).filter(
            TrackedApp.user_id == _owner(user_id),
            DailyUsage.date == target_date,
        ).order_by(TrackedApp.id).all()

        return [
            {
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'daily_limit_minutes': app.daily_limit_minutes,
                'is_enabled': bool(app.is_enabled),
                'total_seconds': float(usage.total_seconds),
            }
            for usage, app in rows
        ]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Сеансы использования
# ---------------------------------------------------------------------------

def start_usage_session(tracked_app_id: int, started_at: datetime) -> int:
    db = get_session()
    try:
        session = UsageSession(
            tracked_app_id=tracked_app_id,
            started_at=started_at,
            duration_seconds=0,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def close_usage_session(
    session_id: int,
    ended_at: datetime,
    duration_seconds: float,
) -> bool:
    db = get_session()
    try:
        session = db.query(UsageSession).filter(UsageSession.id == session_id).first()
        if session is None:
            return False

        session.ended_at = ended_at
        session.duration_seconds = max(0, int(duration_seconds))
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_usage_sessions(
    target_date: date,
    user_id: int = None,
) -> list[dict]:
    db = get_session()
    try:
        start = datetime.combine(target_date, datetime.min.time())
        rows = (
            db.query(UsageSession, TrackedApp)
            .join(TrackedApp)
            .filter(
                TrackedApp.user_id == _owner(user_id),
                UsageSession.started_at >= start,
                UsageSession.started_at < start + timedelta(days=1),
            )
            .order_by(UsageSession.started_at)
            .all()
        )
        return [
            {
                'id': session.id,
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'started_at': session.started_at,
                'ended_at': session.ended_at,
                'duration_seconds': session.duration_seconds,
            }
            for session, app in rows
        ]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Покрытие дня
# ---------------------------------------------------------------------------

def start_tracking_day(target_date: date, user_id: int = None) -> None:
    """Отмечает, что трекер работал в этот день."""
    now = datetime.now()

    db = get_session()
    try:
        day = db.query(TrackingDay).filter_by(
            user_id=_owner(user_id),
            date=target_date,
        ).first()
        if day is None:
            db.add(TrackingDay(
                user_id=_owner(user_id),
                date=target_date,
                started_at=now,
                last_seen_at=now,
            ))
        else:
            day.last_seen_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def is_day_covered(target_date: date, user_id: int = None) -> bool:
    """Проверяет, что за день есть надёжные данные трекера."""
    db = get_session()
    try:
        return db.query(TrackingDay).filter_by(
            user_id=_owner(user_id),
            date=target_date,
        ).first() is not None
    finally:
        db.close()


def get_covered_dates_before(
    boundary: date,
    user_id: int = None,
    limit: int = 30,
) -> list[date]:
    """Дни до указанной даты, по которым трекер работал."""
    db = get_session()
    try:
        rows = (
            db.query(TrackingDay.date)
            .filter(
                TrackingDay.user_id == _owner(user_id),
                TrackingDay.date < boundary,
            )
            .order_by(TrackingDay.date.desc())
            .limit(limit)
            .all()
        )
        return [row[0] for row in rows]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Результаты дня
# ---------------------------------------------------------------------------

def get_daily_results(target_date: date, user_id: int = None) -> list[dict]:
    db = get_session()
    try:
        rows = db.query(DailyResult, TrackedApp).join(TrackedApp).filter(
            DailyResult.user_id == _owner(user_id),
            DailyResult.date == target_date,
        ).all()

        return [
            {
                'id': result.id,
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'date': result.date,
                'result': result.result,
                'processed': bool(result.processed),
            }
            for result, app in rows
        ]
    finally:
        db.close()


def create_daily_result(
    tracked_app_id: int,
    target_date: date,
    result: str,
    user_id: int = None,
) -> tuple[Optional[dict], bool]:
    """Создаёт результат дня, если его ещё нет.

    Возвращает ``(запись, создана_ли)``. Уникальность по пользователю,
    приложению и дате не даёт повторно начислить баллы.
    """
    owner_id = _owner(user_id)

    db = get_session()
    try:
        existing = db.query(DailyResult).filter_by(
            user_id=owner_id,
            tracked_app_id=tracked_app_id,
            date=target_date,
        ).first()
        if existing is not None:
            return {
                'id': existing.id,
                'tracked_app_id': existing.tracked_app_id,
                'date': existing.date,
                'result': existing.result,
                'processed': bool(existing.processed),
            }, False

        row = DailyResult(
            user_id=owner_id,
            tracked_app_id=tracked_app_id,
            date=target_date,
            result=result,
            processed=False,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {
            'id': row.id,
            'tracked_app_id': row.tracked_app_id,
            'date': row.date,
            'result': row.result,
            'processed': bool(row.processed),
        }, True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_unprocessed_daily_results(user_id: int = None, limit: int = 100) -> list[dict]:
    db = get_session()
    try:
        rows = (
            db.query(DailyResult, TrackedApp)
            .join(TrackedApp)
            .filter(
                DailyResult.user_id == _owner(user_id),
                DailyResult.processed.is_(False),
            )
            .order_by(DailyResult.date, DailyResult.id)
            .limit(limit)
            .all()
        )

        return [
            {
                'id': result.id,
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'date': result.date,
                'result': result.result,
                'processed': False,
            }
            for result, app in rows
        ]
    finally:
        db.close()


def mark_daily_result_processed(result_id: int) -> bool:
    db = get_session()
    try:
        row = db.query(DailyResult).filter(DailyResult.id == result_id).first()
        if row is None:
            return False
        row.processed = True
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Баллы
# ---------------------------------------------------------------------------

def get_balance(user_id: int = None) -> int:
    db = get_session()
    try:
        total = db.query(func.coalesce(func.sum(PointTransaction.amount), 0)).filter(
            PointTransaction.user_id == _owner(user_id)
        ).scalar()
        return int(total or 0)
    finally:
        db.close()


def change_points(
    amount: int,
    reason: str,
    date_key: str,
    user_id: int = None,
    allow_negative: bool = False,
) -> int:
    """Изменяет баланс и записывает операцию в историю.

    По умолчанию баланс не опускается ниже ``config.POINTS_MIN_BALANCE``,
    поэтому фактически списанная сумма может быть меньше запрошенной.
    Возвращает фактическое изменение баланса.
    """
    if not isinstance(amount, int) or isinstance(amount, bool):
        raise ValueError("Количество баллов должно быть целым числом.")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Причина изменения баллов не может быть пустой.")
    if not isinstance(date_key, str) or not date_key:
        raise ValueError("Ключ даты не может быть пустым.")

    owner_id = _owner(user_id)
    db = get_session()
    try:
        balance = int(
            db.query(func.coalesce(func.sum(PointTransaction.amount), 0))
            .filter(PointTransaction.user_id == owner_id)
            .scalar()
            or 0
        )

        target = balance + amount
        if not allow_negative:
            target = max(target, config.POINTS_MIN_BALANCE)

        delta = target - balance
        if delta == 0:
            return 0

        db.add(PointTransaction(
            user_id=owner_id,
            amount=delta,
            reason=reason.strip(),
            date_key=date_key,
        ))
        db.commit()
        return delta
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_point_transactions(user_id: int = None, limit: int = 100) -> list[dict]:
    db = get_session()
    try:
        rows = (
            db.query(PointTransaction)
            .filter(PointTransaction.user_id == _owner(user_id))
            .order_by(PointTransaction.created_at.desc(), PointTransaction.id.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                'id': row.id,
                'amount': row.amount,
                'reason': row.reason,
                'created_at': row.created_at,
                'date_key': row.date_key,
            }
            for row in rows
        ]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Награды
# ---------------------------------------------------------------------------

def create_reward(name: str, description: str, price: int) -> int:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Название награды не может быть пустым.")
    if isinstance(price, bool) or not isinstance(price, int) or price <= 0:
        raise ValueError("Стоимость награды должна быть положительным целым числом.")

    db = get_session()
    try:
        reward = Reward(
            name=name.strip(),
            description=(description or "").strip(),
            price=price,
        )
        db.add(reward)
        db.commit()
        db.refresh(reward)
        return reward.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def list_rewards() -> list[dict]:
    db = get_session()
    try:
        rows = db.query(Reward).order_by(Reward.price, Reward.id).all()
        return [
            {
                'id': row.id,
                'name': row.name,
                'description': row.description,
                'price': row.price,
            }
            for row in rows
        ]
    finally:
        db.close()


def purchase_reward(
    reward_id: int,
    user_id: int = None,
    purchased_at: datetime = None,
) -> dict:
    """Покупает награду, списывая баллы одной транзакцией."""
    owner_id = _owner(user_id)
    moment = purchased_at or datetime.now()

    db = get_session()
    try:
        reward = db.query(Reward).filter(Reward.id == reward_id).first()
        if reward is None:
            raise ValueError("Награда не найдена.")

        balance = int(
            db.query(func.coalesce(func.sum(PointTransaction.amount), 0))
            .filter(PointTransaction.user_id == owner_id)
            .scalar()
            or 0
        )
        if balance < reward.price:
            raise InsufficientPointsError(
                f"Недостаточно баллов: нужно {reward.price}, доступно {balance}."
            )

        db.add(PointTransaction(
            user_id=owner_id,
            amount=-reward.price,
            reason=f"Покупка награды: {reward.name}",
            created_at=moment,
            date_key=moment.date().isoformat(),
        ))
        purchase = UserReward(
            user_id=owner_id,
            reward_id=reward.id,
            purchased_at=moment,
            points_spent=reward.price,
        )
        db.add(purchase)
        db.commit()
        db.refresh(purchase)

        return {
            'id': purchase.id,
            'reward_id': reward.id,
            'name': reward.name,
            'points_spent': reward.price,
            'purchased_at': purchase.purchased_at,
            'balance': balance - reward.price,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_purchased_rewards(user_id: int = None) -> list[dict]:
    db = get_session()
    try:
        rows = (
            db.query(UserReward, Reward)
            .join(Reward)
            .filter(UserReward.user_id == _owner(user_id))
            .order_by(UserReward.purchased_at.desc(), UserReward.id.desc())
            .all()
        )
        return [
            {
                'id': purchase.id,
                'reward_id': reward.id,
                'name': reward.name,
                'description': reward.description,
                'points_spent': purchase.points_spent,
                'purchased_at': purchase.purchased_at,
            }
            for purchase, reward in rows
        ]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Уведомления
# ---------------------------------------------------------------------------

def record_notification_event(
    tracked_app_id: int,
    target_date: date,
    threshold_percent: int,
    user_id: int = None,
) -> bool:
    """Регистрирует показ уведомления. ``True`` — если он новый."""
    owner_id = _owner(user_id)

    db = get_session()
    try:
        exists = db.query(NotificationEvent).filter_by(
            user_id=owner_id,
            tracked_app_id=tracked_app_id,
            date=target_date,
            threshold_percent=threshold_percent,
        ).first()
        if exists is not None:
            return False

        db.add(NotificationEvent(
            user_id=owner_id,
            tracked_app_id=tracked_app_id,
            date=target_date,
            threshold_percent=threshold_percent,
        ))
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def has_notification_event(
    tracked_app_id: int,
    target_date: date,
    threshold_percent: int,
    user_id: int = None,
) -> bool:
    """Проверяет, зарегистрировано ли уже уведомление."""
    owner_id = _owner(user_id)

    session = get_session()
    try:
        exists = session.query(NotificationEvent).filter_by(
            user_id=owner_id,
            tracked_app_id=tracked_app_id,
            date=target_date,
            threshold_percent=threshold_percent,
        ).first()

        return exists is not None
    finally:
        session.close()

# ---------------------------------------------------------------------------
# Статистика
# ---------------------------------------------------------------------------

def get_daily_summary(target_date: date, user_id: int = None) -> list[dict]:
    """Сводка за день: использовано, лимит, остаток, процент."""
    db = get_session()
    try:
        apps = db.query(TrackedApp).filter(
            TrackedApp.user_id == _owner(user_id),
            TrackedApp.is_enabled.is_(True),
            TrackedApp.daily_limit_minutes > 0,
        ).order_by(TrackedApp.id).all()

        usages = {
            usage.tracked_app_id: int(usage.total_seconds)
            for usage in db.query(DailyUsage).filter(DailyUsage.date == target_date).all()
        }

        summary = []
        for app in apps:
            limit_seconds = app.daily_limit_minutes * 60
            used_seconds = usages.get(app.id, 0)
            summary.append({
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'used_seconds': used_seconds,
                'limit_seconds': limit_seconds,
                'limit_minutes': app.daily_limit_minutes,
                'remaining_seconds': max(0, limit_seconds - used_seconds),
                'percent': round(used_seconds / limit_seconds * 100, 1) if limit_seconds else 0.0,
                'exceeded': used_seconds > limit_seconds,
            })
        return summary
    finally:
        db.close()


def get_period_totals(
    start_date: date,
    end_date: date,
    user_id: int = None,
) -> list[dict]:
    """Суммарное время по дням за период включительно."""
    db = get_session()
    try:
        rows = (
            db.query(DailyUsage.date, func.sum(DailyUsage.total_seconds))
            .join(TrackedApp)
            .filter(
                TrackedApp.user_id == _owner(user_id),
                DailyUsage.date >= start_date,
                DailyUsage.date <= end_date,
            )
            .group_by(DailyUsage.date)
            .all()
        )
        totals = {row[0]: int(row[1] or 0) for row in rows}

        result = []
        current = start_date
        while current <= end_date:
            result.append({
                'date': current,
                'total_seconds': totals.get(current, 0),
            })
            current += timedelta(days=1)
        return result
    finally:
        db.close()


def get_app_totals(
    start_date: date,
    end_date: date,
    user_id: int = None,
) -> list[dict]:
    """Суммарное время по приложениям за период."""
    db = get_session()
    try:
        rows = (
            db.query(
                TrackedApp.app_identifier,
                TrackedApp.display_name,
                func.sum(DailyUsage.total_seconds),
            )
            .join(DailyUsage)
            .filter(
                TrackedApp.user_id == _owner(user_id),
                DailyUsage.date >= start_date,
                DailyUsage.date <= end_date,
            )
            .group_by(
                TrackedApp.id,
                TrackedApp.app_identifier,
                TrackedApp.display_name,
            )
            .order_by(func.sum(DailyUsage.total_seconds).desc())
            .all()
        )
        return [
            {
                'app_identifier': row[0],
                'display_name': row[1],
                'total_seconds': int(row[2] or 0),
            }
            for row in rows
        ]
    finally:
        db.close()


def get_daily_result_summary(
    start_date: date,
    end_date: date,
    user_id: int = None,
) -> list[dict]:
    """Результаты дней за период."""
    db = get_session()
    try:
        rows = (
            db.query(DailyResult, TrackedApp)
            .join(TrackedApp)
            .filter(
                DailyResult.user_id == _owner(user_id),
                DailyResult.date >= start_date,
                DailyResult.date <= end_date,
            )
            .order_by(DailyResult.date.desc(), DailyResult.id)
            .all()
        )
        return [
            {
                'date': result.date,
                'tracked_app_id': app.id,
                'app_identifier': app.app_identifier,
                'display_name': app.display_name,
                'result': result.result,
                'processed': bool(result.processed),
            }
            for result, app in rows
        ]
    finally:
        db.close()