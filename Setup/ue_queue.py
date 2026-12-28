"""FIFO admission for WLG test launches. Standard library only, including UE Python."""
import atexit
import contextlib
import ctypes
import errno
import os
from pathlib import Path
import re
import subprocess
import sys
import time

# A single background Play test reached 5.5 GiB of private committed memory.
MIN_COMMIT = 6 * 1024**3
PARENT = "WLG_UE_PARENT_TICKET"
POLL = 1.0


def directory():
    # Windows can redirect LOCALAPPDATA to a different package sandbox for
    # each command. Use the same user-writable path for Play and all QA jobs.
    base = Path.home() / ("AppData/Local/Temp" if os.name == "nt" else ".cache")
    return base / "WLG" / "UnrealQueue"


def _locked(file):
    """Try to reserve byte zero. The OS releases it even on TerminateProcess."""
    try:
        if os.name == "nt":
            import msvcrt
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError as exc:
        if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            raise
        return False


@contextlib.contextmanager
def _edit(folder):
    # Only ticket creation, inspection and cleanup need this short lock.
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "index.lock").open("a+b") as guard:
        while not _locked(guard):
            time.sleep(.04)
        yield


def _live(folder):
    tickets = []
    for path in folder.glob("*.slot"):
        with path.open("r+b") as fp:
            expired = _locked(fp)
        if expired:
            path.unlink()
        else:
            tickets.append(path.stem)
    return sorted(tickets)


def _is_editor(name):
    return bool(re.fullmatch(r"(?:UnrealEditor|WLGForest)(?:-Cmd)?(?:-Win64-\w+)?(?:-Cmd)?\.exe",
                             name, re.I))


def _previous_owner(folder):
    # A launcher already running during the migration still owns its old
    # ticket. Only inspect that ticket. Its owner handles cleanup.
    for path in folder.glob("*.slot"):
        try:
            with path.open("rb") as fp:
                if not _locked(fp):
                    return "previous queue: " + _describe(path.stem)
        except FileNotFoundError:
            continue
        except PermissionError:
            return "previous queue: " + path.name
    return ""


def _windows_gate():
    """Recognize even a detached/elevated editor, without reading command lines."""
    if os.name != "nt":
        return ""
    previous = _previous_owner(Path.home() / "AppData/Local/WLG/UnrealQueue")
    if previous:
        return previous
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                    ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                    ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
                    ("name", w.WCHAR * 260)]

    class Memory(ctypes.Structure):
        _fields_ = [("length", w.DWORD), ("load", w.DWORD),
                    ("physical", ctypes.c_uint64), ("free", ctypes.c_uint64),
                    ("limit", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("remaining", ctypes.c_uint64 * 3)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    snap = kernel.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if snap == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    handle = w.HANDLE(snap)
    try:
        item = Entry()
        item.size = ctypes.sizeof(item)
        ok = kernel.Process32FirstW(handle, ctypes.byref(item))
        while ok:
            if _is_editor(item.name):
                return f"{item.name} PID {item.pid}"
            ok = kernel.Process32NextW(handle, ctypes.byref(item))
        if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)

    memory = Memory()
    memory.length = ctypes.sizeof(memory)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError(ctypes.get_last_error())
    if memory.available < MIN_COMMIT:
        return f"available commit {memory.available / 1024**3:.1f} GiB, need {MIN_COMMIT / 1024**3:g} GiB"
    return ""


def _label(value):
    return re.sub("[^A-Za-z0-9_-]", "_", value)[:32] or "Play"


def _describe(key):
    _, pid, label = key.split(".")[-1].split("-", 2)
    return f"{label} (PID {pid})"


def _ahead(keys, key):
    # A wrapper waits for its own synchronous child. Its descendants belong
    # to the same turn, but concurrent siblings must still wait for each other.
    return [k for k in keys if k < key and not key.startswith(k + ".")]


def _jobs(keys):
    # Show each job once, using the deepest script name for nested wrappers.
    return [k for i, k in enumerate(keys)
            if i + 1 == len(keys) or not keys[i + 1].startswith(k + ".")]


@contextlib.contextmanager
def turn(label):
    folder = directory()
    with _edit(folder):
        live = _live(folder)
        parent = os.getenv(PARENT)
        prefix = parent + "." if parent in live else ""
        number = max((int(k.split(".")[-1].split("-")[0]) for k in live), default=0) + 1
        key = f"{prefix}{number:012d}-{os.getpid()}-{_label(label)}"
        path = folder / (key + ".slot")
        owner = path.open("x+b")
        if not _locked(owner):
            owner.close()
            raise RuntimeError("Cannot reserve WLG queue ticket")
    try:
        last, report_at = None, 0
        while True:
            with _edit(folder):
                live = _live(folder)
                if key not in live:
                    raise RuntimeError("WLG queue ticket lost")
                ahead = _jobs(_ahead(live, key))
            reason = f"{len(ahead)} ahead, first {_describe(ahead[0])}" if ahead else _windows_gate()
            if not reason:
                break
            if reason != last or time.monotonic() >= report_at:
                print("[WLG queue] waiting:", reason, file=sys.stderr, flush=True)
                last, report_at = reason, time.monotonic() + 30
            time.sleep(POLL)
        print("[WLG queue] starting", _describe(key), file=sys.stderr, flush=True)
        yield key
    finally:
        with _edit(folder):
            owner.close()
            path.unlink(missing_ok=True)


def hold_for_process(label):
    """For standalone QA scripts, before preparing steps, logs or level data."""
    scope = turn(label)
    key = scope.__enter__()
    atexit.register(scope.__exit__, None, None, None)
    os.environ[PARENT] = key


def main(args):
    if args == ["--status"]:
        folder = directory()
        with _edit(folder):
            keys = _live(folder)
        print("WLG queue:", " -> ".join(map(_describe, _jobs(keys))) or "empty")
        print("Windows:", _windows_gate() or ("queue reserved" if keys else "ready"))
        return 0
    if len(args) < 2 or args[0] not in ("--python", "--"):
        sys.exit("WLG-UE.cmd --status | --python SCRIPT [args] | -- EXE [args]")
    cmd = args[1:]
    label = Path(cmd[0]).stem
    if args[0] == "--python":
        cmd = [sys.executable, "-B", "-u", *cmd]
    with turn(label) as key:
        child = subprocess.Popen(cmd, env={**os.environ, PARENT: key})
        try:
            return child.wait()
        finally:
            # Do not surrender a slot while the spawned process is still alive.
            if child.poll() is None:
                child.wait()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
