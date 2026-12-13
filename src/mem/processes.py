"""A snapshot of every process the user can see, with its memory and the CPU it used during a
short sample, which tells idle processes from busy ones."""

import ctypes
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import assert_never, final

import psutil

from mem.model import Proc
from mem.platforms import Platform


def snapshot(sample_seconds: float, platform: Platform) -> list[Proc]:
    """Every process, with cpu set to what it used over sample_seconds."""
    memory = _memory_reader(platform)
    before = _cpu_seconds()
    time.sleep(sample_seconds)
    procs: list[Proc] = []
    for process in psutil.process_iter():
        try:
            proc = _proc(process, before, memory, platform)
        except psutil.NoSuchProcess:  # it ended while it was being read
            continue
        if proc is not None:
            procs.append(proc)
    return procs


def _proc(
    process: psutil.Process,
    before: dict[int, float],
    memory: Callable[[int], int | None],
    platform: Platform,
) -> Proc | None:
    """The process as a Proc, or None when its memory can't be read. A detail that isn't ours to
    read is left empty."""
    pid = process.pid
    with process.oneshot():
        memory_info = _readable(process.memory_info)
        if memory_info is None:
            return None
        cpu = _cpu_total(process)
        cwd = _readable(process.cwd)
        return Proc(
            pid=pid,
            ppid=_readable(process.ppid) or 0,
            name=_readable(process.name) or "",
            exe=_readable(process.exe) or "",
            cmdline=_readable(process.cmdline) or [],
            cwd=Path(cwd) if cwd else None,
            memory=memory(pid) or memory_info.rss,
            started=_readable(process.create_time) or 0.0,
            cpu=max(0.0, cpu - before.get(pid, cpu)),
            username=_readable(process.username) or "",
            container=_container(pid, platform),
        )


def _readable[T](read: Callable[[], T]) -> T | None:
    """What read gives, or None when the process isn't ours to read or is a zombie."""
    try:
        return read()
    except (psutil.AccessDenied, psutil.ZombieProcess):
        return None


def _cpu_seconds() -> dict[int, float]:
    seconds: dict[int, float] = {}
    for process in psutil.process_iter():
        try:
            seconds[process.pid] = _cpu_total(process)
        except psutil.NoSuchProcess:
            continue
    return seconds


def _cpu_total(process: psutil.Process) -> float:
    times = _readable(process.cpu_times)
    return times.user + times.system if times else 0.0


def _memory_reader(platform: Platform) -> Callable[[int], int | None]:
    """What reads a process's memory on platform: the bytes stopping it would free, as near as
    the OS says, or None when it isn't ours to read."""
    match platform:
        case Platform.MAC:
            libsystem = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
            return lambda pid: _footprint(libsystem, pid)
        case Platform.LINUX:
            return _pss
        case _:
            assert_never(platform)


@final
class _RusageInfoV0(ctypes.Structure):
    """macOS's rusage_info_v0, which proc_pid_rusage fills."""

    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("user_time", ctypes.c_uint64),
        ("system_time", ctypes.c_uint64),
        ("pkg_idle_wkups", ctypes.c_uint64),
        ("interrupt_wkups", ctypes.c_uint64),
        ("pageins", ctypes.c_uint64),
        ("wired_size", ctypes.c_uint64),
        ("resident_size", ctypes.c_uint64),
        ("phys_footprint", ctypes.c_uint64),
        ("proc_start_abstime", ctypes.c_uint64),
        ("proc_exit_abstime", ctypes.c_uint64),
    ]


def _footprint(libsystem: ctypes.CDLL, pid: int) -> int | None:
    """The process's footprint on macOS, as Activity Monitor's Memory column shows it, or None
    when it isn't ours to read."""
    info = _RusageInfoV0()
    if libsystem.proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
        return None
    footprint = ctypes.c_uint64.from_buffer(info, _RusageInfoV0.phys_footprint.offset)
    return footprint.value


def _pss(pid: int) -> int | None:
    """The process's proportional set size on Linux: its private memory and its share of what
    it shares, or None when it isn't ours to read."""
    try:
        text = Path(f"/proc/{pid}/smaps_rollup").read_text()
    except OSError:
        return None
    match = re.search(r"^Pss:\s+(\d+) kB", text, flags=re.MULTILINE)
    return int(match[1]) * 1024 if match else None


def _container(pid: int, platform: Platform) -> str | None:
    """The Docker container a process runs in. On macOS containers run in a VM, never as host
    processes."""
    match platform:
        case Platform.MAC:
            return None
        case Platform.LINUX:
            try:
                text = Path(f"/proc/{pid}/cgroup").read_text()
            except OSError:
                return None
            return container_id(text)
        case _:
            assert_never(platform)


def container_id(cgroup: str) -> str | None:
    """The Docker container a Linux process runs in, from its /proc/<pid>/cgroup."""
    match = re.search(r"docker[-/]([0-9a-f]{64})", cgroup)
    return match[1] if match else None
