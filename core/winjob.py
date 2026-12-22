"""Windows job objects: a started program and everything it starts, as one thing that can be ended at once.

Windows itself ends the programs of a job when its last handle closes, which happens however the app ends (also when it
crashes or is ended in Task Manager). Only ``core.proc`` uses this, for ffmpeg, ffprobe, yt-dlp and the like. Programs that
must outlive the app (the update helper, a restarted copy) are started elsewhere and are never in a job. Windows only.
"""
from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes

CREATE_SUSPENDED = 0x00000004
_KILL_ON_CLOSE = 0x00002000             # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
_EXTENDED_LIMITS = 9                    # JobObjectExtendedLimitInformation


class _BasicLimits(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [('Basic', _BasicLimits), ('IoInfo', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
                ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                ('PeakJobMemoryUsed', ctypes.c_size_t)]


if os.name == 'nt':                     # the start check imports every module, also on a Mac
    _kernel = ctypes.WinDLL('kernel32')
    _kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _kernel.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _ntdll = ctypes.WinDLL('ntdll')
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    _ntdll.NtResumeProcess.restype = ctypes.c_long


def resume(process) -> bool:
    """Let a program started with CREATE_SUSPENDED run."""
    return _ntdll.NtResumeProcess(int(process._handle)) >= 0


class Job:
    """One program and everything it starts. The lock keeps ``kill`` (Cancel) off a handle ``release`` just closed."""

    def __init__(self, handle):
        self._handle = handle
        self._lock = threading.Lock()
        self._killed = False

    @classmethod
    def new(cls) -> Job | None:
        """None if Windows refuses (the caller then manages without)."""
        handle = _kernel.CreateJobObjectW(None, None)
        if not handle:
            return None
        job = cls(handle)
        if not job._limit(_KILL_ON_CLOSE):
            job.release()
            return None
        return job

    def _limit(self, flags: int) -> bool:
        limits = _ExtendedLimits()
        limits.Basic.LimitFlags = flags
        return bool(_kernel.SetInformationJobObject(self._handle, _EXTENDED_LIMITS, ctypes.byref(limits),
                                                    ctypes.sizeof(limits)))

    def add(self, process) -> bool:
        return bool(_kernel.AssignProcessToJobObject(self._handle, int(process._handle)))

    def kill(self) -> bool:
        """End every program in the job at once. False if that is not possible (released already, refused)."""
        with self._lock:
            if self._handle is None or not _kernel.TerminateJobObject(self._handle, 1):
                return False
            self._killed = True
            return True

    def release(self):
        """The program has ended: let go of the job. What it left running on purpose keeps running, unless the job was
        killed (then closing it also ends anything that was being started at that very moment)."""
        with self._lock:
            if self._handle is None:
                return
            if not self._killed:
                self._limit(0)
            _kernel.CloseHandle(self._handle)
            self._handle = None
