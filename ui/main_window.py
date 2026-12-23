import customtkinter as ctk

from database import db
from services.sessions import save_session, load_session, clear_session
from database.db import get_user
from services.daily_reset import ActiveTimeTracker
from services.desktop_tracker import get_active_window
from services.notifications import format_notification
import config

from ui.dashboard import Dashboard
from ui.settings_view import SettingsView
from ui.tracking_view import TrackingView
from ui.statistic_view import StatisticsView

class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.tracker = None
        self.tracker_after_id = None
        self.is_closing = False

        self.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

        self.title("TimeQuest")
        self.geometry("1450x900")
        self.minsize(1150, 750)

        self.current_theme = "dark"
        self.avatar_path = "static/images/avatar_default.jfif"

        self.dark_colors = {
            "background": "#101027",
            "sidebar": "#191936",
            "panel": "#25254D",
            "panel_light": "#303064",
            "blue": "#4169F5",
            "blue_hover": "#557BFF",
            "purple": "#7655DB",
            "white": "#F5F3FF",
            "muted": "#B5B5DD",
        }

        self.light_colors = {
            "background": "#F2F1FA",
            "sidebar": "#E2E0F2",
            "panel": "#FFFFFF",
            "panel_light": "#EAE8F8",
            "blue": "#4169F5",
            "blue_hover": "#557BFF",
            "purple": "#7655DB",
            "white": "#25254D",
            "muted": "#777795",
        }

        self.colors = self.dark_colors.copy()


        ctk.set_appearance_mode("dark")

        self.current_user_id = None
        self.sidebar = None
        self.nav_buttons = {}

        self.configure(fg_color=self.colors["background"])

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(0, weight=1)

        self.content = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        self.content.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(18, 10),
            pady=15
        )

        saved_user_id = load_session()

        if saved_user_id is not None and get_user(saved_user_id) is not None:
            self.open_dashboard(saved_user_id)
        else:
            clear_session()
            self.show_auth("login")

    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self,
            width=225,
            fg_color=self.colors["sidebar"],
            corner_radius=0
        )
        self.sidebar.grid(
            row=0,
            column=1,
            sticky="ns",
            padx=(5, 15),
            pady=15
        )
        self.sidebar.grid_propagate(False)

        logo = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        logo.pack(fill="x", padx=16, pady=(25, 35))

        ctk.CTkLabel(
            logo,
            text="TimeQuest",
            font=("Consolas", 21, "bold"),
            text_color=self.colors["white"]
        ).pack(side="bottom")

        self.nav_buttons = {}

        pages = [
            "Главная",
            "Отслеживание",
            "Награды",
            "Статистика",
            "Настройки",
        ]

        for page in pages:
            button = ctk.CTkButton(
                self.sidebar,
                text=page,
                height=58,
                corner_radius=0,
                font=("Consolas", 14, "bold"),
                fg_color="transparent",
                hover_color=(
                    "#34345F" if self.current_theme == "dark"
                    else "#D2CFF0"
                ),
                text_color=self.colors["white"],
                command=lambda p=page: self.show_page(p)
            )
            button.pack(fill="x", padx=13, pady=(0, 15))
            self.nav_buttons[page] = button

        footer = ctk.CTkFrame(
            self.sidebar,
            fg_color=(
                "#22224B" if self.current_theme == "dark"
                else "#D5D2EA"
            ),
            corner_radius=0
        )
        footer.pack(
            side="bottom",
            fill="x",
            padx=13,
            pady=16
        )

        ctk.CTkLabel(
            footer,
            text="✦  ✦  ✦",
            font=("Consolas", 17),
            text_color="#879BFF"
        ).pack(pady=(15, 5))

        ctk.CTkLabel(
            footer,
            text="КОНТРОЛИРУЙ\nСВОЁ ВРЕМЯ!",
            font=("Consolas", 15, "bold"),
            text_color=self.colors["white"],
            justify="center"
        ).pack(pady=(5, 18))

        ctk.CTkButton(
            self.sidebar,
            text="Выйти\nиз аккаунта",
            height=58,
            corner_radius=0,
            fg_color=(
                "#34345F" if self.current_theme == "dark"
                else "#D2CFF0"
            ),
            hover_color=(
                "#51416F" if self.current_theme == "dark"
                else "#C4C0E5"
            ),
            text_color=self.colors["white"],
            font=("Consolas", 14, "bold"),
            command=self.logout
        ).pack(fill="x", padx=13, pady=(0, 15))

    def show_page(self, page):
        if self.current_user_id is None:
            return

        for name, button in self.nav_buttons.items():
            if name == page:
                button.configure(
                    fg_color=self.colors["blue"],
                    hover_color=self.colors["blue_hover"]
                )
            else:
                button.configure(
                    fg_color="transparent",
                    hover_color=(
                        "#34345F" if self.current_theme == "dark"
                        else "#D2CFF0"
                    )
                )

        for widget in self.content.winfo_children():
            widget.destroy()

        view = None

        if page == "Главная":
            view = Dashboard(
                self.content,
                colors=self.colors,
                user_id=self.current_user_id
            )

        elif page == "Настройки":
            view = SettingsView(
                self.content,
                colors=self.colors,
                user_id=self.current_user_id
            )

        elif page == "Отслеживание":
            view = TrackingView(
                self.content,
                colors=self.colors,
                user_id=self.current_user_id,
                tracker=self.tracker
            )

        elif page == "Статистика":
            view = StatisticsView(
                self.content,
                colors=self.colors,
                user_id=self.current_user_id
            )

        elif page == "Награды":
            placeholder = ctk.CTkFrame(
                self.content,
                fg_color=self.colors["panel"],
                corner_radius=0
            )
            placeholder.pack(fill="both", expand=True)

            ctk.CTkLabel(
                placeholder,
                text="Награды в разработке, зайдите позднее :(",
                font=("Consolas", 32, "bold"),
                text_color=self.colors["white"]
            ).pack(expand=True)

        else:
            placeholder = ctk.CTkFrame(
                self.content,
                fg_color=self.colors["panel"],
                corner_radius=0
            )
            placeholder.pack(fill="both", expand=True)

            ctk.CTkLabel(
                placeholder,
                text=page,
                font=("Consolas", 32, "bold"),
                text_color=self.colors["white"]
            ).pack(expand=True)

        if view is not None:
            view.pack(fill="both", expand=True)
            self.update_idletasks()

    def change_theme(self, theme):
        if theme not in ("dark", "light"):
            return

        self.current_theme = theme

        if theme == "dark":
            self.colors = self.dark_colors.copy()
            self.avatar_path = "static/images/avatar_default.jfif"
            ctk.set_appearance_mode("dark")

        else:
            self.colors = self.light_colors.copy()
            self.avatar_path = "static/images/avatar_default2.jfif"
            ctk.set_appearance_mode("light")

        self.configure(fg_color=self.colors["background"])

        if self.sidebar is not None:
            self.sidebar.destroy()
            self.sidebar = None
            self.create_sidebar()

        self.after(100, lambda: self.show_page("Настройки"))

    def show_auth(self, page):
        self.current_user_id = None

        for widget in self.content.winfo_children():
            widget.destroy()

        if self.sidebar is not None:
            self.sidebar.grid_remove()

        if page == "login":
            from ui.login_view import LoginView

            LoginView(
                self.content,
                on_success=self.open_dashboard,
                on_switch=self.show_auth
            )

        elif page == "register":
            from ui.register_view import RegisterView

            RegisterView(
                self.content,
                on_success=self.open_dashboard,
                on_switch=self.show_auth
            )

    def open_dashboard(self, user_id):
        self.current_user_id = user_id
        self.start_tracker()

        save_session(user_id)

        if self.sidebar is None:
            self.create_sidebar()
        else:
            self.sidebar.grid()

        self.show_page("Главная")

    def logout(self):
        self.stop_tracker()
        clear_session()
        self.show_auth("login")

    def start_tracker(self):

        if self.tracker is not None:
            return

        if self.current_user_id is None:
            return

        self.tracker = ActiveTimeTracker(
            user_id=self.current_user_id,
            on_notification=self.show_system_notification
        )

        self.tracking_loop()

    def tracking_loop(self):

        if self.is_closing or self.tracker is None:
            return

        try:
            info = get_active_window()
            self.tracker.tick(info)

        except Exception as error:
            print(f"Ошибка отслеживания: {error}")

        self.tracker_after_id = self.after(
            int(config.POLL_INTERVAL * 1000),
            self.tracking_loop
        )

    def stop_tracker(self):

        if self.tracker_after_id is not None:
            try:
                self.after_cancel(self.tracker_after_id)
            except Exception:
                pass

            self.tracker_after_id = None

        if self.tracker is not None:
            try:
                self.tracker.stop()
            except Exception as error:
                print(f"Ошибка остановки трекера: {error}")

            self.tracker = None

    def show_system_notification(self, notification):
        try:
            from plyer import notification as windows_notification

            windows_notification.notify(
                title=notification["title"],
                message=notification["message"],
                app_name="TimeQuest",
                timeout=10
            )
            db.record_notification_event(
                tracked_app_id=notification["tracked_app_id"],
                target_date=notification["target_date"],
                threshold_percent=notification["threshold_percent"],
                user_id=self.current_user_id,
            )


        except Exception as error:
            print(
                f"Ошибка отправки уведомления "
                f"{notification['display_name']}: {error}"
            )
            print(format_notification(notification))
            raise

    def close_app(self):

        if self.is_closing:
            return

        self.is_closing = True

        self.stop_tracker()

        self.destroy()