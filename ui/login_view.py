import customtkinter as ctk

from services.auth import login_user


class LoginView(ctk.CTkFrame):
    def __init__(self, parent, on_success, on_switch):
        super().__init__(
            parent,
            fg_color="transparent"
        )

        self.on_success = on_success
        self.on_switch = on_switch

        self.pack(fill="both", expand=True)

        self.create_interface()

    def create_interface(self):
        card = ctk.CTkFrame(
            self,
            width=520,
            height=520,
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
        tabs.pack(fill="x", padx=35, pady=(0, 23))

        ctk.CTkButton(
            tabs,
            text="РЕГИСТРАЦИЯ",
            height=38,
            corner_radius=10,
            fg_color="transparent",
            hover_color="#34345F",
            font=("Consolas", 12, "bold"),
            command=lambda: self.on_switch("register")
        ).pack(side="left", expand=True, fill="x", padx=4, pady=4)

        ctk.CTkLabel(
            card,
            text="С РАДОСТЬЮ ВИДИМ ТЕБЯ СНОВА!",
            font=("Consolas", 13, "bold"),
            text_color="#A9B6F5"
        ).pack(pady=(0, 17))

        ctk.CTkLabel(
            card,
            text="Имя пользователя",
            font=("Consolas", 12, "bold"),
            text_color="#D5D5F5"
        ).pack(anchor="w", padx=45)

        self.username_entry = self.create_entry(
            card,
            "Введи свой логин"
        )

        ctk.CTkLabel(
            card,
            text="Пароль",
            font=("Consolas", 12, "bold"),
            text_color="#D5D5F5"
        ).pack(anchor="w", padx=45, pady=(12, 0))

        self.password_entry = self.create_entry(
            card,
            "Введи свой пароль",
            show="*"
        )

        self.message = ctk.CTkLabel(
            card,
            text="",
            font=("Consolas", 11),
            text_color="#FF7777",
            wraplength=420
        )
        self.message.pack(pady=(9, 0))

        ctk.CTkButton(
            card,
            text="ВОЙТИ В АККАУНТ",
            height=45,
            corner_radius=13,
            fg_color="#4169F5",
            hover_color="#557BFF",
            font=("Consolas", 13, "bold"),
            command=self.login
        ).pack(fill="x", padx=35, pady=(10, 10))

        self.username_entry.bind(
            "<Return>",
            lambda event: self.password_entry.focus()
        )

        self.password_entry.bind(
            "<Return>",
            lambda event: self.login()
        )

    def create_entry(self, parent, placeholder, show=None):
        entry = ctk.CTkEntry(
            parent,
            height=42,
            corner_radius=12,
            fg_color="#191936",
            border_color="#45458C",
            text_color="#FFFFFF",
            placeholder_text=placeholder,
            placeholder_text_color="#7777A8",
            font=("Consolas", 13),
            show=show
        )
        entry.pack(fill="x", padx=35, pady=(5, 0))
        return entry

    def login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            self.show_message("Заполни логин и пароль!")
            return

        try:
            user = login_user(username, password)

            if user is None:
                self.show_message("Неверный логин или пароль!")
                return

            self.on_success(user["id"])

        except Exception:
            self.show_message(
                "Не удалось выполнить вход. Попробуй ещё раз."
            )

    def show_message(self, text):
        self.message.configure(
            text=text,
            text_color="#FF7777"
        )
