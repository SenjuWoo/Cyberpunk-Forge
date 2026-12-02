"""Detect MSIX package virtualization of %LOCALAPPDATA% before writing there.

A process started by a packaged app (the Claude desktop app is MSIX package
Claude_pzs8sxrjxfjjc) can have its %LOCALAPPDATA% writes redirected into
%LOCALAPPDATA%\\Packages\\<package>\\LocalCache\\Local. Inside that app both views
merge, so an install looks fine there and is missing for every other program.

GetCurrentPackageFullName alone is not enough: an agent shell started by the app
reported "no package" (15700) and its writes were still redirected. So the check
also writes a probe file and looks for it under Packages\\*\\LocalCache\\Local.

Stdlib only and no package imports: Install.ps1 runs this file with the system
Python before the forge's venv exists. Exit 0 = safe to write, 4 = redirected.
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

APPMODEL_ERROR_NO_PACKAGE = 15700
ERROR_INSUFFICIENT_BUFFER = 122


def package_name() -> str | None:
    """The calling process's package full name, or None when it has no package identity."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    try:
        fn = ctypes.windll.kernel32.GetCurrentPackageFullName
    except AttributeError:
        return None
    fn.restype = ctypes.c_long
    fn.argtypes = [ctypes.POINTER(wintypes.UINT), ctypes.c_wchar_p]
    n = wintypes.UINT(0)
    rc = fn(ctypes.byref(n), None)
    if rc != ERROR_INSUFFICIENT_BUFFER:
        return None  # 15700 = no package identity; anything else says nothing either way
    buf = ctypes.create_unicode_buffer(max(n.value, 1))
    return buf.value if fn(ctypes.byref(n), buf) == 0 else "unknown package"


def _write(path: Path, data: bytes) -> None:
    path.write_bytes(data)


HOME_NAME = "CyberpunkForge"


def check(local: Path | None = None, package_api=package_name, write=_write) -> str | None:
    """Why the forge's writes under local would be redirected, or None when they land where they say.

    Flexible virtualization (observed on this machine): a NEW item directly under
    %LOCALAPPDATA% goes to the package cache, but writes inside a folder that
    already exists there land in place. So the probe goes where the forge writes:
    inside <local>/CyberpunkForge when it exists, else at <local> itself.
    """
    if local is None:
        if os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
            return None
        local = Path(os.environ["LOCALAPPDATA"])
    pkg = package_api()
    if pkg:
        return f"this process runs inside package {pkg}"
    parts = [p.lower() for p in local.parts]
    if "packages" in parts and "localcache" in parts:
        return f"{local} is inside a package's LocalCache"
    home = local / HOME_NAME
    where = home if home.is_dir() else local
    probe = where / f".cpforge-redirect-probe-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    rel = probe.relative_to(local).as_posix()
    try:
        write(probe, b"cpforge appdata redirect probe; safe to delete\n")
    except OSError:
        return None  # cannot write at all: the installer's own write will fail loudly
    try:
        hits = sorted((local / "Packages").glob(f"*/LocalCache/Local/{rel}"))
    except OSError:
        hits = []  # cannot look: no evidence of a redirect
    # Unlink through the path the process sees first (under redirection that removes the redirected file),
    # then any copy still visible in a package cache.
    for p in [probe] + hits:
        try:
            p.unlink()
        except OSError:
            pass
    if not hits:
        return None
    pkg = next((p for p in hits[0].parents if p.parent.name.lower() == "packages"), hits[0].parent)
    return f"writes to {where} land in {pkg}"


def message(why: str) -> str:
    return (f"Stopped before writing to AppData: {why} (MSIX package virtualization), so other programs "
            "would not see the install: run this installer from a terminal the Claude desktop app did not "
            "start (Start menu > Terminal, or the app's Terminal panel).")


def main() -> int:
    why = check()
    if why:
        print(message(why))
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
