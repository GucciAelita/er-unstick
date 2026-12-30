"""Find and access the game on Windows, through the Win32 API."""
import ctypes
from ctypes import wintypes as w

from common import Stop

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
INVALID = ctypes.c_void_p(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", w.DWORD),
                ("cntThreads", w.DWORD), ("th32ParentProcessID", w.DWORD),
                ("pcPriClassBase", w.LONG), ("dwFlags", w.DWORD), ("szExeFile", w.WCHAR * 260)]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", w.DWORD), ("th32ModuleID", w.DWORD), ("th32ProcessID", w.DWORD),
                ("GlblcntUsage", w.DWORD), ("ProccntUsage", w.DWORD),
                ("modBaseAddr", ctypes.c_void_p), ("modBaseSize", w.DWORD),
                ("hModule", w.HMODULE), ("szModule", w.WCHAR * 256), ("szExePath", w.WCHAR * 260)]


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", w.DWORD), ("PartitionId", w.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", w.DWORD),
                ("Protect", w.DWORD), ("Type", w.DWORD)]


def api(name, result, *args):
    f = getattr(k32, name)
    f.restype, f.argtypes = result, args
    return f


Snapshot = api("CreateToolhelp32Snapshot", w.HANDLE, w.DWORD, w.DWORD)
Process32First = api("Process32FirstW", w.BOOL, w.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
Process32Next = api("Process32NextW", w.BOOL, w.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
Module32First = api("Module32FirstW", w.BOOL, w.HANDLE, ctypes.POINTER(MODULEENTRY32W))
Module32Next = api("Module32NextW", w.BOOL, w.HANDLE, ctypes.POINTER(MODULEENTRY32W))
OpenProcess = api("OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
CloseHandle = api("CloseHandle", w.BOOL, w.HANDLE)
ReadMemory = api("ReadProcessMemory", w.BOOL, w.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                 ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t))
WriteMemory = api("WriteProcessMemory", w.BOOL, w.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t))
Query = api("VirtualQueryEx", ctypes.c_size_t, w.HANDLE, ctypes.c_void_p,
            ctypes.POINTER(MBI), ctypes.c_size_t)


def entries(flags, pid, struct_type, first, following):
    for _ in range(10):  # a module snapshot can fail briefly while DLLs load
        snap = Snapshot(flags, pid)
        if snap != INVALID:
            break
    else:
        raise Stop("Windows would not let me inspect the game. Try running as "
                   "administrator. Nothing changed.")
    try:
        entry = struct_type()
        entry.dwSize = ctypes.sizeof(entry)
        ok = first(snap, ctypes.byref(entry))
        while ok:
            yield entry
            ok = following(snap, ctypes.byref(entry))
    finally:
        CloseHandle(snap)


class Game:
    def __init__(self, pid):
        self.pid, self.handle = pid, None
        self.loaded = {
            m.szModule.lower(): m.modBaseAddr
            for m in entries(0x8 | 0x10, pid, MODULEENTRY32W, Module32First, Module32Next)}
        if not self.loaded:
            raise Stop("Could not list the game's modules. Nothing changed.")

    def modules(self):
        return "\n".join(self.loaded)

    def base(self):
        return self.loaded.get("eldenring.exe")

    def open(self, writable):
        access = 0x0400 | 0x0010  # query information, read memory
        if writable:
            access |= 0x0020 | 0x0008  # write memory, memory operation
        self.handle = OpenProcess(access, False, self.pid)
        if not self.handle:
            raise Stop("Windows refused access to the game. Try running as "
                       "administrator. Nothing changed.")

    def readable(self, start, end):
        addr, info = start, MBI()
        while addr < end and Query(self.handle, addr, ctypes.byref(info), ctypes.sizeof(info)):
            lo = info.BaseAddress or 0
            hi = lo + info.RegionSize
            # committed, and neither no-access (0x01) nor guard (0x100)
            if info.State == 0x1000 and not info.Protect & 0x101:
                yield max(lo, start), min(hi, end)
            addr = hi

    def pread(self, addr, size):
        buffer, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
        if not ReadMemory(self.handle, addr, buffer, size, ctypes.byref(done)):
            return b""
        return buffer.raw[:done.value]

    def pwrite(self, addr, data):
        done = ctypes.c_size_t()
        WriteMemory(self.handle, addr, data, len(data), ctypes.byref(done))
        return done.value


def find_game():
    for p in entries(0x2, 0, PROCESSENTRY32W, Process32First, Process32Next):
        if p.szExeFile.lower() == "eldenring.exe":
            return Game(p.th32ProcessID)
    raise Stop("Elden Ring is not running. Nothing changed.")
