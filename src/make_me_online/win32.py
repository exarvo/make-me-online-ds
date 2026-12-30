"""All Win32 calls used by the app."""

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

from make_me_online.usage import Usage


class MouseInput(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    )


class InputUnion(ctypes.Union):
    # MouseInput is the largest member of the real union, so the size is right.
    _fields_ = (("mi", MouseInput),)


class Input(ctypes.Structure):
    _fields_ = (("type", wintypes.DWORD), ("data", InputUnion))


class LastInputInfo(ctypes.Structure):
    _fields_ = (("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD))


class WindowsDesktop:
    """Reads idle time, moves the cursor and controls sleep."""

    _INPUT_MOUSE = 0
    _MOUSEEVENTF_MOVE = 0x0001
    _ES_CONTINUOUS = 0x80000000
    _ES_SYSTEM_REQUIRED = 0x00000001
    _ES_DISPLAY_REQUIRED = 0x00000002
    _MOVE_STEPS = 8
    _STEP_DELAY_SECONDS = 0.012
    _TURNAROUND_SECONDS = 0.05

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.SendInput.argtypes = (
            wintypes.UINT,
            ctypes.POINTER(Input),
            ctypes.c_int,
        )
        self._user32.SendInput.restype = wintypes.UINT
        self._user32.GetLastInputInfo.argtypes = (ctypes.POINTER(LastInputInfo),)
        self._user32.GetLastInputInfo.restype = wintypes.BOOL
        self._user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
        self._user32.GetCursorPos.restype = wintypes.BOOL
        self._user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
        self._user32.SetCursorPos.restype = wintypes.BOOL

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.GetTickCount.argtypes = ()
        self._kernel32.GetTickCount.restype = wintypes.DWORD
        self._kernel32.SetThreadExecutionState.argtypes = (wintypes.DWORD,)
        self._kernel32.SetThreadExecutionState.restype = wintypes.DWORD

    def idle_seconds(self) -> float:
        info = LastInputInfo(cbSize=ctypes.sizeof(LastInputInfo))
        if not self._user32.GetLastInputInfo(ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        # Both values are 32-bit and wrap after about 49.7 days.
        return ((self._kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000

    def nudge(self, dx: int, dy: int) -> None:
        """Glide the cursor out and back smoothly unless the user moves it."""
        origin = self._cursor_position()
        self._glide(dx, dy)
        moved = self._cursor_position()
        if moved == origin:
            # In a screen corner the first direction may be blocked.
            self._glide(-dx, -dy)
            moved = self._cursor_position()
        time.sleep(self._TURNAROUND_SECONDS)
        if self._cursor_position() != moved:
            return
        self._glide(origin[0] - moved[0], origin[1] - moved[1])
        if not self._user32.SetCursorPos(*origin):
            raise ctypes.WinError(ctypes.get_last_error())

    def set_keep_awake(self, enabled: bool) -> None:
        flags = self._ES_CONTINUOUS
        if enabled:
            flags |= self._ES_SYSTEM_REQUIRED | self._ES_DISPLAY_REQUIRED
        if not self._kernel32.SetThreadExecutionState(flags):
            raise OSError("SetThreadExecutionState failed")

    def _cursor_position(self) -> tuple[int, int]:
        point = wintypes.POINT()
        if not self._user32.GetCursorPos(ctypes.byref(point)):
            raise ctypes.WinError(ctypes.get_last_error())
        return point.x, point.y

    def _glide(self, dx: int, dy: int) -> None:
        """Split a move into short steps so the pointer glides naturally."""
        sent_x = 0
        sent_y = 0
        for step in range(1, self._MOVE_STEPS + 1):
            target_x = round(dx * step / self._MOVE_STEPS)
            target_y = round(dy * step / self._MOVE_STEPS)
            step_x = target_x - sent_x
            step_y = target_y - sent_y
            if step_x or step_y:
                self._send_move(step_x, step_y)
                sent_x = target_x
                sent_y = target_y
            time.sleep(self._STEP_DELAY_SECONDS)

    def _send_move(self, dx: int, dy: int) -> None:
        mouse = MouseInput(dx=dx, dy=dy, dwFlags=self._MOUSEEVENTF_MOVE)
        event = Input(type=self._INPUT_MOUSE, data=InputUnion(mi=mouse))
        if self._user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())


class InstanceLock:
    """A named lock that stops two copies running. Windows frees it on exit."""

    _ERROR_ALREADY_EXISTS = 183

    def __init__(self, name: str) -> None:
        self._name = name
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateMutexW.argtypes = (
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        )
        self._kernel32.CreateMutexW.restype = wintypes.HANDLE

    def acquire(self) -> bool:
        """Return False if another copy is running."""
        handle = self._kernel32.CreateMutexW(None, False, self._name)
        error = ctypes.get_last_error()
        if not handle:
            raise ctypes.WinError(error)
        return error != self._ERROR_ALREADY_EXISTS


class MessageBox:
    """Shows messages before the tray icon exists."""

    _MB_ICONINFORMATION = 0x40

    def __init__(self, title: str) -> None:
        self._title = title
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.MessageBoxW.argtypes = (
            wintypes.HWND,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.UINT,
        )
        self._user32.MessageBoxW.restype = ctypes.c_int

    def show(self, text: str) -> None:
        self._user32.MessageBoxW(None, text, self._title, self._MB_ICONINFORMATION)


class ProcessEntry(ctypes.Structure):
    _fields_ = (
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    )


class ProcessMemoryCounters(ctypes.Structure):
    _fields_ = (
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    )


@dataclass(frozen=True, slots=True)
class ProcessInfo:
    process_id: int
    parent_id: int
    name: str


class ProcessList:
    """Finds running processes."""

    _TH32CS_SNAPPROCESS = 0x00000002
    _INVALID_HANDLE = ctypes.c_void_p(-1).value

    def __init__(self) -> None:
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateToolhelp32Snapshot.argtypes = (
            wintypes.DWORD,
            wintypes.DWORD,
        )
        self._kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        for function in (self._kernel32.Process32FirstW, self._kernel32.Process32NextW):
            function.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
            function.restype = wintypes.BOOL
        self._kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    def named(self, name: str) -> list[int]:
        return [
            process.process_id
            for process in self._read()
            if process.name.lower() == name.lower()
        ]

    def children(self, process_id: int) -> list[int]:
        return [
            process.process_id
            for process in self._read()
            if process.parent_id == process_id
        ]

    def with_launcher(self, process_id: int) -> list[int]:
        """Return the process and, for a one-file .exe, the launcher above it."""
        processes = {process.process_id: process for process in self._read()}
        process = processes[process_id]
        parent = processes.get(process.parent_id)
        if parent and parent.name.lower() == process.name.lower():
            return [parent.process_id, process_id]
        return [process_id]

    def _read(self) -> list[ProcessInfo]:
        snapshot = self._kernel32.CreateToolhelp32Snapshot(self._TH32CS_SNAPPROCESS, 0)
        if snapshot == self._INVALID_HANDLE:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = ProcessEntry(dwSize=ctypes.sizeof(ProcessEntry))
            processes = []
            more = self._kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                processes.append(
                    ProcessInfo(
                        entry.th32ProcessID, entry.th32ParentProcessID, entry.szExeFile
                    )
                )
                more = self._kernel32.Process32NextW(snapshot, ctypes.byref(entry))
            return processes
        finally:
            self._kernel32.CloseHandle(snapshot)


class ProcessGroup:
    """Reads the combined CPU and memory use of some processes."""

    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    # Windows reports CPU time in units of 100 nanoseconds.
    _TICKS_PER_SECOND = 10_000_000

    def __init__(self, process_ids: list[int]) -> None:
        self._process_ids = process_ids
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        self._kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel32.GetProcessTimes.argtypes = (
            wintypes.HANDLE,
            *[ctypes.POINTER(wintypes.FILETIME)] * 4,
        )
        self._kernel32.GetProcessTimes.restype = wintypes.BOOL
        self._kernel32.QueryProcessCycleTime.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_ulonglong),
        )
        self._kernel32.QueryProcessCycleTime.restype = wintypes.BOOL
        self._kernel32.K32GetProcessMemoryInfo.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD,
        )
        self._kernel32.K32GetProcessMemoryInfo.restype = wintypes.BOOL

    def read(self) -> Usage:
        readings = [self._read_one(process_id) for process_id in self._process_ids]
        return Usage(
            processes=len(readings),
            cpu_seconds=sum(reading.cpu_seconds for reading in readings),
            cpu_cycles=sum(reading.cpu_cycles for reading in readings),
            private_bytes=sum(reading.private_bytes for reading in readings),
            working_set_bytes=sum(reading.working_set_bytes for reading in readings),
        )

    def _read_one(self, process_id: int) -> Usage:
        handle = self._kernel32.OpenProcess(
            self._PROCESS_QUERY_LIMITED_INFORMATION, False, process_id
        )
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
            cycles = ctypes.c_ulonglong()
            memory = ProcessMemoryCounters(cb=ctypes.sizeof(ProcessMemoryCounters))
            if not (
                self._kernel32.GetProcessTimes(
                    handle,
                    ctypes.byref(created),
                    ctypes.byref(exited),
                    ctypes.byref(kernel),
                    ctypes.byref(user),
                )
                and self._kernel32.QueryProcessCycleTime(handle, ctypes.byref(cycles))
                and self._kernel32.K32GetProcessMemoryInfo(
                    handle, ctypes.byref(memory), memory.cb
                )
            ):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self._kernel32.CloseHandle(handle)
        return Usage(
            processes=1,
            cpu_seconds=self._seconds(kernel) + self._seconds(user),
            cpu_cycles=cycles.value,
            private_bytes=memory.PrivateUsage,
            working_set_bytes=memory.WorkingSetSize,
        )

    def _seconds(self, value: wintypes.FILETIME) -> float:
        ticks = (value.dwHighDateTime << 32) | value.dwLowDateTime
        return ticks / self._TICKS_PER_SECOND
