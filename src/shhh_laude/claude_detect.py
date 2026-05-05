from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Optional

from .backend import Stream

MAX_PARENT_WALK = 20


def is_claude_stream(
    stream: Stream,
    proc_root: Path = Path("/proc"),
    read_text: Optional[Callable[[Path], str]] = None,
    readlink: Optional[Callable[[Path], str]] = None,
) -> bool:
    if (stream.binary or "") == "claude":
        return True
    if "claude" in (stream.app or "").lower():
        return True
    if stream.pid is None:
        return False
    return _walk_chain_matches_claude(stream.pid, proc_root, read_text, readlink)


def _walk_chain_matches_claude(
    pid: int,
    proc_root: Path,
    read_text: Optional[Callable[[Path], str]],
    readlink: Optional[Callable[[Path], str]],
) -> bool:
    text_reader = read_text or _read_text_default
    link_reader = readlink or _readlink_default
    current = pid
    for _ in range(MAX_PARENT_WALK):
        if current <= 1:
            return False
        info = _read_proc(current, proc_root, text_reader, link_reader)
        if info is None:
            return False
        if _matches_claude(*info):
            return True
        current = info[3]
    return False


def _matches_claude(comm: str, exe: str, cmdline: str, _ppid: int) -> bool:
    if comm == "claude":
        return True
    if exe:
        base = os.path.basename(exe)
        if base == "claude":
            return True
        if "/claude/" in exe or "/claude-code/" in exe:
            return True
    if "claude" in cmdline.lower() and comm in {"node", "sh", "bash", "zsh", "dash"}:
        return True
    return False


def _read_proc(
    pid: int,
    proc_root: Path,
    text_reader: Callable[[Path], str],
    link_reader: Callable[[Path], str],
):
    try:
        comm = text_reader(proc_root / str(pid) / "comm").strip()
        cmdline_raw = text_reader(proc_root / str(pid) / "cmdline")
        cmdline = cmdline_raw.replace("\x00", " ").strip()
        status = text_reader(proc_root / str(pid) / "status")
    except (FileNotFoundError, PermissionError, OSError):
        return None

    try:
        exe = link_reader(proc_root / str(pid) / "exe")
    except (FileNotFoundError, PermissionError, OSError):
        exe = ""

    ppid = 0
    for line in status.splitlines():
        if line.startswith("PPid:"):
            try:
                ppid = int(line.split()[1])
            except (IndexError, ValueError):
                ppid = 0
            break
    return comm, exe, cmdline, ppid


def _read_text_default(path: Path) -> str:
    return path.read_text()


def _readlink_default(path: Path) -> str:
    return os.readlink(path)
