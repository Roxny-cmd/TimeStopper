"""Список программ, доступных для выбора пользователем.

Для настройки лимитов нужен перечень запущенных процессов с понятными
именами: системные процессы могут называться непонятно, поэтому
приложение показывает и имя файла, и подпись окна.
"""

from typing import Optional

import psutil

import config


def list_running_processes() -> list[dict]:
    """Запущенные процессы, пригодные для отслеживания.

    Возвращает уникальные имена процессов в нижнем регистре с одним
    примером заголовка окна. Служебные процессы исключаются.
    """
    ignored = {name.casefold() for name in config.IGNORED_PROCESSES}
    found: dict[str, dict] = {}

    for process in psutil.process_iter(["pid", "name"]):
        try:
            name = process.info.get("name") or ""
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if not name:
            continue

        identifier = name.casefold()
        if identifier in ignored or identifier in found:
            continue

        found[identifier] = {
            'app_identifier': identifier,
            'display_name': name,
            'pid': process.info.get("pid"),
        }

    return sorted(found.values(), key=lambda item: item['app_identifier'])


def describe_process(app_identifier: str) -> Optional[dict]:
    """Проверяет, запущен ли процесс, и возвращает сведения о нём."""
    identifier = app_identifier.strip().casefold()
    if not identifier:
        return None

    for process in psutil.process_iter(["pid", "name"]):
        try:
            name = process.info.get("name") or ""
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if name.casefold() == identifier:
            return {
                'app_identifier': identifier,
                'display_name': name,
                'pid': process.info.get("pid"),
            }
    return None


def is_ignored_process(app_identifier: str) -> bool:
    return app_identifier.strip().casefold() in {
        name.casefold() for name in config.IGNORED_PROCESSES
    }