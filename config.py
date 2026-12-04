from pathlib import Path

# для db
BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"

DB_PATH = DATABASE_DIR / "timestopper.db"

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

# для скрипта трекера
BROWSER_PROCESSES = ['chrome.exe', 'msedge.exe','MicrosoftEdge.exe','browser.exe','firefox.exe',
                        'opera.exe','brave.exe','vivaldi.exe','tor.exe','iexplore.exe','safari.exe']
IGNORED_PROCESSES = {'explorer.exe'}
POLL_INTERVAL = 1.0
REGULAR_FOR_URL = r'^(https?://)?([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(/.*)?$|^localhost(:\d+)?(/.*)?$'

# для daily_reset
IDLE_THRESHOLD    = 60   # секунд без ввода → считаем пользователя неактивным