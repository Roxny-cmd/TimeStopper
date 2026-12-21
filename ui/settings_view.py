
import customtkinter as ctk

from services.auth import change_username, change_password
from database.db import get_user


class SettingsView(ctk.CTkFrame):

    def __init__(self, parent, colors, user_id):
        super().__init__(
            parent,
            fg_color="transparent",
            corner_radius=0
        )

        self.colors = colors
        self.user_id = user_id
        self.user = get_user(user_id)

        # Цвета полей в зависимости от темы
        main_window = self.winfo_toplevel()

        if main_window.current_theme == "dark":
            self.input_color = "#191936"
            self.text_color = "#FFFFFF"
            self.border_color = "#45458C"
            self.placeholder_color = "#7777A8"
        else:
            self.input_color = "#E8EAF8"
            self.text_color = "#292957"
            self.border_color = "#777EBB"
            self.placeholder_color = "#8589A8"

        self.pack(fill="both", expand=True)

        self.create_interface()

    def create_interface(self):

        ctk.CTkLabel(
            self,
            text="НАСТРОЙКИ",
            font=("Consolas", 36, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="w", padx=20, pady=(15, 25))

        self.create_theme_section()
        self.create_profile_section()
        self.create_password_section()

        self.message = ctk.CTkLabel(
            self,
            text="",
            font=("Consolas", 14),
            text_color=self.colors["muted"]
        )

        self.message.pack(
            anchor="w",
            padx=25,
            pady=10
        )

    # Настройка темы

    def create_theme_section(self):

        frame = ctk.CTkFrame(
            self,
            fg_color=self.colors["panel"],
            corner_radius=0
        )

        frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            frame,
            text="ТЕМА ПРИЛОЖЕНИЯ",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        ).pack(
            anchor="w",
            padx=20,
            pady=(20, 10)
        )

        self.theme_switch = ctk.CTkSegmentedButton(
            frame,
            values=["Тёмная", "Светлая"],
            command=self.change_theme,
            font=("Consolas", 18),
            width=300,

            fg_color=self.input_color,
            selected_color=self.colors["blue"],
            selected_hover_color=self.colors["blue_hover"],
            unselected_color=self.input_color,
            unselected_hover_color=self.colors["blue_hover"],
            text_color=self.text_color,
            text_color_disabled=self.placeholder_color,

            corner_radius=0
        )

        self.theme_switch.pack(
            anchor="w",
            padx=20,
            pady=(5, 20)
        )

        main_window = self.winfo_toplevel()

        self.theme_switch.set(
            "Светлая"
            if main_window.current_theme == "light"
            else "Тёмная"
        )

    def change_theme(self, value):

        theme = "dark" if value == "Тёмная" else "light"

        self.winfo_toplevel().change_theme(theme)

    # Создание полей ввода

    def create_entry(self, parent, placeholder, show=None):

        entry = ctk.CTkEntry(
            parent,
            width=350,
            height=42,

            placeholder_text=placeholder,
            placeholder_text_color=self.placeholder_color,

            fg_color=self.input_color,
            text_color=self.text_color,

            border_color=self.border_color,
            border_width=2,

            font=("Consolas", 15),
            corner_radius=0,
            show=show
        )

        entry.pack(
            anchor="w",
            padx=20,
            pady=8
        )

        return entry

    # Изменение логина

    def create_profile_section(self):

        frame = ctk.CTkFrame(
            self,
            fg_color=self.colors["panel"],
            corner_radius=0
        )

        frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            frame,
            text="ИЗМЕНЕНИЕ ЛОГИНА",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        ).pack(
            anchor="w",
            padx=20,
            pady=(20, 10)
        )

        self.username_entry = self.create_entry(
            frame,
            "Новый логин"
        )

        if self.user:
            self.username_entry.insert(
                0,
                self.user["username"]
            )

        ctk.CTkButton(
            frame,
            text="СОХРАНИТЬ ЛОГИН",
            width=220,
            height=42,
            fg_color=self.colors["blue"],
            hover_color=self.colors["blue_hover"],
            font=("Consolas", 14, "bold"),
            text_color=self.colors["white"],
            corner_radius=0,
            command=self.save_username
        ).pack(
            anchor="w",
            padx=20,
            pady=(8, 20)
        )

    # Изменение пароля

    def create_password_section(self):

        frame = ctk.CTkFrame(
            self,
            fg_color=self.colors["panel"],
            corner_radius=0
        )

        frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            frame,
            text="ИЗМЕНЕНИЕ ПАРОЛЯ",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        ).pack(
            anchor="w",
            padx=20,
            pady=(20, 10)
        )

        self.current_password = self.create_entry(
            frame,
            "Текущий пароль",
            show="*"
        )

        self.new_password = self.create_entry(
            frame,
            "Новый пароль",
            show="*"
        )

        self.confirm_password = self.create_entry(
            frame,
            "Повтори новый пароль",
            show="*"
        )

        ctk.CTkButton(
            frame,
            text="ИЗМЕНИТЬ ПАРОЛЬ",
            width=220,
            height=42,
            fg_color=self.colors["purple"],
            hover_color="#886BE8",
            font=("Consolas", 14, "bold"),
            text_color=self.colors["white"],
            corner_radius=0,
            command=self.save_password
        ).pack(
            anchor="w",
            padx=20,
            pady=(8, 20)
        )

    # Сохранение логина

    def save_username(self):

        try:
            new_username = self.username_entry.get()

            change_username(
                self.user_id,
                new_username
            )

            self.user = get_user(self.user_id)

            self.message.configure(
                text="Логин успешно изменён!",
                text_color="#70D69B"
            )

        except ValueError as error:

            self.message.configure(
                text=str(error),
                text_color="#FF7777"
            )

        except Exception:

            self.message.configure(
                text="Не удалось изменить логин.",
                text_color="#FF7777"
            )

    # Сохранение пароля

    def save_password(self):

        current = self.current_password.get()
        new = self.new_password.get()
        confirm = self.confirm_password.get()

        if not current or not new or not confirm:

            self.message.configure(
                text="Заполни все поля!",
                text_color="#FF7777"
            )

            return

        if new != confirm:

            self.message.configure(
                text="Новые пароли не совпадают!",
                text_color="#FF7777"
            )

            return

        try:

            change_password(
                self.user_id,
                current,
                new
            )

            self.current_password.delete(0, "end")
            self.new_password.delete(0, "end")
            self.confirm_password.delete(0, "end")

            self.message.configure(
                text="Пароль успешно изменён!",
                text_color="#70D69B"
            )

        except ValueError as error:

            self.message.configure(
                text=str(error),
                text_color="#FF7777"
            )

        except Exception:

            self.message.configure(
                text="Не удалось изменить пароль.",
                text_color="#FF7777"
            )
