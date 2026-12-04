"""Own only this app's child processes; never kill by global process name."""
import ctypes
from ctypes import wintypes
import os
import subprocess
import uuid


def hidden_options():
    if os.name != 'nt':
        return {}
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0
    return {'creationflags': subprocess.CREATE_NO_WINDOW, 'startupinfo': info}


class Basic(ctypes.Structure):
    _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                ('flags', wintypes.DWORD), ('min_ws', ctypes.c_size_t), ('max_ws', ctypes.c_size_t),
                ('active', wintypes.DWORD), ('affinity', ctypes.c_size_t),
                ('priority', wintypes.DWORD), ('scheduling', wintypes.DWORD)]


class IO(ctypes.Structure):
    _fields_ = [(k, ctypes.c_ulonglong) for k in ('r', 'w', 'o', 'rb', 'wb', 'ob')]


class Extended(ctypes.Structure):
    _fields_ = [('basic', Basic), ('io', IO), ('pm', ctypes.c_size_t), ('jm', ctypes.c_size_t),
                ('pp', ctypes.c_size_t), ('pj', ctypes.c_size_t)]


def kernel():
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.OpenJobObjectW.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    return k


class Job:
    def __init__(self):
        self.name = 'Local\\SiyuanTranscriber-' + uuid.uuid4().hex
        self.handle = None
        if os.name == 'nt':
            k = kernel()
            self.handle = k.CreateJobObjectW(None, self.name)
            limits = Extended()
            limits.basic.flags = 0x2000
            if not self.handle or not k.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                self.close()
                raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            kernel().CloseHandle(self.handle)
            self.handle = None

    def __del__(self):
        self.close()


def join_job(name):
    if os.name != 'nt':
        return
    k = kernel()
    handle = k.OpenJobObjectW(0x0001, False, name)  # ASSIGN_PROCESS only
    if not handle:
        raise RuntimeError('任务控制器已退出，已拒绝启动后台任务。')
    try:
        if not k.AssignProcessToJobObject(handle, k.GetCurrentProcess()):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(handle)  # Controller is the sole owner; its exit kills this tree.


def popen(args, **kwargs):
    kwargs.update(hidden_options())
    kwargs.setdefault('stdin', subprocess.DEVNULL)
    return subprocess.Popen(args, **kwargs)
