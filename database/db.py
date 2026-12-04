from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import date

from config import DATABASE_URL
from database.models import Base, TrackedApp, DailyUsage

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def init_db():
    Base.metadata.create_all(bind=engine)

def get_session():
    return SessionLocal()


def sync_daily_usage(app_identifier: str, display_name: str, total_seconds: float, target_date: date, user_id: int = 1):
    if total_seconds <= 0:
        return

    db = get_session()
    try:
        app = db.query(TrackedApp).filter_by(user_id=user_id, app_identifier=app_identifier).first()
        if not app:
            app = TrackedApp(
                user_id=user_id,
                app_identifier=app_identifier,
                display_name=display_name,
                daily_limit_minutes=0,
                is_enabled=True
            )
            db.add(app)
            db.commit()
            db.refresh(app)

        usage = db.query(DailyUsage).filter_by(tracked_app_id=app.id, date=target_date).first()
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
    finally:
        db.close()


def get_daily_usage(target_date: date, user_id: int = 1) -> dict[str, dict]:
    db = get_session()
    try:
        usages = db.query(DailyUsage, TrackedApp).join(TrackedApp).filter(
            TrackedApp.user_id == user_id,
            DailyUsage.date == target_date
        ).all()

        result = {}
        for usage, app in usages:
            result[app.app_identifier] = {
                'process': app.app_identifier.split('::')[0],
                'title': app.display_name,
                'domain': app.display_name,
                'url': app.app_identifier.split('::')[1] if '::' in app.app_identifier else None,
                'is_browser': 'chrome.exe' in app.app_identifier or 'firefox' in app.app_identifier,
                'seconds': float(usage.total_seconds)
            }
        return result
    finally:
        db.close()