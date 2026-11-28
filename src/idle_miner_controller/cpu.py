from __future__ import annotations

import ctypes
import sys


class CpuSampler:
    def __init__(self) -> None:
        self._previous: tuple[int, int] | None = None

    def sample_percent(self) -> float | None:
        current = self._read_counters()
        previous = self._previous
        self._previous = current
        if previous is None:
            return None
        total_delta = current[0] - previous[0]
        idle_delta = current[1] - previous[1]
        if total_delta <= 0:
            return None
        return max(0.0, min(100.0, 100.0 * (total_delta - idle_delta) / total_delta))

    @staticmethod
    def _read_counters() -> tuple[int, int]:
        if sys.platform.startswith("linux"):
            try:
                with open("/proc/stat", "r", encoding="ascii") as stat_file:
                    line = stat_file.readline()
            except OSError as exc:
                raise RuntimeError(f"Cannot read /proc/stat: {exc}") from exc
            fields = [int(value) for value in line.split()[1:]]
            if len(fields) < 5:
                raise RuntimeError("Unexpected /proc/stat CPU counters")
            # guest and guest_nice are already included in user and nice.
            values = fields[:8]
            total = sum(values)
            idle = values[3] + values[4]
            return total, idle
        if sys.platform == "win32":
            return _windows_cpu_counters()
        raise RuntimeError("CPU sampling is supported on Linux and Windows only")


if sys.platform == "win32":
    class _FileTime(ctypes.Structure):
        _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_uint32)]


    def _filetime_value(value: _FileTime) -> int:
        return (int(value.high) << 32) | int(value.low)


    def _windows_cpu_counters() -> tuple[int, int]:
        idle = _FileTime()
        kernel = _FileTime()
        user = _FileTime()
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetSystemTimes.argtypes = [
            ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime),
        ]
        kernel32.GetSystemTimes.restype = ctypes.c_bool
        if not kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise RuntimeError("GetSystemTimes failed")
        idle_value = _filetime_value(idle)
        total = _filetime_value(kernel) + _filetime_value(user)
        return total, idle_value
else:
    def _windows_cpu_counters() -> tuple[int, int]:
        raise RuntimeError("Windows CPU sampling is unavailable on this platform")
