"""Run one redscript compile through scc_lib.dll's C API, in its own process.

Started by redscript.compile_scripts as `python -I scc_child.py <request.json>`;
prints one JSON line. Imports nothing from cpforge so `-I` keeps it isolated.

Why not scc.exe: the redscript 1.0 scc.exe never turns off its modal
"REDscript error" box, so every failed compile stops on a dialog, and it has no
usable -outputCacheFile (ignored; from 1.0.6 its value is taken as the cache file). The C API has settings_disable_error_popup (redscript 0.5.28+).
Signatures: crates/scc/capi/include/scc.h in the redscript repository.

The "REDscript migration" OK/Cancel box of 1.0.0 to 1.0.5 has no switch (migration.rs) and,
on OK, rewrites scripts in place; 1.0.6 leaves it out when the error popup is off. So the compile runs on a private desktop the
user never sees, and a watcher thread answers that box with Cancel: nothing is
rewritten and the compiler goes on to report its normal diagnostics.
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import time
from ctypes import c_char_p, c_size_t, c_void_p, wintypes

WM_COMMAND, IDOK, IDCANCEL = 0x0111, 1, 2
GENERIC_ALL = 0x10000000


class Desktop:
    """A hidden desktop for this process's dialogs, plus a thread that answers them."""

    def __init__(self):
        self.dialogs: list[str] = []
        self.handle = None
        self._stop = threading.Event()
        if os.name != "nt":
            return
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.CreateDesktopW.restype = wintypes.HANDLE
        u.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, c_void_p, wintypes.DWORD,
                                     wintypes.DWORD, c_void_p]
        u.SetThreadDesktop.argtypes = [wintypes.HANDLE]
        self.user32 = u
        h = u.CreateDesktopW(f"cpforge-scc-{os.getpid()}", None, None, 0, GENERIC_ALL, None)
        # The calling thread owns no window yet, so it may switch desktops; if not, dialogs stay visible
        # but are still answered below.
        if h and u.SetThreadDesktop(h):
            self.handle = h
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        u = self.user32
        if self.handle:
            u.SetThreadDesktop(self.handle)
        pid = os.getpid()
        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def visit(hwnd, _):
            owner = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value != pid:
                return True
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hwnd, buf, 256)
            title = buf.value
            if title.startswith("REDscript"):
                if title not in self.dialogs:
                    self.dialogs.append(title)
                # Cancel declines a migration; the error box (if it ever shows) only has OK.
                u.PostMessageW(hwnd, WM_COMMAND, IDCANCEL if "migration" in title.lower() else IDOK, 0)
            return True

        cb = proc(visit)
        while not self._stop.is_set():
            if self.handle:
                u.EnumDesktopWindows(self.handle, cb, 0)
            else:
                u.EnumWindows(cb, 0)
            time.sleep(0.1)

    def stop(self):
        self._stop.set()


def _fn(lib, name, restype, argtypes):
    f = getattr(lib, name, None)
    if f is None:
        return None
    f.restype = restype
    f.argtypes = argtypes
    return f


def run(req: dict) -> dict:
    lib = ctypes.CDLL(req["lib"])
    api = {
        "settings_new": _fn(lib, "scc_settings_new", c_void_p, [c_char_p]),
        "set_custom_cache_file": _fn(lib, "scc_settings_set_custom_cache_file", None, [c_void_p, c_char_p]),
        "set_output_cache_file": _fn(lib, "scc_settings_set_output_cache_file", None, [c_void_p, c_char_p]),
        "add_script_path": _fn(lib, "scc_settings_add_script_path", None, [c_void_p, c_char_p]),
        "disable_error_popup": _fn(lib, "scc_settings_disable_error_popup", None, [c_void_p]),
        "compile": _fn(lib, "scc_compile", c_void_p, [c_void_p]),
        "get_success": _fn(lib, "scc_get_success", c_void_p, [c_void_p]),
        "copy_error": _fn(lib, "scc_copy_error", c_size_t, [c_void_p, c_void_p, c_size_t]),
        "free_result": _fn(lib, "scc_free_result", None, [c_void_p]),
    }
    missing = [k for k, v in api.items() if v is None and k != "set_output_cache_file"]
    if missing:
        # Without disable_error_popup (pre-0.5.28) a failure would block on a dialog: refuse instead.
        return {"ran": False, "missing_exports": missing}

    enc = lambda p: str(p).encode("utf-8")
    settings = api["settings_new"](enc(req["r6"]))
    api["disable_error_popup"](settings)
    api["set_custom_cache_file"](settings, enc(req["cache"]))
    output_set = False
    if api["set_output_cache_file"] is not None:
        api["set_output_cache_file"](settings, enc(req["output"]))
        output_set = True
    for p in req.get("paths", []):
        api["add_script_path"](settings, enc(p))
    result = api["compile"](settings)  # consumes settings
    try:
        ok = bool(api["get_success"](result))
        error = None
        if not ok:
            # A zero-size call returns 0, not the needed size: use a fixed buffer (truncated on overflow).
            buf = ctypes.create_string_buffer(65536)
            api["copy_error"](result, buf, len(buf))
            error = buf.value.decode("utf-8", "replace")
    finally:
        api["free_result"](result)
    return {"ran": True, "ok": ok, "error": error, "output_set": output_set}


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as f:
        req = json.load(f)
    desk = Desktop()
    try:
        res = run(req)
    except OSError as e:
        res = {"ran": False, "load_error": str(e)}
    desk.stop()
    res["dialogs_answered"] = desk.dialogs
    res["hidden_desktop"] = bool(desk.handle)
    # Leading newline: library output without a trailing newline cannot merge into the JSON line.
    print("\n" + json.dumps(res), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
