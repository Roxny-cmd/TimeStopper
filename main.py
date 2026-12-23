"""TimeQuest (Desktop, Windows): консольная точка входа трекера.

Запуск без интерфейса нужен как технический прототип и для проверки
бэкенда: учёт времени, лимитов, результатов дня, баллов и уведомлений.
"""

import sys
import time
from datetime import date

import config
from database import db
from services import day_results, notifications, points, rewards, statistics
from services.daily_reset import ActiveTimeTracker, format_duration
from services.desktop_tracker import get_active_window
from ui.main_window import MainWindow


STATUS_INTERVAL = 5.0
NOTIFICATION_INTERVAL = 30.0


def bootstrap():
    """Готовит базу и обрабатывает завершённые дни до начала учёта."""
    db.init_db()
    db.ensure_local_user()
    rewards.ensure_default_rewards()
    return day_results.process_pending_days()


def print_startup_report(pending: dict):
    balance = points.get_balance()

    if pending['finalized']:
        print(f"[TimeQuest] Рассчитано дней: {len(pending['finalized'])}")
    if pending['granted']:
        awarded = sum(item['delta'] for item in pending['granted'])
        print(f"[TimeQuest] Начислено баллов за завершённые дни: {awarded:+d}")

    print(f"[TimeQuest] Баланс баллов: {balance}")
    print(f"[TimeQuest] Активных целей: {len(db.get_tracked_apps(only_active=True))}")


def print_status(tracker: ActiveTimeTracker):
    today = date.today()
    summary = db.get_daily_summary(today)

    print("--- цели на сегодня ---")
    if not summary:
        print("  Нет настроенных целей. Добавьте приложение и лимит.")
    for row in summary:
        marker = "!" if row['exceeded'] else " "
        print(
            f" {marker}{format_duration(row['used_seconds'])} / "
            f"{format_duration(row['limit_seconds'])} "
            f"({row['percent']:.0f}%)  [{row['app_identifier']}] {row['display_name']}"
        )

    active = tracker.get_sessions()
    if active:
        print("--- текущее накопление ---")
        for session in active:
            label = session.get('title') or session['key']
            print(f"  {format_duration(session['seconds'])}  [{session['process']}] {label}")

    print(f"Баланс: {points.get_balance()}")


def handle_notification(notification: dict):
    print(f"\n[Уведомление] {notifications.format_notification(notification)}\n")


def emit_notifications():
    """Выводит только новые уведомления (повторы исключены в БД)."""
    for item in notifications.collect_pending_notifications():
        handle_notification(item)


def run():
    pending = bootstrap()
    print_startup_report(pending)

    tracker = ActiveTimeTracker(on_notification=handle_notification)
    last_status = 0.0
    last_notification_check = time.monotonic()

    try:
        while True:
            info = get_active_window()
            tracker.tick(info)

            now = time.time()
            if now - last_status >= STATUS_INTERVAL:
                last_status = now
                print_status(tracker)

            monotonic_now = time.monotonic()
            if monotonic_now - last_notification_check >= NOTIFICATION_INTERVAL:
                last_notification_check = monotonic_now
                emit_notifications()

            time.sleep(config.POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\nОстановка...")
    finally:
        tracker.stop()
        tracker.force_save()
        print("Финальные значения сохранены в базу данных.")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--init-db" in argv:
        bootstrap()
        print("База данных инициализирована.")
        return 0

    if "--finalize-day" in argv:
        bootstrap()
        report = day_results.finalize_yesterday()
        print(f"Результатов создано: {len(report['finalized'])}")
        print(f"Операций по баллам: {len(report['granted'])}")
        return 0

    if "--stats" in argv:
        bootstrap()
        week = statistics.week_overview()
        for row in week['daily_totals']:
            print(f"{row['date']}: {format_duration(row['total_seconds'])}")
        print(f"Баланс: {points.get_balance()}")
        return 0

    if "--app" in argv:
        bootstrap()

        app = MainWindow()
        app.mainloop()
        return 0

    run()

    return 0


if __name__ == '__main__':
    raise SystemExit(main())