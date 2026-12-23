
from datetime import date, timedelta

import customtkinter as ctk
import config
from database import db


class StatisticsView(ctk.CTkFrame):
    PERIODS = {
        "День": "day",
        "Неделя": "week",
        "Месяц": "month",
        "Год": "year",
    }

    REFRESH_INTERVAL = 5000

    def __init__(self, parent, user_id=None, colors=None, **kwargs):
        super().__init__(parent, **kwargs)

        self.user_id = user_id
        self.colors = colors or {}

        self.current_period = "Неделя"
        self.apps = []
        self.selected_app_identifier = None

        self.period_start = date.today()
        self.period_end = date.today()

        self.refresh_after_id = None
        self.is_destroyed = False

        self.configure(fg_color="transparent")

        self.create_interface()
        self.pack(fill="both", expand=True)

        self.refresh_statistics()
        self.schedule_refresh()

    # ---------------------------------------------------------
    # ЦВЕТА И ТЕМА
    # ---------------------------------------------------------

    def get_color(self, name, fallback):
        return self.colors.get(name, fallback)

    def get_theme_colors(self):
        try:
            theme = self.winfo_toplevel().current_theme
        except Exception:
            theme = "dark"

        if theme == "light":
            return {
                "input": "#E8EAF8",
                "text": "#292957",
                "border": "#777EBB",
                "placeholder": "#8589A8",
                "hover": "#D2CFF0",
            }

        return {
            "input": "#191936",
            "text": "#FFFFFF",
            "border": "#45458C",
            "placeholder": "#7777A8",
            "hover": "#34345F",
        }

    # ---------------------------------------------------------
    # АВТОМАТИЧЕСКОЕ ОБНОВЛЕНИЕ
    # ---------------------------------------------------------

    def schedule_refresh(self):
        if self.is_destroyed:
            return

        self.refresh_after_id = self.after(
            self.REFRESH_INTERVAL,
            self.auto_refresh,
        )

    def auto_refresh(self):
        self.refresh_after_id = None

        if self.is_destroyed:
            return

        try:
            self.refresh_statistics()
        except Exception as error:
            print(f"Ошибка автоматического обновления статистики: {error}")

        self.schedule_refresh()

    def destroy(self):
        self.is_destroyed = True

        if self.refresh_after_id is not None:
            try:
                self.after_cancel(self.refresh_after_id)
            except Exception:
                pass

            self.refresh_after_id = None

        super().destroy()

    # ---------------------------------------------------------
    # ИНТЕРФЕЙС
    # ---------------------------------------------------------

    def create_interface(self):
        self.scroll_frame = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
        )

        self.scroll_frame.pack(
            fill="both",
            expand=True,
            padx=0,
            pady=0,
        )

        self.create_header()
        self.create_general_section()
        self.create_limits_section()
        self.create_app_section()

    def create_header(self):
        header = ctk.CTkFrame(
            self.scroll_frame,
            fg_color="transparent",
            corner_radius=0,
        )
        header.pack(fill="x", padx=20, pady=(0, 15))

        title = ctk.CTkLabel(
            header,
            text="СТАТИСТИКА",
            font=("Consolas", 34, "bold"),
            text_color=self.get_color("white", "#F5F3FF"),
            anchor="w",
        )
        title.pack(side="left", anchor="w")

        controls = ctk.CTkFrame(
            header,
            fg_color="transparent",
            corner_radius=0,
        )
        controls.pack(side="right", anchor="e")

        period_row = ctk.CTkFrame(
            controls,
            fg_color="transparent",
            corner_radius=0,
        )
        period_row.pack(anchor="e")

        ctk.CTkLabel(
            period_row,
            text="ПЕРИОД:",
            font=("Consolas", 14, "bold"),
            text_color=self.get_color("white", "#F5F3FF"),
        ).pack(side="left", padx=(0, 12), pady=(15, 0))

        self.period_menu = ctk.CTkOptionMenu(
            period_row,
            values=list(self.PERIODS.keys()),
            command=self.change_period,
            width=160,
            height=36,
            corner_radius=0,
            fg_color=self.get_color("blue", "#4169F5"),
            button_color=self.get_color("purple", "#7655DB"),
            button_hover_color=self.get_color(
                "blue_hover", "#557BFF"
            ),
            text_color="#FFFFFF",
            font=("Consolas", 13),
        )
        self.period_menu.set(self.current_period)
        self.period_menu.pack(side="left", pady=(15, 0))

        self.period_label = ctk.CTkLabel(
            controls,
            text="",
            font=("Consolas", 12),
            text_color=self.get_color("muted", "#B5B5DD"),
            anchor="e",
        )
        self.period_label.pack(anchor="e", pady=(5, 0))

    # ---------------------------------------------------------
    # СЕКЦИИ И КАРТОЧКИ
    # ---------------------------------------------------------

    def create_section(self, title):
        section = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=self.get_color("panel", "#25254D"),
            corner_radius=0,
        )
        section.pack(fill="x", padx=20, pady=7)

        ctk.CTkLabel(
            section,
            text=title,
            font=("Consolas", 19, "bold"),
            text_color=self.get_color("white", "#F5F3FF"),
            anchor="w",
        ).pack(
            anchor="w",
            padx=18,
            pady=(12, 10),
        )

        return section

    def create_cards_container(self, parent, columns=4):
        container = ctk.CTkFrame(
            parent,
            fg_color="transparent",
            corner_radius=0,
        )
        container.pack(fill="x", padx=12, pady=(0, 12))

        for column in range(columns):
            container.grid_columnconfigure(
                column,
                weight=1,
                uniform="statistics_cards",
            )

        return container

    def create_stat_card(
        self,
        parent,
        title,
        value,
        description="",
        column=0,
        columns=4,
    ):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.get_color("panel_light", "#303064"),
            corner_radius=0,
        )

        row = column // columns
        grid_column = column % columns

        card.grid(
            row=row,
            column=grid_column,
            sticky="nsew",
            padx=4,
            pady=7,
        )

        ctk.CTkLabel(
            card,
            text=title,
            font=("Consolas", 13, "bold"),
            text_color=self.get_color("muted", "#B5B5DD"),
            anchor="w",
            wraplength=220,
        ).pack(
            anchor="w",
            padx=12,
            pady=(10, 7),
        )

        value_label = ctk.CTkLabel(
            card,
            text=str(value),
            font=("Consolas", 19, "bold"),
            text_color=self.get_color("white", "#F5F3FF"),
            anchor="w",
        )
        value_label.pack(
            anchor="w",
            padx=12,
            pady=(0, 12),
        )

        return value_label

    # ---------------------------------------------------------
    # ОБЩАЯ СТАТИСТИКА
    # ---------------------------------------------------------

    def create_general_section(self):
        self.general_section = self.create_section(
            "ОБЩАЯ СТАТИСТИКА"
        )

        self.general_cards = self.create_cards_container(
            self.general_section,
            columns=4,
        )

        self.general_labels = {}

        self.general_labels["total"] = self.create_stat_card(
            self.general_cards,
            "ВСЕГО ВРЕМЕНИ",
            "00:00:00",
            column=0,
            columns=4,
        )

        self.general_labels["average"] = self.create_stat_card(
            self.general_cards,
            "СРЕДНЕЕ ЗА ДЕНЬ",
            "00:00:00",
            column=1,
            columns=4,
        )

        self.general_labels["max_day"] = self.create_stat_card(
            self.general_cards,
            "САМЫЙ АКТИВНЫЙ ДЕНЬ",
            "—",
            column=2,
            columns=4,
        )

        self.general_labels["apps"] = self.create_stat_card(
            self.general_cards,
            "ИСПОЛЬЗОВАНО ПРОГРАММ",
            "0",
            column=3,
            columns=4,
        )

    # ---------------------------------------------------------
    # СОБЛЮДЕНИЕ ЛИМИТОВ
    # ---------------------------------------------------------

    def create_limits_section(self):
        self.limits_section = self.create_section(
            "СОБЛЮДЕНИЕ ДНЕВНЫХ ЛИМИТОВ"
        )

        self.limits_cards = self.create_cards_container(
            self.limits_section,
            columns=3,
        )

        self.limit_labels = {}

        self.limit_labels["success"] = self.create_stat_card(
            self.limits_cards,
            "ЛИМИТ СОБЛЮДЁН",
            "0",
            column=0,
            columns=3,
        )

        self.limit_labels["failed"] = self.create_stat_card(
            self.limits_cards,
            "ЛИМИТ ПРЕВЫШЕН",
            "0",
            column=1,
            columns=3,
        )

        self.limit_labels["percent"] = self.create_stat_card(
            self.limits_cards,
            "УСПЕШНОСТЬ",
            "0%",
            column=2,
            columns=3,
        )

    # ---------------------------------------------------------
    # СТАТИСТИКА ПРОГРАММЫ
    # ---------------------------------------------------------

    def create_app_section(self):
        self.app_section = self.create_section(
            "СТАТИСТИКА ПРОГРАММЫ"
        )

        selector = ctk.CTkFrame(
            self.app_section,
            fg_color="transparent",
            corner_radius=0,
        )
        selector.pack(
            fill="x",
            padx=18,
            pady=(0, 10),
        )

        ctk.CTkLabel(
            selector,
            text="ВЫБЕРИТЕ ПРОГРАММУ:",
            font=("Consolas", 14, "bold"),
            text_color=self.get_color("white", "#F5F3FF"),
        ).pack(side="left", padx=(0, 12))

        self.app_menu = ctk.CTkOptionMenu(
            selector,
            values=["Нет программ"],
            command=self.change_selected_app,
            width=280,
            height=36,
            corner_radius=0,
            fg_color=self.get_color("blue", "#4169F5"),
            button_color=self.get_color("purple", "#7655DB"),
            button_hover_color=self.get_color(
                "blue_hover", "#557BFF"
            ),
            text_color="#FFFFFF",
            font=("Consolas", 12),
        )
        self.app_menu.pack(side="left")

        self.app_cards = self.create_cards_container(
            self.app_section,
            columns=3,
        )

        self.app_labels = {}

        self.app_labels["total"] = self.create_stat_card(
            self.app_cards,
            "ВСЕГО ИСПОЛЬЗОВАНО",
            "00:00:00",
            column=0,
            columns=3,
        )

        self.app_labels["average"] = self.create_stat_card(
            self.app_cards,
            "СРЕДНЕЕ ЗА ДЕНЬ",
            "00:00:00",
            column=1,
            columns=3,
        )

        self.app_labels["limit"] = self.create_stat_card(
            self.app_cards,
            "ДНЕВНОЙ ЛИМИТ",
            "—",
            column=2,
            columns=3,
        )

        self.app_labels["success"] = self.create_stat_card(
            self.app_cards,
            "УСПЕШНЫЕ ДНИ",
            "0",
            column=3,
            columns=3,
        )

        self.app_labels["failed"] = self.create_stat_card(
            self.app_cards,
            "ПРЕВЫШЕНИЯ",
            "0",
            column=4,
            columns=3,
        )

        self.app_labels["percent"] = self.create_stat_card(
            self.app_cards,
            "УСПЕШНОСТЬ",
            "0%",
            column=5,
            columns=3,
        )

    # ---------------------------------------------------------
    # ПЕРИОДЫ
    # ---------------------------------------------------------

    def change_period(self, selected_period):
        if selected_period not in self.PERIODS:
            return

        self.current_period = selected_period
        self.refresh_statistics()

    def get_period_dates(self):
        today = date.today()

        if self.current_period == "День":
            start = today
            end = today

        elif self.current_period == "Неделя":
            start = today - timedelta(days=today.weekday())
            end = today

        elif self.current_period == "Месяц":
            start = today.replace(day=1)
            end = today

        else:
            start = today.replace(month=1, day=1)
            end = today

        return start, end

    # ---------------------------------------------------------
    # ОБНОВЛЕНИЕ СТАТИСТИКИ
    # ---------------------------------------------------------

    def refresh_statistics(self):
        self.period_start, self.period_end = self.get_period_dates()

        if self.current_period == "День":
            period_text = self.period_start.strftime("%d.%m.%Y")
        else:
            period_text = (
                f"{self.period_start.strftime('%d.%m.%Y')} — "
                f"{self.period_end.strftime('%d.%m.%Y')}"
            )

        self.period_label.configure(text=period_text)

        self.refresh_general_statistics()
        self.refresh_limit_statistics()
        self.refresh_app_list()

    def refresh_general_statistics(self):
        try:
            totals = db.get_period_totals(
                self.period_start,
                self.period_end,
                self.user_id,
            )

            app_totals = db.get_app_totals(
                self.period_start,
                self.period_end,
                self.user_id,
            )

            total_seconds = sum(
                row.get("total_seconds", 0) or 0
                for row in totals
            )

            days_count = (
                self.period_end - self.period_start
            ).days + 1

            average_seconds = (
                total_seconds / days_count
                if days_count > 0 else 0
            )

            max_day = max(
                totals,
                key=lambda row: row.get("total_seconds", 0) or 0,
                default=None,
            )

            if max_day and (max_day.get("total_seconds", 0) or 0) > 0:
                max_date = max_day["date"]

                if isinstance(max_date, str):
                    max_date = date.fromisoformat(max_date)

                max_day_text = (
                    f"{max_date.strftime('%d.%m')} "
                    f"({self.format_duration(max_day['total_seconds'])})"
                )
            else:
                max_day_text = "—"

            used_apps = sum(
                1 for row in app_totals
                if (row.get("total_seconds", 0) or 0) > 0
            )

            self.general_labels["total"].configure(
                text=self.format_duration(total_seconds)
            )

            self.general_labels["average"].configure(
                text=self.format_duration(average_seconds)
            )

            self.general_labels["max_day"].configure(
                text=max_day_text
            )

            self.general_labels["apps"].configure(
                text=str(used_apps)
            )

        except Exception as error:
            print(f"Ошибка общей статистики: {error}")

    # ---------------------------------------------------------
    # ТЕКУЩЕЕ ИСПОЛЬЗОВАНИЕ СЕГОДНЯ
    # ---------------------------------------------------------

    def get_today_live_results(self):
        today = date.today()

        if not db.is_day_covered(today, self.user_id):
            return {}

        rows = db.get_day_usage_rows(
            today,
            self.user_id,
        )

        live_results = {}

        for row in rows:
            if not row.get("is_enabled"):
                continue

            identifier = row.get("app_identifier")
            limit_minutes = row.get("daily_limit_minutes", 0) or 0
            used_seconds = row.get("total_seconds", 0) or 0

            if not identifier or limit_minutes <= 0:
                continue

            if used_seconds <= limit_minutes * 60:
                live_results[identifier] = config.DAILY_RESULT_MET
            else:
                live_results[identifier] = config.DAILY_RESULT_EXCEEDED

        return live_results

    # ---------------------------------------------------------
    # РЕЗУЛЬТАТЫ СОБЛЮДЕНИЯ ЛИМИТОВ
    # ---------------------------------------------------------

    def refresh_limit_statistics(self):
        try:
            results = db.get_daily_result_summary(
                self.period_start,
                self.period_end,
                self.user_id,
            )

            today = date.today()

            # Убираем сегодняшний сохранённый результат,
            # чтобы не учитывать его дважды.
            results = [
                row for row in results
                if self.normalize_date(row.get("date")) != today
            ]

            success_count = 0
            failed_count = 0

            for row in results:
                result = row.get("result")

                if result == config.DAILY_RESULT_MET:
                    success_count += 1

                elif result == config.DAILY_RESULT_EXCEEDED:
                    failed_count += 1

            # Добавляем актуальное состояние сегодняшнего дня.
            if self.period_start <= today <= self.period_end:
                live_results = self.get_today_live_results()
            else:
                live_results = {}

            for result in live_results.values():
                if result == config.DAILY_RESULT_MET:
                    success_count += 1

                elif result == config.DAILY_RESULT_EXCEEDED:
                    failed_count += 1

            processed_count = success_count + failed_count

            success_percent = (
                success_count / processed_count * 100
                if processed_count > 0 else 0
            )

            self.limit_labels["success"].configure(
                text=str(success_count)
            )

            self.limit_labels["failed"].configure(
                text=str(failed_count)
            )

            self.limit_labels["percent"].configure(
                text=f"{success_percent:.1f}%"
            )

        except Exception as error:
            print(f"Ошибка статистики лимитов: {error}")

    # ---------------------------------------------------------
    # СПИСОК ПРОГРАММ
    # ---------------------------------------------------------

    def refresh_app_list(self):
        try:
            self.apps = db.get_tracked_apps(
                user_id=self.user_id,
                only_active=False,
            )

            if not self.apps:
                self.app_menu.configure(
                    values=["Нет программ"]
                )
                self.app_menu.set("Нет программ")

                self.selected_app_identifier = None
                self.show_empty_app_statistics()
                return

            self.app_menu_values = {}
            menu_values = []

            for app in self.apps:
                identifier = app["app_identifier"]
                display_name = app["display_name"]

                label = f"{display_name} ({identifier})"

                self.app_menu_values[label] = identifier
                menu_values.append(label)

            self.app_menu.configure(values=menu_values)

            selected_label = None

            for label, identifier in self.app_menu_values.items():
                if identifier == self.selected_app_identifier:
                    selected_label = label
                    break

            if selected_label is None:
                selected_label = menu_values[0]
                self.selected_app_identifier = (
                    self.app_menu_values[selected_label]
                )

            self.app_menu.set(selected_label)
            self.refresh_selected_app_statistics()

        except Exception as error:
            print(f"Ошибка списка программ: {error}")

    def change_selected_app(self, selected_label):
        identifier = self.app_menu_values.get(selected_label)

        if identifier is None:
            return

        self.selected_app_identifier = identifier
        self.refresh_selected_app_statistics()

    # ---------------------------------------------------------
    # СТАТИСТИКА ВЫБРАННОЙ ПРОГРАММЫ
    # ---------------------------------------------------------

    def refresh_selected_app_statistics(self):
        if not self.selected_app_identifier:
            self.show_empty_app_statistics()
            return

        try:
            app = next(
                (
                    item for item in self.apps
                    if item["app_identifier"]
                    == self.selected_app_identifier
                ),
                None,
            )

            if app is None:
                self.show_empty_app_statistics()
                return

            app_totals = db.get_app_totals(
                self.period_start,
                self.period_end,
                self.user_id,
            )

            app_total_seconds = 0

            for row in app_totals:
                if (
                    row.get("app_identifier")
                    == self.selected_app_identifier
                ):
                    app_total_seconds = (
                        row.get("total_seconds", 0) or 0
                    )
                    break

            days_count = (
                self.period_end - self.period_start
            ).days + 1

            average_seconds = (
                app_total_seconds / days_count
                if days_count > 0 else 0
            )

            limit_minutes = app.get("daily_limit_minutes", 0) or 0

            limit_text = (
                f"{limit_minutes} мин."
                if limit_minutes > 0 else "—"
            )

            results = db.get_daily_result_summary(
                self.period_start,
                self.period_end,
                self.user_id,
            )

            today = date.today()

            app_results = [
                row for row in results
                if (
                    row.get("app_identifier")
                    == self.selected_app_identifier
                    and self.normalize_date(row.get("date")) != today
                )
            ]

            success_count = sum(
                1 for row in app_results
                if row.get("result") == config.DAILY_RESULT_MET
            )

            failed_count = sum(
                1 for row in app_results
                if row.get("result") == config.DAILY_RESULT_EXCEEDED
            )

            if self.period_start <= today <= self.period_end:
                live_results = self.get_today_live_results()
            else:
                live_results = {}

            current_result = live_results.get(
                self.selected_app_identifier
            )

            if current_result == config.DAILY_RESULT_MET:
                success_count += 1

            elif current_result == config.DAILY_RESULT_EXCEEDED:
                failed_count += 1

            processed_count = success_count + failed_count

            if limit_minutes > 0 and processed_count > 0:
                success_percent = (
                    success_count / processed_count * 100
                )
                percent_text = f"{success_percent:.1f}%"
            else:
                percent_text = "—"

            self.app_labels["total"].configure(
                text=self.format_duration(app_total_seconds)
            )

            self.app_labels["average"].configure(
                text=self.format_duration(average_seconds)
            )

            self.app_labels["limit"].configure(
                text=limit_text
            )

            if limit_minutes > 0:
                self.app_labels["success"].configure(
                    text=str(success_count)
                )

                self.app_labels["failed"].configure(
                    text=str(failed_count)
                )

                self.app_labels["percent"].configure(
                    text=percent_text
                )
            else:
                self.app_labels["success"].configure(text="—")
                self.app_labels["failed"].configure(text="—")
                self.app_labels["percent"].configure(text="—")

        except Exception as error:
            print(f"Ошибка статистики программы: {error}")

    # ---------------------------------------------------------
    # ПУСТАЯ СТАТИСТИКА
    # ---------------------------------------------------------

    def show_empty_app_statistics(self):
        for key in ("total", "average"):
            self.app_labels[key].configure(text="00:00:00")

        for key in ("limit", "success", "failed", "percent"):
            self.app_labels[key].configure(text="—")

    # ---------------------------------------------------------
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ---------------------------------------------------------

    @staticmethod
    def normalize_date(value):
        if isinstance(value, date):
            return value

        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError:
                return None

        return None

    @staticmethod
    def format_duration(seconds):
        seconds = int(seconds or 0)

        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
