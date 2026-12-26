"""Runs a command that starts other processes. At its time limit all of them end, not only the command:
subprocess.run(timeout=...) kills only the command, and the others go on writing into its directories."""

import json
import os
import signal
import subprocess
import sys
import time


WINDOWS = sys.platform == "win32"


class TimeLimit(Exception):
    """The command reached its time limit and was ended with everything it had started."""

    def __init__(self, command, limit, stdout, stderr, running):
        self.stdout, self.stderr, self.running = stdout, stderr, running
        super().__init__(f"{' '.join(command)} was not finished after {limit:g} s")


class WindowsTree:
    """The processes of a job object. What the command starts belongs to it as well; the command itself is
    assigned right after its start, before it can have started anything."""

    def __init__(self, command, **options):
        import ctypes
        from ctypes import wintypes

        class ProcessIds(ctypes.Structure):
            _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * 4096)]

        self.ctypes, self.ProcessIds = ctypes, ProcessIds
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self.kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                          wintypes.DWORD, ctypes.c_void_p]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.job = self.kernel.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        self.process = subprocess.Popen(command, **options)
        if not self.kernel.AssignProcessToJobObject(self.job, int(self.process._handle)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.process.kill()
            raise error

    def ids(self):
        found = self.ProcessIds()
        job_object_basic_process_id_list = 3
        if not self.kernel.QueryInformationJobObject(self.job, job_object_basic_process_id_list,
                                                     self.ctypes.byref(found), self.ctypes.sizeof(found), None):
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return list(found.ids[:found.listed])

    def commands(self):
        ids = set(self.ids())
        query = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
                 "Get-CimInstance Win32_Process | Select-Object ProcessId, Name, CommandLine | ConvertTo-Json")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", query], capture_output=True,
                             encoding="utf-8", errors="replace", timeout=60).stdout
        return [p["CommandLine"] or p["Name"] for p in json.loads(out) if p["ProcessId"] in ids]

    def end(self):
        # The job no longer lists a process that is still ending and has its files open: wait for each one
        synchronize = 0x100000
        processes = [self.kernel.OpenProcess(synchronize, False, pid) for pid in self.ids()]
        self.kernel.TerminateJobObject(self.job, 1)
        for handle in filter(None, processes):
            self.kernel.WaitForSingleObject(handle, 60_000)
            self.kernel.CloseHandle(handle)

    def close(self):
        self.kernel.CloseHandle(self.job)


class PosixTree:
    """The processes of a process group."""

    def __init__(self, command, **options):
        self.process = subprocess.Popen(command, start_new_session=True, **options)

    def rows(self):
        out = subprocess.run(["ps", "-eo", "pgid=,pid=,stat=,args="], capture_output=True, encoding="utf-8",
                             errors="replace", timeout=60).stdout
        rows = [line.split(None, 3) for line in out.splitlines()]
        # Z: the process has ended; Zl: only its first thread, the others may still be writing
        return [r for r in rows if len(r) == 4 and r[0] == str(self.process.pid)
                and not (r[2].startswith("Z") and "l" not in r[2])]

    def commands(self):
        return [r[3] for r in self.rows()]

    def end(self):
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        end = time.monotonic() + 60
        while self.rows() and time.monotonic() < end:
            time.sleep(0.1)

    def close(self):
        pass


def run_tree(command, *, cwd, env, limit):
    """Exit code, stdout and stderr of the command, or TimeLimit with its output so far and the command
    lines of the processes that were still running. No process of the command is left after TimeLimit."""
    tree = (WindowsTree if WINDOWS else PosixTree)(
        command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace")
    process = tree.process
    try:
        try:
            out, err = process.communicate(timeout=limit)
            return process.returncode, out, err
        except subprocess.TimeoutExpired:
            try:
                running = tree.commands()
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                running = [f"(unknown: {error})"]
            tree.end()
            out, err = process.communicate(timeout=60)
            raise TimeLimit(command, limit, out, err, running) from None
        except BaseException:
            tree.end()
            process.wait(timeout=60)
            raise
    finally:
        tree.close()
