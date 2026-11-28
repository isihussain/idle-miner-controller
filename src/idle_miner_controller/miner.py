from __future__ import annotations

import ctypes
import logging
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from .config import Config


LOG = logging.getLogger(__name__)


class MinerProcess:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.process: subprocess.Popen[bytes] | None = None
        self._log_file = None
        self._job_handle = None

    def is_running(self) -> bool:
        if self.process is None:
            return False
        exit_code = self.process.poll()
        if exit_code is None:
            return True
        LOG.warning("XMRig exited with code %s", exit_code)
        self.process = None
        self._close_job()
        self._close_log()
        return False

    def start(self) -> None:
        if self.is_running():
            return
        if not self.config.xmrig_executable.is_file():
            raise RuntimeError(f"XMRig executable not found: {self.config.xmrig_executable}")
        if not self.config.xmrig_config.is_file():
            raise RuntimeError(f"XMRig config not found: {self.config.xmrig_config}")

        self.config.log_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._log_file = self.config.log_path.open("ab")
            logical_cpus = os.cpu_count() or 1
            thread_limit = max(1, logical_cpus * self.config.cpu_threads_hint_percent // 100)
            args = [
                str(self.config.xmrig_executable),
                "--config",
                str(self.config.xmrig_config),
                f"--threads={thread_limit}",
                f"--cpu-max-threads-hint={self.config.cpu_threads_hint_percent}",
                "--cpu-priority=0",
                "--no-color",
            ]
            if sys.platform == "darwin":
                args.append("--pause-on-battery")
            flags = 0
            if sys.platform == "win32":
                flags = subprocess.CREATE_NEW_PROCESS_GROUP
                self._job_handle = _create_kill_on_close_job()
            self.process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=self._log_file,
                stderr=subprocess.STDOUT,
                close_fds=True,
                creationflags=flags,
                start_new_session=(sys.platform != "win32"),
            )
            if self._job_handle is not None:
                if not _assign_to_job(self._job_handle, self.process):
                    self.process.terminate()
                    self.process.wait(timeout=5)
                    raise RuntimeError("Could not attach XMRig to the Windows kill-on-close Job Object")
        except Exception:
            self._close_job()
            self._close_log()
            raise
        LOG.info(
            "Started XMRig (pid=%s, thread limit=%s/%s logical CPUs)",
            self.process.pid,
            thread_limit,
            logical_cpus,
        )

    def stop(self) -> None:
        process = self.process
        if process is None:
            self._close_job()
            self._close_log()
            return
        if process.poll() is None:
            try:
                if sys.platform == "win32":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                elif sys.platform == "darwin":
                    # The tested XMRig ARM64 build faults while handling shutdown signals.
                    process.kill()
                else:
                    process.terminate()
                process.wait(timeout=5)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                LOG.warning("XMRig did not stop gracefully; terminating it")
                process.kill()
                process.wait(timeout=5)
        LOG.info("Stopped XMRig")
        self.process = None
        self._close_job()
        self._close_log()

    def _close_log(self) -> None:
        if self._log_file is not None:
            self._log_file.close()
            self._log_file = None

    def _close_job(self) -> None:
        if self._job_handle is not None:
            _close_job(self._job_handle)
            self._job_handle = None


def _create_kill_on_close_job():
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    kernel32.SetInformationJobObject.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
    ]
    kernel32.SetInformationJobObject.restype = ctypes.c_bool
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_bool
    handle = kernel32.CreateJobObjectW(None, None)
    if not handle:
        raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
        )]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    info = ExtendedLimitInformation()
    info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
        error = ctypes.get_last_error()
        kernel32.CloseHandle(handle)
        raise OSError(error, "SetInformationJobObject failed")
    return handle


def _assign_to_job(handle, process: subprocess.Popen[bytes]) -> bool:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.AssignProcessToJobObject.restype = ctypes.c_bool
    return bool(kernel32.AssignProcessToJobObject(handle, ctypes.c_void_p(int(process._handle))))


def _close_job(handle) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_bool
    kernel32.CloseHandle(handle)
