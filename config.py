from pathlib import Path

# ===== База данных =====
BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"

DB_PATH = DATABASE_DIR / "timestopper.db"

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

# Локальный профиль: приложение рассчитано на одного пользователя устройства.
LOCAL_USER_ID = 1
LOCAL_USERNAME = "local"

# ===== Трекер =====
# Процессы, которые никогда не учитываются.
IGNORED_PROCESSES = {'explorer.exe'}
POLL_INTERVAL = 1.0

# Бездействие пользователя (секунды): при простое учёт не ведётся.
IDLE_THRESHOLD = 60

# Защита от сна компьютера и скачков системных часов.
# Если между двумя тиками прошло больше этого времени, интервал не начисляется.
MAX_TICK_GAP_SECONDS = 90.0
# Допустимое расхождение монотонного и настенного времени внутри одного тика.
CLOCK_SKEW_TOLERANCE_SECONDS = 5.0

# Как часто накопленное время сбрасывается в базу.
DB_SYNC_INTERVAL = 60.0

# ===== Игровые правила =====
# Значения вынесены в конфигурацию, чтобы их можно было настраивать.
POINTS_LIMIT_MET = 20
POINTS_LIMIT_EXCEEDED = -30
# Баллы не могут уходить в минус.
POINTS_MIN_BALANCE = 0

# Результаты дня.
DAILY_RESULT_MET = "met"
DAILY_RESULT_EXCEEDED = "exceeded"

# ===== Уведомления =====
# Проценты лимита, при достижении которых показывается напоминание.
NOTIFICATION_THRESHOLDS = (75, 90, 100)
NOTIFICATIONS_ENABLED = True