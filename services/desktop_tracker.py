import ctypes
import re
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse
from ctypes import wintypes

import win32gui, win32process
import psutil
import uiautomation as auto

import config


@dataclass
class WindowInfo:
    process: str
    title: str
    is_browser: bool
    domain: Optional[str]
    url: Optional[str]
    timestamp: float

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD),
    ]

URL_PATTERN = re.compile(config.REGULAR_FOR_URL)

def is_browser(proc_name: str) -> bool:
    return proc_name.lower() in config.BROWSER_PROCESSES

def extract_domain(url: str) -> Optional[str]:
    if '://' not in url:
        url = 'http://' + url
    host = urlparse(url).hostname
    if not host:
        return None
    return host.removeprefix('www.')

def find_url(hwnd: int) -> Optional[str]:
    window = auto.GetForegroundControl()
    if window is None:
        return None

    for control, depth in auto.WalkControl(window, maxDepth=10):
        if control.ControlType != auto.ControlType.EditControl:
            continue
        try:
            value = control.GetValuePattern().Value.strip()
        except Exception:
            continue
        if value and URL_PATTERN.match(value):
            return extract_domain(value)
    return None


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

    if proc_name.lower() in getattr(config, 'IGNORED_PROCESSES', set()):
        return None

    browser = is_browser(proc_name)
    url = find_url(hwnd) if browser else None
    domain = extract_domain(url) if url else None


    return WindowInfo(
        process=proc_name,
        title=win32gui.GetWindowText(hwnd),
        is_browser=browser,
        domain=domain,
        url=url,
        timestamp=time.time()
    )


