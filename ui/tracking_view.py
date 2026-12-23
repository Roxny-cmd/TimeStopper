import customtkinter as ctk
from tkinter import messagebox, filedialog
from pathlib import Path
from datetime import date

import config
from database import db
from services.programs import list_running_processes
from services.daily_reset import format_duration
from utils.helpers import calculate_time


class TrackingView(ctk.CTkFrame):

    def __init__(self, parent, colors, user_id=None, tracker=None):
        super().__init__(
            parent,
            fg_color="transparent",
            corner_radius=0
        )

        self.colors = colors
        self.user_id = user_id
        self.tracker = tracker

        self.running = True
        self.app_cards = {}

        self.pack(fill="both", expand=True)

        self.create_interface()
        self.update_tracking()

    def create_interface(self):

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(15, 20))

        ctk.CTkLabel(
            header,
            text="ОТСЛЕЖИВАНИЕ",
            font=("Consolas", 34, "bold"),
            text_color=self.colors["white"]
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            header,
            text="● МОНИТОРИНГ АКТИВЕН",
            font=("Consolas", 13, "bold"),
            text_color="#70D69B"
        )
        self.status_label.pack(side="right", padx=10)

        self.create_current_app()
        self.create_apps_section()

    def create_current_app(self):

        frame = ctk.CTkFrame(
            self,
            fg_color=self.colors["panel"],
            corner_radius=0
        )
        frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(
            frame,
            text="ТЕКУЩЕЕ / ПОСЛЕДНЕЕ ПРИЛОЖЕНИЕ",
            font=("Consolas", 15, "bold"),
            text_color=self.colors["muted"]
        ).pack(anchor="w", padx=20, pady=(15, 5))

        self.current_app_label = ctk.CTkLabel(
            frame,
            text="Ожидание...",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        )
        self.current_app_label.pack(anchor="w", padx=20, pady=5)

        self.current_process_label = ctk.CTkLabel(
            frame,
            text="",
            font=("Consolas", 13),
            text_color=self.colors["muted"]
        )
        self.current_process_label.pack(anchor="w", padx=20)

        self.current_time_label = ctk.CTkLabel(
            frame,
            text="00:00:00",
            font=("Consolas", 38, "bold"),
            text_color=self.colors["blue"]
        )
        self.current_time_label.pack(anchor="w", padx=20, pady=(10, 0))

        self.current_info_label = ctk.CTkLabel(
            frame,
            text="Время использования сегодня",
            font=("Consolas", 12),
            text_color=self.colors["muted"]
        )
        self.current_info_label.pack(
            anchor="w",
            padx=20,
            pady=(0, 15)
        )

    def create_apps_section(self):

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 10))

        ctk.CTkLabel(
            header,
            text="ОТСЛЕЖИВАЕМЫЕ ПРОГРАММЫ",
            font=("Consolas", 18, "bold"),
            text_color=self.colors["white"]
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="+ ДОБАВИТЬ",
            width=150,
            height=38,
            fg_color=self.colors["blue"],
            hover_color=self.colors["blue_hover"],
            text_color="#FFFFFF",
            corner_radius=0,
            font=("Consolas", 13, "bold"),
            command=self.add_app
        ).pack(side="right")

        ctk.CTkButton(
            header,
            text="КОНВЕРТЕР ВРЕМЕНИ",
            width=190,
            height=38,
            fg_color=self.colors["purple"],
            hover_color=self.colors["blue_hover"],
            text_color="#FFFFFF",
            corner_radius=0,
            font=("Consolas", 12, "bold"),
            command=self.open_time_converter
        ).pack(side="right", padx=(0, 10))

        self.apps_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=self.colors["purple"],
            scrollbar_button_hover_color=self.colors["blue_hover"],
            scrollbar_fg_color=self.colors["background"]
        )

        self.apps_frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=(0, 15)
        )

        self.refresh_apps()

    def open_time_converter(self):

        dialog = ctk.CTkToplevel(self)

        dialog.title("Конвертер времени")
        dialog.geometry("420x300")
        dialog.resizable(False, False)

        dialog.configure(
            fg_color=self.colors["background"]
        )

        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text="КОНВЕРТЕР ВРЕМЕНИ",
            font=("Consolas", 22, "bold"),
            text_color=self.colors["white"]
        ).pack(pady=(25, 20))

        time_entry = ctk.CTkEntry(
            dialog,
            width=300,
            height=42,
            corner_radius=0,
            fg_color=self.colors["panel"],
            border_color=self.colors["purple"],
            text_color=self.colors["white"],
            font=("Consolas", 16),
            placeholder_text="Введи значение"
        )
        time_entry.pack()

        unit_menu = ctk.CTkOptionMenu(
            dialog,
            values=["Минуты", "Часы"],
            width=300,
            height=40,
            corner_radius=0,
            fg_color=self.colors["blue"],
            button_color=self.colors["blue"],
            button_hover_color=self.colors["blue_hover"],
            font=("Consolas", 16)
        )
        unit_menu.pack(pady=(18, 0))

        result_label = ctk.CTkLabel(
            dialog,
            text="Результат",
            font=("Consolas", 16, "bold"),
            text_color=self.colors["purple"]
        )
        result_label.pack(pady=(10, 10))

        def convert():

            value = time_entry.get().strip().replace(",", ".")

            try:
                number = float(value)

                if number <= 0:
                    raise ValueError

            except ValueError:
                messagebox.showerror(
                    "Ошибка",
                    "Введи положительное число.",
                    parent=dialog
                )
                return

            unit = unit_menu.get()

            if unit == "Минуты":
                result = calculate_time("minutes", number)
                result_label.configure(text=f"{result:.2f} часа")
            else:
                result = calculate_time("hours", number)
                result_label.configure(text=f"{result:.2f} минут")

        ctk.CTkButton(
            dialog,
            text="ПЕРЕВЕСТИ",
            width=300,
            height=42,
            corner_radius=0,
            fg_color=self.colors["purple"],
            hover_color=self.colors["blue_hover"],
            font=("Consolas", 14, "bold"),
            command=convert
        ).pack(pady=(5, 15))

        time_entry.focus()

    def refresh_apps(self):

        if not self.running:
            return

        for widget in self.apps_frame.winfo_children():
            widget.destroy()

        self.app_cards.clear()

        apps = db.get_tracked_apps(
            user_id=self.user_id,
            only_active=False
        )

        apps = sorted(apps, key=lambda app: app["id"], reverse=True)

        usage = db.get_daily_usage(
            date.today(),
            user_id=self.user_id,
            only_configured=True
        )

        if not apps:
            ctk.CTkLabel(
                self.apps_frame,
                text=(
                    "Пока нет отслеживаемых программ.\n"
                    "Нажми «Добавить», чтобы выбрать программу."
                ),
                font=("Consolas", 14),
                text_color=self.colors["muted"]
            ).pack(pady=30)

            return

        for app in apps:
            app_usage = usage.get(app["app_identifier"], {})
            self.create_app_card(app, app_usage)

    def create_app_card(self, app, usage):

        card = ctk.CTkFrame(
            self.apps_frame,
            fg_color=self.colors["panel"],
            corner_radius=0
        )
        card.pack(fill="x", pady=6)

        top = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        top.pack(fill="x", padx=15, pady=(12, 5))

        name_label = ctk.CTkLabel(
            top,
            text=app["display_name"],
            font=("Consolas", 17, "bold"),
            text_color=self.colors["white"]
        )
        name_label.pack(side="left")

        state_label = ctk.CTkLabel(
            top,
            text="",
            font=("Consolas", 11, "bold")
        )
        state_label.pack(side="right")

        ctk.CTkLabel(
            card,
            text=app["app_identifier"],
            font=("Consolas", 12),
            text_color=self.colors["muted"]
        ).pack(anchor="w", padx=15)

        progress = ctk.CTkProgressBar(
            card,
            height=10,
            corner_radius=0,
            fg_color=self.colors["background"]
        )
        progress.pack(fill="x", padx=15, pady=10)

        info = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        info.pack(fill="x", padx=15, pady=(0, 10))

        used_label = ctk.CTkLabel(
            info,
            text="",
            font=("Consolas", 12),
            text_color=self.colors["white"]
        )
        used_label.pack(side="left")

        limit_label = ctk.CTkLabel(
            info,
            text="",
            font=("Consolas", 12),
            text_color=self.colors["muted"]
        )
        limit_label.pack(side="right")

        buttons = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        buttons.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkButton(
            buttons,
            text="ИЗМЕНИТЬ ЛИМИТ",
            width=145,
            height=32,
            corner_radius=0,
            fg_color=self.colors["blue"],
            hover_color=self.colors["blue_hover"],
            font=("Consolas", 11),
            command=lambda a=app: self.edit_limit(a)
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            buttons,
            text="ОТКЛЮЧИТЬ" if app["is_enabled"] else "ВКЛЮЧИТЬ",
            width=120,
            height=32,
            corner_radius=0,
            fg_color="#45458C",
            hover_color="#5757A5",
            font=("Consolas", 11),
            command=lambda a=app: self.toggle_app(a)
        ).pack(side="left")

        ctk.CTkButton(
            buttons,
            text="ПЕРЕИМЕНОВАТЬ",
            width=145,
            height=32,
            corner_radius=0,
            fg_color="#7655DB",
            hover_color="#896BEB",
            font=("Consolas", 11),
            command=lambda a=app: self.rename_app(a)
        ).pack(side="left", padx=(8, 8))

        ctk.CTkButton(
            buttons,
            text="УДАЛИТЬ",
            width=90,
            height=32,
            corner_radius=0,
            fg_color="#B83F55",
            hover_color="#D94D65",
            font=("Consolas", 11),
            command=lambda a=app: self.delete_app(a)
        ).pack(side="left")

        self.app_cards[app["id"]] = {
            "used_label": used_label,
            "limit_label": limit_label,
            "progress": progress,
            "state_label": state_label,
            "app": app
        }

        self.update_single_app_card(
            app,
            usage.get("seconds", 0)
        )

    def update_single_app_card(self, app, used_seconds):

        card = self.app_cards.get(app["id"])

        if not card:
            return

        limit_seconds = app["daily_limit_minutes"] * 60

        percent = min(
            used_seconds / limit_seconds * 100,
            100
        ) if limit_seconds > 0 else 0

        card["used_label"].configure(
            text=f"Использовано: {format_duration(used_seconds)}"
        )

        card["limit_label"].configure(
            text=(
                f"Лимит: {app['daily_limit_minutes']} мин. "
                f"({percent:.0f}%)"
            )
        )

        card["progress"].set(percent / 100)

        if percent >= 100:
            progress_color = "#F05B72"
        elif percent >= 75:
            progress_color = "#E9B44C"
        else:
            progress_color = self.colors["blue"]

        card["progress"].configure(
            progress_color=progress_color
        )

        card["state_label"].configure(
            text="ВКЛЮЧЕНО" if app["is_enabled"] else "ОТКЛЮЧЕНО",
            text_color=(
                "#70D69B"
                if app["is_enabled"]
                else "#FF7777"
            )
        )

    def update_app_cards(self):

        if not self.running or self.tracker is None:
            return

        totals = self.tracker.get_all()

        for app_id, card in self.app_cards.items():
            app = card["app"]
            identifier = app["app_identifier"]

            seconds = totals.get(identifier, 0)

            self.update_single_app_card(
                app,
                seconds
            )

    def add_app(self):

        processes = list_running_processes()

        existing = {
            app["app_identifier"].casefold()
            for app in db.get_tracked_apps(
                user_id=self.user_id,
                only_active=False
            )
        }

        available = [
            process for process in processes
            if process["app_identifier"].casefold() not in existing
        ]

        dialog = ctk.CTkToplevel(self)
        dialog.title("Добавить программу")
        dialog.geometry("500x560")
        dialog.resizable(False, False)
        dialog.configure(fg_color=self.colors["background"])
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        selected_app = {"info": None}

        ctk.CTkLabel(
            dialog,
            text="ДОБАВИТЬ ПРОГРАММУ",
            font=("Consolas", 21, "bold"),
            text_color=self.colors["white"]
        ).pack(pady=(20, 12))

        ctk.CTkLabel(
            dialog,
            text="1. ЗАПУЩЕННЫЕ ПРОГРАММЫ",
            font=("Consolas", 13, "bold"),
            text_color=self.colors["muted"]
        ).pack(anchor="w", padx=55, pady=(8, 5))

        options = {
            process["app_identifier"]: process
            for process in available
        }

        if available:
            initial_identifier = available[0]["app_identifier"]
            selected_app["info"] = available[0]
            menu_values = list(options.keys())
        else:
            initial_identifier = "Нет доступных программ"
            menu_values = [initial_identifier]

        selected_process = ctk.StringVar(
            value=initial_identifier
        )

        menu = ctk.CTkOptionMenu(
            dialog,
            values=menu_values,
            variable=selected_process,
            width=350,
            height=40,
            corner_radius=0,
            fg_color=self.colors["blue"],
            button_color=self.colors["blue"],
            font=("Consolas", 12),
            state="normal" if available else "disabled"
        )
        menu.pack(pady=5)

        ctk.CTkLabel(
            dialog,
            text="2. ИЛИ ВЫБЕРИ EXE-ФАЙЛ НА КОМПЬЮТЕРЕ",
            font=("Consolas", 13, "bold"),
            text_color=self.colors["muted"]
        ).pack(anchor="w", padx=55, pady=(18, 8))

        selected_path_label = ctk.CTkLabel(
            dialog,
            text="Файл не выбран",
            font=("Consolas", 11),
            text_color=self.colors["muted"],
            wraplength=340
        )
        selected_path_label.pack(pady=(0, 5))

        def update_name(value):

            if value not in options:
                return

            selected_app["info"] = options[value]

            name_entry.delete(0, "end")
            name_entry.insert(0, options[value]["display_name"])

            selected_path_label.configure(
                text="Выбрана запущенная программа"
            )

        menu.configure(command=update_name)

        def browse_executable():

            file_path = filedialog.askopenfilename(
                parent=dialog,
                title="Выбери программу",
                filetypes=[
                    ("Программы Windows", "*.exe"),
                    ("Все файлы", "*.*")
                ]
            )

            if not file_path:
                return

            path = Path(file_path)

            if not path.is_file() or path.suffix.casefold() != ".exe":
                messagebox.showerror(
                    "Ошибка",
                    "Выбери существующий EXE-файл.",
                    parent=dialog
                )
                return

            identifier = path.name.casefold()

            if identifier in {
                name.casefold()
                for name in config.IGNORED_PROCESSES
            }:
                messagebox.showerror(
                    "Ошибка",
                    "Эта программа находится в списке исключений.",
                    parent=dialog
                )
                return

            if identifier in existing:
                messagebox.showerror(
                    "Ошибка",
                    "Эта программа уже добавлена.",
                    parent=dialog
                )
                return

            app_info = {
                "app_identifier": identifier,
                "display_name": path.stem,
                "pid": None
            }

            selected_app["info"] = app_info

            name_entry.delete(0, "end")
            name_entry.insert(0, path.stem)

            if identifier not in options:
                options[identifier] = app_info
                menu.configure(
                    values=list(options.keys()),
                    state="normal"
                )

            selected_process.set(identifier)
            menu.set(identifier)

            selected_path_label.configure(text=str(path))

        ctk.CTkButton(
            dialog,
            text="ОБЗОР",
            width=350,
            height=38,
            corner_radius=0,
            fg_color="#45458C",
            hover_color="#5757A5",
            font=("Consolas", 13, "bold"),
            command=browse_executable
        ).pack(pady=5)

        ctk.CTkLabel(
            dialog,
            text="Название программы:",
            text_color=self.colors["white"],
            font=("Consolas", 13)
        ).pack(pady=(15, 5))

        name_entry = ctk.CTkEntry(
            dialog,
            width=350,
            height=38,
            corner_radius=0,
            fg_color="#191936",
            border_color="#45458C",
            text_color="#FFFFFF",
            font=("Consolas", 13)
        )
        name_entry.pack()

        if available:
            name_entry.insert(0, available[0]["display_name"])

        ctk.CTkLabel(
            dialog,
            text="Дневной лимит (минуты):",
            text_color=self.colors["white"],
            font=("Consolas", 13)
        ).pack(pady=(15, 5))

        limit_entry = ctk.CTkEntry(
            dialog,
            width=350,
            height=38,
            corner_radius=0,
            fg_color="#191936",
            border_color="#45458C",
            text_color="#FFFFFF",
            font=("Consolas", 13),
            placeholder_text="Например, 120"
        )
        limit_entry.pack()

        def save():

            app_info = selected_app["info"]

            if app_info is None:
                messagebox.showerror(
                    "Ошибка",
                    "Сначала выбери программу или EXE-файл.",
                    parent=dialog
                )
                return

            identifier = app_info["app_identifier"]
            display_name = name_entry.get().strip()

            if not display_name:
                messagebox.showerror(
                    "Ошибка",
                    "Введи название программы.",
                    parent=dialog
                )
                return

            if identifier.casefold() in existing:
                messagebox.showerror(
                    "Ошибка",
                    "Эта программа уже добавлена.",
                    parent=dialog
                )
                return

            try:
                limit = int(limit_entry.get())

                if limit <= 0:
                    raise ValueError

            except ValueError:
                messagebox.showerror(
                    "Ошибка",
                    "Лимит должен быть положительным целым числом.",
                    parent=dialog
                )
                return

            try:
                db.configure_tracked_app(
                    app_identifier=identifier,
                    display_name=display_name,
                    daily_limit_minutes=limit,
                    user_id=self.user_id,
                    is_enabled=True
                )

                dialog.grab_release()
                dialog.destroy()

                self.refresh_apps()

            except Exception as error:
                messagebox.showerror(
                    "Ошибка",
                    f"Не удалось добавить программу:\n{error}",
                    parent=dialog
                )

        ctk.CTkButton(
            dialog,
            text="ДОБАВИТЬ",
            width=350,
            height=42,
            corner_radius=0,
            fg_color=self.colors["blue"],
            hover_color=self.colors["blue_hover"],
            font=("Consolas", 14, "bold"),
            command=save
        ).pack(pady=18)

    def rename_app(self, app):

        dialog = ctk.CTkInputDialog(
            text="Введи новое название программы:",
            title="Переименовать программу"
        )

        new_name = dialog.get_input()

        if new_name is None:
            return

        new_name = new_name.strip()

        if not new_name:
            messagebox.showerror(
                "Ошибка",
                "Название программы не может быть пустым."
            )
            return

        try:
            db.configure_tracked_app(
                app_identifier=app["app_identifier"],
                display_name=new_name,
                daily_limit_minutes=app["daily_limit_minutes"],
                user_id=self.user_id,
                is_enabled=app["is_enabled"]
            )

            self.refresh_apps()

        except Exception as error:
            messagebox.showerror(
                "Ошибка",
                f"Не удалось переименовать программу:\n{error}"
            )

    def delete_app(self, app):

        answer = messagebox.askyesno(
            "Удаление программы",
            (
                f"Ты действительно хочешь удалить "
                f"«{app['display_name']}»?\n\n"
                "Это действие нельзя отменить."
            )
        )

        if not answer:
            return

        try:
            deleted = db.delete_tracked_app(
                app_identifier=app["app_identifier"],
                user_id=self.user_id
            )

            if deleted:
                self.refresh_apps()

                messagebox.showinfo(
                    "Успешно",
                    f"Программа «{app['display_name']}» удалена."
                )
            else:
                messagebox.showerror(
                    "Ошибка",
                    "Программа не найдена в базе данных."
                )

        except Exception as error:
            messagebox.showerror(
                "Ошибка",
                f"Не удалось удалить программу:\n{error}"
            )

    def edit_limit(self, app):

        dialog = ctk.CTkInputDialog(
            text="Новый дневной лимит в минутах:",
            title="Изменить лимит"
        )

        value = dialog.get_input()

        if value is None:
            return

        try:
            limit = int(value)

            if limit <= 0:
                raise ValueError

            db.configure_tracked_app(
                app_identifier=app["app_identifier"],
                display_name=app["display_name"],
                daily_limit_minutes=limit,
                user_id=self.user_id,
                is_enabled=app["is_enabled"]
            )

            self.refresh_apps()

        except ValueError:
            messagebox.showerror(
                "Ошибка",
                "Лимит должен быть положительным целым числом."
            )

        except Exception as error:
            messagebox.showerror(
                "Ошибка",
                f"Не удалось изменить лимит:\n{error}"
            )

    def toggle_app(self, app):

        try:
            db.set_tracked_app_enabled(
                app["app_identifier"],
                not app["is_enabled"],
                user_id=self.user_id
            )

            self.refresh_apps()

        except Exception as error:
            messagebox.showerror(
                "Ошибка",
                f"Не удалось изменить состояние программы:\n{error}"
            )

    def get_last_used_app(self):

        saved_sessions = db.get_usage_sessions(
            date.today(),
            user_id=self.user_id
        )

        if not saved_sessions:
            return None

        latest_session = max(
            saved_sessions,
            key=lambda row: row.get("started_at") or date.min
        )

        return latest_session.get("app_identifier")

    def update_tracking(self):

        if not self.running:
            return

        if self.tracker is None:
            self.current_app_label.configure(
                text="Трекер не запущен"
            )
            return

        try:
            totals = self.tracker.get_all()
            current_key = self.tracker._current_key

            is_current = (
                current_key is not None
                and current_key in totals
            )

            if not is_current:
                current_key = self.get_last_used_app()

            if current_key and current_key in totals:

                seconds = totals[current_key]

                saved_data = self.tracker.sessions.get(
                    current_key,
                    {}
                )

                app_info = next(
                    (
                        card["app"]
                        for card in self.app_cards.values()
                        if card["app"]["app_identifier"] == current_key
                    ),
                    None
                )

                display_name = (
                    app_info["display_name"]
                    if app_info
                    else saved_data.get("title") or current_key
                )

                process_name = (
                    saved_data.get("process") or current_key
                )

                self.current_app_label.configure(
                    text=display_name
                )

                self.current_process_label.configure(
                    text=f"Программа: {process_name}"
                )

                self.current_time_label.configure(
                    text=format_duration(seconds)
                )

                self.current_info_label.configure(
                    text=(
                        "Время использования сегодня"
                        if is_current
                        else "Последняя использованная программа сегодня"
                    )
                )

            else:

                self.current_app_label.configure(
                    text="Пока нет данных"
                )

                self.current_process_label.configure(
                    text="Запусти отслеживаемую программу"
                )

                self.current_time_label.configure(
                    text="00:00:00"
                )

                self.current_info_label.configure(
                    text="Здесь появится последняя программа и её время"
                )

            self.update_app_cards()

        except Exception as error:
            print("Ошибка обновления интерфейса:", error)

        if self.running:
            self.after(1000, self.update_tracking)

    def destroy(self):

        self.running = False
        super().destroy()
