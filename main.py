import time

import config
from services.desktop_tracker import get_active_window
from services.daily_reset import ActiveTimeTracker, format_duration
from database.db import init_db

def main():

    init_db()

    tracker = ActiveTimeTracker()

    try:
        last_print = 0.0
        while True:
            info = get_active_window()
            tracker.tick(info)

            now = time.time()
            if now - last_print >= 5:
                last_print = now
                print("--- таймеры вкладок ---")
                for s in tracker.get_sessions():
                    label = s['domain'] or s['title']
                    print(f"  {format_duration(s['seconds'])}  [{s['process']}] {label}")

            time.sleep(config.POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\nstopped. финальные значения:")
        for k, v in tracker.get_all().items():
            print(f"  {format_duration(v)}  {k}")

if __name__ == '__main__':
    main()