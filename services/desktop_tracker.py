import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Optional

import psutil
import win32gui
import win32process

import config


@dataclass
class WindowInfo:
    process: str
    title: str
    timestamp: float


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD),
    ]


def get_idle_seconds() -> float:
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)

    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0

    millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
    return millis / 1000.0


def get_active_window() -> Optional[WindowInfo]:

    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None

    _, pid = win32process.GetWindowThreadProcessId(hwnd)

    try:
        proc_name = psutil.Process(pid).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None

    if proc_name.casefold() in {
        name.casefold() for name in getattr(config, 'IGNORED_PROCESSES', set())
    }:
        return None

    return WindowInfo(
        process=proc_name,
        title=win32gui.GetWindowText(hwnd),
        timestamp=time.time(),
    )
