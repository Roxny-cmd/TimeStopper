
from database.db import *
import customtkinter as ctk
import tkinter as tk
from datetime import datetime, date, timedelta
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

        self.secondary_panel = self.get_secondary_panel_color()

        self.pack(fill="both", expand=True)

        self.user = self.load_user()

        self.create_topbar()
        self.create_header()
        self.create_statistics()

    def load_user(self):
        return get_user(self.user_id)

    def get_secondary_panel_color(self):
        panel_color = self.colors["panel"]

        try:
            panel_color = panel_color.lstrip("#")

            r = int(panel_color[0:2], 16)
            g = int(panel_color[2:4], 16)
            b = int(panel_color[4:6], 16)

            brightness = (r + g + b) / 3

            if brightness < 128:
                adjustment = 12
            else:
                adjustment = -8

            r = max(0, min(255, r + adjustment))
            g = max(0, min(255, g + adjustment))
            b = max(0, min(255, b + adjustment))

            return f"#{r:02X}{g:02X}{b:02X}"

        except (ValueError, IndexError, TypeError):
            return panel_color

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

        main_container = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        main_container.pack(
            fill="both",
            expand=True,
            padx=5,
            pady=5
        )

        left_container = ctk.CTkFrame(
            main_container,
            fg_color="transparent",
            width=270
        )
        left_container.pack(
            side="left",
            fill="y",
            padx=(0, 10)
        )
        left_container.pack_propagate(False)

        daily_summary = get_daily_summary(
            date.today(),
            self.user_id
        )

        total_today = sum(
            item.get("used_seconds", 0)
            for item in daily_summary
        )

        result_today = self.format_duration(total_today)

        stats = [
            ("БАЛЛЫ", f"{get_balance(self.user_id)}", "старайся накопить как можно больше"),
            ("СЕГОДНЯ", f"{result_today}", "не забывай отдыхать"),
            ("ПРОГРАММЫ", f"{len(get_tracked_apps(self.user_id))}", "твое количество программ"),
        ]

        for title, value, subtitle in stats:
            card = self.make_card(
                left_container,
                title,
                value,
                subtitle
            )

            card.pack(
                fill="x",
                padx=6,
                pady=6
            )

        right_container = ctk.CTkFrame(
            main_container,
            fg_color="transparent"
        )
        right_container.pack(
            side="left",
            fill="both",
            expand=True
        )

        right_container.grid_columnconfigure(0, weight=2)
        right_container.grid_columnconfigure(1, weight=1)

        right_container.grid_rowconfigure(0, weight=1)
        right_container.grid_rowconfigure(1, weight=1)

        self.create_week_activity_card(right_container)
        self.create_last_reward_card(right_container)
        self.create_top_apps_card(right_container)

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

    # Активность за неделю

    def create_week_activity_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.secondary_panel,
            corner_radius=0
        )
        card.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 6),
            pady=(0, 6)
        )

        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            card,
            text="АКТИВНОСТЬ ЗА НЕДЕЛЮ",
            font=("Consolas", 35, "bold"),
            text_color=self.colors["white"]
        ).grid(
            row=0,
            column=0,
            sticky="n",
            padx=15,
            pady=(15, 6)
        )

        self.week_chart = tk.Canvas(
            card,
            bg=self.secondary_panel,
            highlightthickness=0
        )
        self.week_chart.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=12,
            pady=(5, 12)
        )

        self.week_data = self.load_week_activity()

        self.week_chart.bind(
            "<Configure>",
            self.draw_week_chart
        )

    def load_week_activity(self):
        today = date.today()

        monday = today - timedelta(days=today.weekday())
        sunday = monday + timedelta(days=6)

        totals = get_period_totals(
            monday,
            sunday,
            self.user_id
        )

        totals_by_date = {
            item["date"]: item.get("total_seconds", 0)
            for item in totals
        }

        week_data = []

        for day_offset in range(7):
            current_date = monday + timedelta(days=day_offset)

            week_data.append({
                "date": current_date,
                "total_seconds": totals_by_date.get(current_date, 0)
            })

        return week_data

    def draw_week_chart(self, event=None):
        canvas = self.week_chart

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width <= 1 or height <= 1:
            return

        canvas.delete("all")

        if not self.week_data:
            return

        today = date.today()

        day_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

        values = [
            item.get("total_seconds", 0)
            for item in self.week_data
        ]

        max_value = max(values) if values else 0

        left_padding = 25
        right_padding = 25
        top_padding = 25
        bottom_padding = 35

        chart_width = width - left_padding - right_padding
        chart_height = height - top_padding - bottom_padding

        if chart_width <= 0 or chart_height <= 0:
            return

        axis_y = height - bottom_padding

        muted = self.colors["muted"]
        blue = self.colors["blue"]
        purple = self.colors["purple"]
        panel = self.colors["panel"]

        max_scale = max_value if max_value > 0 else 1

        for line_index in range(1, 4):
            y = axis_y - chart_height * line_index / 4

            canvas.create_line(
                left_padding,
                y,
                width - right_padding,
                y,
                fill=muted,
                width=1,
                dash=(2, 4)
            )

        canvas.create_line(
            left_padding,
            axis_y,
            width - right_padding,
            axis_y,
            fill=muted,
            width=1
        )

        step = chart_width / 7

        bar_width = min(
            22,
            max(8, step * 0.48)
        )

        for index, item in enumerate(self.week_data[:7]):
            value = item.get("total_seconds", 0)
            current_date = item.get("date")

            center_x = left_padding + step * (index + 0.5)

            bar_height = (
                                 value / max_scale
                         ) * chart_height * 0.85

            x1 = center_x - bar_width / 2
            x2 = center_x + bar_width / 2

            y1 = axis_y - bar_height

            is_today = current_date == today

            bar_color = purple if is_today else blue

            if value > 0:
                canvas.create_rectangle(
                    x1,
                    y1,
                    x2,
                    axis_y,
                    fill=bar_color,
                    outline=bar_color
                )

                if value >= 3600:
                    time_text = f"{value // 3600}ч"
                elif value >= 60:
                    time_text = f"{value // 60}м"
                else:
                    time_text = "<1м"

                canvas.create_text(
                    center_x,
                    max(top_padding / 2, y1 - 10),
                    text=time_text,
                    fill=self.colors["white"],
                    font=("Consolas", 9, "bold")
                )

            canvas.create_text(
                center_x,
                axis_y + 17,
                text=day_names[index],
                fill=purple if is_today else muted,
                font=("Consolas", 10, "bold" if is_today else "normal")
            )

    # Последняя награда

    def create_last_reward_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.secondary_panel,
            corner_radius=0
        )
        card.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(6, 0),
            pady=(0, 6)
        )

        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            card,
            text="ПОСЛЕДНЯЯ НАГРАДА",
            font=("Consolas", 35, "bold"),
            text_color=self.colors["white"],
            wraplength=220,
            justify="center"
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=(15, 6)
        )

        reward_container = ctk.CTkFrame(
            card,
            fg_color=self.colors["panel"],
            corner_radius=0
        )
        reward_container.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=12,
            pady=(5, 12)
        )

        reward_container.grid_columnconfigure(0, weight=1)
        reward_container.grid_rowconfigure(0, weight=1)

        rewards = get_purchased_rewards(self.user_id)

        if rewards:
            latest_reward = rewards[0]
            reward_text = latest_reward.get("name", "НАГРАДА")
        else:
            reward_text = "У ВАС НЕТ НАГРАД"

        self.reward_label = ctk.CTkLabel(
            reward_container,
            text=reward_text,
            font=("Consolas", 18, "bold"),
            text_color=self.colors["white"],
            justify="center",
            wraplength=220
        )
        self.reward_label.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=10,
            pady=10
        )

    # Топ-3 программ за сегодня

    def create_top_apps_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.secondary_panel,
            corner_radius=0
        )
        card.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="nsew",
            pady=(6, 0)
        )

        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(0, weight=1)

        content = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        content.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=15
        )

        content.grid_columnconfigure(0, weight=2)
        content.grid_columnconfigure(1, weight=1)
        content.grid_columnconfigure(2, weight=1)
        content.grid_columnconfigure(3, weight=1)

        content.grid_rowconfigure(0, weight=1)

        title_frame = ctk.CTkFrame(
            content,
            fg_color="transparent"
        )
        title_frame.grid(
            row=0,
            column=0,
            sticky="w",
            padx=(50, 10)
        )

        ctk.CTkLabel(
            title_frame,
            text="ТВОЙ",
            font=("Consolas", 35, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="n")

        ctk.CTkLabel(
            title_frame,
            text="ТОП-3",
            font=("Consolas", 60, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="n")

        ctk.CTkLabel(
            title_frame,
            text="СЕГОДНЯ",
            font=("Consolas", 35, "bold"),
            text_color=self.colors["white"]
        ).pack(anchor="n")

        today = date.today()

        app_totals = get_app_totals(
            today,
            today,
            self.user_id
        )

        top_apps = app_totals[:3]

        while len(top_apps) < 3:
            top_apps.append({
                "display_name": "—",
                "total_seconds": 0
            })

        self.top_app_labels = []

        for index, app in enumerate(top_apps):
            app_container = ctk.CTkFrame(
                content,
                fg_color="transparent"
            )
            app_container.grid(
                row=0,
                column=index + 1,
                sticky="nsew",
                padx=60,
                pady=(0, 7)
            )

            number_label = ctk.CTkLabel(
                app_container,
                text=str(index + 1),
                font=("Consolas", 120, "bold"),
                text_color=self.colors["purple"]
            )
            number_label.pack()

            name_label = ctk.CTkLabel(
                app_container,
                text=app.get("display_name", "—"),
                font=("Consolas", 25, "bold"),
                text_color=self.colors["white"],
                wraplength=150,
                justify="center"
            )
            name_label.pack(pady=(0, 0))

            duration_label = ctk.CTkLabel(
                app_container,
                text=self.format_duration(
                    app.get("total_seconds", 0)
                ),
                font=("Consolas", 15),
                text_color=self.colors["muted"]
            )
            duration_label.pack(pady=(0, 0))

            self.top_app_labels.append(
                (name_label, duration_label)
            )
