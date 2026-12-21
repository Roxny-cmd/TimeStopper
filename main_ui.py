from database.db import init_db
from ui.main_window import MainWindow


if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()