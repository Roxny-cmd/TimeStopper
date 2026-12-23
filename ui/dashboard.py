from database.db import *
import customtkinter as ctk
from datetime import datetime
from PIL import Image
import random


class Dashboard(ctk.CTkFrame):

    MOTIVATIONAL_QUOTES = [
        "Каждая минута — шаг к твоей цели!",
        "Маленькие шаги приводят к большим победам!",
        "Ты управляешь временем, а не оно тобой!",
        "Сегодня отличный день для новых достижений!",
        "Не останавливайся — твой прогресс важен!",
        "Сосредоточься на цели, остальное подождёт!",
        "Каждая победа начинается с одного шага!",
        "Твоя дисциплина — твоя суперсила!",
        "Время — твой самый ценный ресурс!",
        "Стань лучше, чем вчера!",
        "Большие достижения начинаются с маленьких привычек!",
        "Ты ближе к цели, чем думаешь!",
        "Прокачивай себя каждый день!",
        "Не трать время — превращай его в достижения!",
        "Твой сегодняшний выбор создаёт твоё завтра!"
    ]

    def __init__(self, parent, colors, user_id):
        super().__init__(
            parent,
            fg_color="transparent"
        )

        self.colors = colors
        self.user_id = user_id

        self.pack(fill="both", expand=True)

        self.user = self.load_user()

        self.create_topbar()
        self.create_header()
        self.create_statistics()

    def load_user(self):
        return get_user(self.user_id)

    # Верхняя панель

    def create_topbar(self):
        topbar = ctk.CTkFrame(
            self,
            fg_color="transparent",
            height=55
        )
        topbar.pack(fill="x", pady=(0, 12))
        topbar.pack_propagate(False)

        ctk.CTkLabel(
            topbar,
            text="TIME QUEST",
            font=("Consolas", 50, "bold"),
            text_color="#777EBB"
        ).pack(side="left", padx=10)

        right = ctk.CTkFrame(
            topbar,
            fg_color="transparent"
        )
        right.pack(side="right")

        """self.small_button(right, f"{get_balance(self.user_id)}", "#292957")"""

    def small_button(self, parent, text, color):
        ctk.CTkButton(
            parent,
            text=text,
            width=85,
            height=38,
            fg_color=color,
            hover_color="#41417A",
            font=("Consolas", 14, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=5)

    # Пиксельный аватар

    def create_avatar(self, parent):
        frame = ctk.CTkFrame(
            parent,
            width=100,
            height=100,
            fg_color="transparent"
        )
        frame.pack(side="left", padx=(16, 18))
        frame.pack_propagate(False)

        avatar_path = self.winfo_toplevel().avatar_path

        image = Image.open(avatar_path)

        self.avatar_image = ctk.CTkImage(
            light_image=image,
            dark_image=image,
            size=(90, 90)
        )

        avatar_label = ctk.CTkLabel(
            frame,
            text="",
            image=self.avatar_image,
            fg_color="transparent"
        )
        avatar_label.pack(expand=True)

    # Приветствие

    def create_header(self):
        header = ctk.CTkFrame(
            self,
            fg_color=self.colors["panel"],
            corner_radius=0
        )
        header.pack(fill="x", pady=(0, 14))

        self.create_avatar(header)

        greeting = ctk.CTkFrame(
            header,
            fg_color="transparent"
        )
        greeting.pack(
            side="left",
            fill="y",
            pady=20
        )

        ctk.CTkLabel(
            greeting,
            text=f"Привет, {self.user['username']}",
            font=("Consolas", 45, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="w")

        ctk.CTkLabel(
            greeting,
            text=random.choice(self.MOTIVATIONAL_QUOTES),
            font=("Consolas", 20),
            text_color=self.colors["muted"]
        ).pack(anchor="w", pady=(1, 0))

        date_frame = ctk.CTkFrame(
            header,
            width=200,
            height=100,
            fg_color="transparent"
        )

        date_frame.pack(
            side="right",
            padx=15,
            pady=15
        )

        date_frame.pack_propagate(False)

        date_label = ctk.CTkLabel(
            date_frame,
            text="",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        )
        date_label.pack(expand=True)

        def update_datetime():
            now = datetime.now()

            date_label.configure(
                text=now.strftime("%d.%m.%Y\n%H:%M:%S")
            )

            date_label.after(1000, update_datetime)

        update_datetime()

    def format_duration(self, seconds):
        seconds = max(0, int(seconds or 0))

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60

        if hours:
            return f"{hours} ч {minutes} мин"

        return f"{minutes} мин"

    # Карточки статистики

    def create_statistics(self):
        container = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        container.pack(
            fill="y",
            side="left",
            pady=5,
            padx=5
        )

        daily_summary = get_daily_summary(date.today(),self.user_id)

        total_today = sum(
            item.get("used_seconds", 0)
            for item in daily_summary
        )

        result_today = self.format_duration(total_today)

        stats = [
            ("БАЛЛЫ", f"{get_balance(self.user_id)}", "text"),
            ("СЕГОДНЯ", f"{result_today}", "text"),
            ("ПРОГРАММЫ", f"{len(get_tracked_apps(self.user_id))}", "text"),
        ]

        for row, (title, value, subtitle) in enumerate(stats):
            card = self.make_card(
                container,
                title,
                value,
                subtitle
            )

            card.grid(
                row=row,
                column=0,
                padx=6,
                pady=6,
                sticky="ew"
            )

    def make_card(self, parent, title, value, subtitle):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.colors["panel"],
            corner_radius=0,
            height=130
        )
        card.grid_propagate(False)

        ctk.CTkLabel(
            card,
            text=title,
            font=("Consolas", 17, "bold"),
            text_color="#A9B6F5"
        ).pack(anchor="w", padx=17, pady=(16, 5))

        ctk.CTkLabel(
            card,
            text=value,
            font=("Consolas", 23, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="w", padx=17)

        ctk.CTkLabel(
            card,
            text=subtitle,
            font=("Consolas", 11),
            text_color=self.colors["muted"]
        ).pack(anchor="w", padx=17, pady=(4, 10))

        return card
