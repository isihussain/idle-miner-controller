from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys


class ActivityUnavailable(RuntimeError):
    pass


def idle_seconds() -> float:
    if sys.platform == "win32":
        return _windows_idle_seconds()
    if sys.platform.startswith("linux"):
        return _x11_idle_seconds()
    if sys.platform == "darwin":
        return _macos_idle_seconds()
    raise ActivityUnavailable("Desktop input detection is supported on Windows, macOS, and Linux/X11 only")


def _macos_idle_seconds() -> float:
    """Return seconds since the last keyboard, mouse, or tablet event on macOS."""
    try:
        core_graphics = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        seconds_since_event = core_graphics.CGEventSourceSecondsSinceLastEventType
        seconds_since_event.argtypes = [ctypes.c_int, ctypes.c_uint32]
        seconds_since_event.restype = ctypes.c_double
        # kCGEventSourceStateCombinedSessionState and kCGAnyInputEventType.
        idle_for = float(seconds_since_event(0, 0xFFFFFFFF))
    except (AttributeError, OSError) as exc:
        raise ActivityUnavailable(f"Could not read macOS input idle time: {exc}") from exc
    if idle_for < 0:
        raise ActivityUnavailable("macOS returned an invalid input idle time")
    return idle_for


def _windows_idle_seconds() -> float:
    class LastInputInfo(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    info = LastInputInfo()
    info.cbSize = ctypes.sizeof(info)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LastInputInfo)]
    user32.GetLastInputInfo.restype = ctypes.c_bool
    kernel32.GetTickCount.restype = ctypes.c_uint32
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        raise ActivityUnavailable("GetLastInputInfo failed")
    current_tick = int(kernel32.GetTickCount()) & 0xFFFFFFFF
    elapsed_ms = (current_tick - int(info.dwTime)) & 0xFFFFFFFF
    return elapsed_ms / 1000.0


def _x11_idle_seconds() -> float:
    if not os.environ.get("DISPLAY"):
        if os.environ.get("WAYLAND_DISPLAY"):
            raise ActivityUnavailable("Wayland desktop idle detection is not implemented; choose server mode or an X11 session")
        raise ActivityUnavailable("No X11 DISPLAY is available; use server mode on headless Linux")
    executable = shutil.which("xprintidle")
    if not executable:
        raise ActivityUnavailable("Linux desktop mode requires the xprintidle command")
    try:
        result = subprocess.run(
            [executable],
            check=True,
            capture_output=True,
            text=True,
            timeout=1.0,
        )
        return int(result.stdout.strip()) / 1000.0
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ActivityUnavailable(f"Could not read X11 idle time: {exc}") from exc
