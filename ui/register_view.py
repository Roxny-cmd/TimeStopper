import customtkinter as ctk
from services.auth import register_user, validate_password


class RegisterView(ctk.CTkFrame):
    def __init__(self, parent, on_success, on_switch):
        super().__init__(parent, fg_color="transparent")

        self.on_success = on_success
        self.on_switch = on_switch

        self.pack(fill="both", expand=True)

        self.create_interface()

    def create_interface(self):
        card = ctk.CTkFrame(
            self,
            width=560,
            height=560,
            fg_color="#25254D"
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        ctk.CTkLabel(
            card,
            text="TimeQuest",
            font=("Consolas", 35, "bold"),
            text_color="#FFFFFF"
        ).pack(pady=(40, 30))

        tabs = ctk.CTkFrame(
            card,
            fg_color="#191936",
            corner_radius=13
        )
        tabs.pack(fill="x", padx=40, pady=(0, 15))

        ctk.CTkButton(
            tabs,
            text="ВХОД",
            height=36,
            corner_radius=10,
            fg_color="transparent",
            hover_color="#34345F",
            font=("Consolas", 12, "bold"),
            command=lambda: self.on_switch("login")
        ).pack(side="left", expand=True, fill="x", padx=4, pady=4)

        ctk.CTkLabel(
            card,
            text="СОЗДАЙ СВОЙ АККАУНТ",
            font=("Consolas", 13, "bold"),
            text_color="#A9B6F5"
        ).pack(pady=(0, 10))

        self.username_entry = self.create_field(
            card,
            "Имя пользователя",
            "Придумай логин"
        )

        self.password_entry = self.create_field(
            card,
            "Пароль",
            "Минимум 8 символов",
            show="*"
        )

        self.confirm_entry = self.create_field(
            card,
            "Повтори пароль",
            "Введи пароль ещё раз",
            show="*"
        )

        self.message = ctk.CTkLabel(
            card,
            text="",
            font=("Consolas", 11),
            text_color="#FF7777",
            wraplength=450
        )
        self.message.pack(pady=(5, 0))

        ctk.CTkButton(
            card,
            text="СОЗДАТЬ АККАУНТ",
            height=43,
            corner_radius=13,
            fg_color="#4169F5",
            hover_color="#557BFF",
            font=("Consolas", 13, "bold"),
            command=self.register
        ).pack(fill="x", padx=40, pady=(8, 8))

    def create_field(self, parent, label, placeholder, show=None):
        container = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )
        container.pack(fill="x", padx=40, pady=5)

        ctk.CTkLabel(
            container,
            text=label,
            font=("Consolas", 12, "bold"),
            text_color="#D5D5F5"
        ).pack(anchor="w", pady=(0, 4))

        entry = ctk.CTkEntry(
            container,
            height=39,
            corner_radius=12,
            fg_color="#191936",
            border_color="#45458C",
            text_color="#FFFFFF",
            placeholder_text=placeholder,
            placeholder_text_color="#7777A8",
            font=("Consolas", 12),
            show=show
        )
        entry.pack(fill="x")

        return entry

    def register(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        confirm_password = self.confirm_entry.get()

        if not username or not password or not confirm_password:
            self.show_message("Заполни все поля!")
            return

        if len(username) < 3:
            self.show_message("Логин должен содержать минимум 3 символа!")
            return

        if len(username) > 100:
            self.show_message("Логин слишком длинный!")
            return

        if password != confirm_password:
            self.show_message("Пароли не совпадают!")
            return

        is_valid, message = validate_password(password)

        if not is_valid:
            self.show_message(message)
            return

        try:
            user_id = register_user(username, password)
            self.on_success(user_id)

        except ValueError as error:
            self.show_message(str(error))

        except Exception:
            self.show_message(
                "Не удалось создать аккаунт. Попробуй ещё раз."
            )

    def show_message(self, text):
        self.message.configure(
            text=text,
            text_color="#FF7777"
        )
