"""Kernel-enforced isolation for the generated-test worker: Linux Landlock via ctypes (no root, no extra package).

Landlock denies every file access that is not on an allow-list, so /proc/<pid>/environ of the parent (or of any other
process of the same user), ~/.ssh and the repository are unreachable. Where the kernel supports it, it also denies TCP
bind/connect and signals/abstract sockets to processes outside the worker. It is NOT a full sandbox: see the chapter."""
from __future__ import annotations

import ctypes
import os
import platform
import struct
import sys
from contextlib import contextmanager

_SYS_CREATE, _SYS_ADD_RULE, _SYS_RESTRICT = 444, 445, 446   # same numbers on x86-64 and arm64
_PR_GET_DUMPABLE, _PR_SET_DUMPABLE, _PR_SET_NO_NEW_PRIVS = 3, 4, 38
_EXEC, _WRITE_FILE, _READ_FILE, _READ_DIR = 1 << 0, 1 << 1, 1 << 2, 1 << 3
_FS_ALL_V3 = (1 << 15) - 1   # every filesystem right up to TRUNCATE (ABI 3)
_FILE_RIGHTS = _EXEC | _WRITE_FILE | _READ_FILE | (1 << 14)   # rights that may be attached to a non-directory
_NET_TCP = 0b11   # bind + connect (ABI 4)
_SCOPES = 0b11    # abstract unix sockets + signals to outside processes (ABI 6)

_libc = ctypes.CDLL(None, use_errno=True) if sys.platform == "linux" else None


def landlock_abi() -> int:
    """0 when Landlock is unavailable (old kernel, disabled LSM, non-Linux, unknown architecture)."""
    if _libc is None or platform.machine() not in ("x86_64", "aarch64"):
        return 0
    return max(_libc.syscall(_SYS_CREATE, None, 0, 1), 0)   # flags=1 asks for the ABI version


def build_ruleset(read_only: list[str], read_write: list[str]) -> int:
    """Return a ruleset fd that allows only these paths. Everything else (fs, TCP, outside signals) is denied."""
    abi = landlock_abi()
    attr = struct.pack("QQQ", _FS_ALL_V3, _NET_TCP if abi >= 4 else 0, _SCOPES if abi >= 6 else 0)
    fd = _libc.syscall(_SYS_CREATE, attr, 8 if abi < 4 else 16 if abi < 6 else 24, 0)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset failed")
    for paths, rights in ((read_only, _EXEC | _READ_FILE | _READ_DIR), (read_write, _FS_ALL_V3)):
        for path in paths:
            if not os.path.exists(path):
                continue
            allowed = rights if os.path.isdir(path) else rights & _FILE_RIGHTS
            parent = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                if _libc.syscall(_SYS_ADD_RULE, fd, 1, struct.pack("=Qi", allowed, parent), 0) != 0:
                    raise OSError(ctypes.get_errno(), f"landlock_add_rule failed for {path}")
            finally:
                os.close(parent)
    return fd


def enforce(ruleset_fd: int) -> None:
    """Call in the child (preexec_fn) right before exec. Irreversible for that process and its children."""
    if _libc.prctl(_PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 or _libc.syscall(_SYS_RESTRICT, ruleset_fd, 0) != 0:
        raise OSError(ctypes.get_errno(), "landlock_restrict_self failed")


@contextmanager
def parent_undumpable():
    """While active, same-user processes cannot read this process's /proc/<pid>/environ or ptrace it (defence in depth)."""
    if _libc is None:
        yield
        return
    before = _libc.prctl(_PR_GET_DUMPABLE, 0, 0, 0, 0)
    _libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)
    try:
        yield
    finally:
        _libc.prctl(_PR_SET_DUMPABLE, max(before, 0), 0, 0, 0)
