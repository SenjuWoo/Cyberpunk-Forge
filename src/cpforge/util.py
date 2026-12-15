"""Small shared helpers: hashing, paths, file versions, JSON output."""
from __future__ import annotations

import functools
import json
import os
import struct
import sys
import zlib
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = PKG_DIR / "knowledge"
TEMPLATES_DIR = PKG_DIR / "templates"
BS = "\\"


class ForgeError(Exception):
    """An expected failure with a named cause and a fix. Exit code 2."""

    def __init__(self, message: str, fix: str = "", code: int = 2):
        super().__init__(message)
        self.fix = fix
        self.code = code


@functools.lru_cache(maxsize=8)
def _resolve_home(env_home: str, local: str, profile: str) -> tuple[Path, dict]:
    if env_home:
        return Path(env_home), {"status": "ok", "source": "CPFORGE_HOME"}
    if os.name == "nt" and local:
        from . import appdata_guard
        home = Path(local) / appdata_guard.HOME_NAME
        try:
            stale = any((Path(local) / "Packages").glob(f"*/LocalCache/Local/{appdata_guard.HOME_NAME}"))
        except OSError:
            stale = False
        if home.is_dir() and not stale:
            # Writes inside a folder that already exists in AppData land in place, even from a
            # process the Claude desktop app (MSIX) started: no probe needed. (A copy left in a
            # package cache would merge into this view, so then the probe decides.)
            return home, {"status": "ok", "source": "LOCALAPPDATA"}
        try:
            why = appdata_guard.check(Path(local)) if Path(local).is_dir() else None
        except Exception:  # any failure of the check is no evidence; never break every command
            why = None
        if why and profile:
            # Creating the home from here would put it in the package's private cache, where no
            # other program sees it. Use a folder everyone sees until Install.ps1 creates the real one.
            return Path(profile) / ".cyberpunk-forge", {
                "status": "fallback", "reason": why, "appdata_home": str(home),
                "fix": "run Install.ps1 from a terminal the Claude desktop app did not start; "
                       "cpforge then uses " + str(home)}
        return home, {"status": "ok", "source": "LOCALAPPDATA"}
    return Path.home() / ".cache" / "cyberpunk-forge", {"status": "ok", "source": "home"}


def _home_key() -> tuple[str, str, str]:
    e = os.environ
    return e.get("CPFORGE_HOME", ""), e.get("LOCALAPPDATA", ""), e.get("USERPROFILE", "")


def home_dir() -> Path:
    """Where the forge keeps caches and indexes. Never inside the game folder."""
    return _resolve_home(*_home_key())[0]


def home_status() -> dict:
    """How home_dir() was chosen: ok, or fallback (with reason and fix) under AppData redirection."""
    return dict(_resolve_home(*_home_key())[1])


def pick(value, paths: str):
    """The part of a result named by dotted paths (`game.version`, `errors.0.code`); several, comma-separated.

    One path gives the value itself, several give {path: value}. A path that does not
    exist is a named failure that lists what the level it stopped at does hold.
    """
    def one(path: str):
        cur = value
        walked: list[str] = []
        for seg in path.split("."):
            if isinstance(cur, dict) and seg in cur:
                cur = cur[seg]
            elif isinstance(cur, list) and seg.lstrip("-").isdigit() and -len(cur) <= int(seg) < len(cur):
                cur = cur[int(seg)]
            else:
                have = (", ".join(map(str, cur)) if isinstance(cur, dict) and cur
                        else f"indexes 0..{len(cur) - 1}" if isinstance(cur, list) and cur
                        else f"nothing below it (a {type(cur).__name__})")
                at = ".".join(walked) or "the top level"
                raise ForgeError(f"--pick {path}: no '{seg}' at {at}", f"{at} has: {have}")
            walked.append(seg)
        return cur
    names = [p.strip() for p in paths.split(",") if p.strip()]
    if not names:
        raise ForgeError("--pick needs a path", "example: cpforge doctor --pick game.version")
    return one(names[0]) if len(names) == 1 else {n: one(n) for n in names}


def emit(value, compact: bool = False) -> None:
    """One JSON document on stdout. compact drops the indentation (about a third fewer bytes for an agent)."""
    kw: dict = {"separators": (",", ":")} if compact else {"indent": 2}
    text = json.dumps(value, ensure_ascii=False, default=str, **kw)
    try:
        sys.stdout.write(text + "\n")
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(value, ensure_ascii=True, default=str, **kw) + "\n")


def inside(root: Path, relpath, what: str) -> Path:
    """root/relpath, refused unless it names something below root (`..`, an absolute path, another drive, root itself).

    Receipts and manifests travel with a project folder; a path taken from one is
    never followed outside the folder it belongs to. The check is on the path as
    written: links and junctions inside root are the user's own layout (mod
    managers use them) and are not followed here.
    """
    base = Path(os.path.abspath(root))
    target = Path(os.path.abspath(os.path.join(base, str(relpath))))
    if not isinstance(relpath, (str, os.PathLike)) or not str(relpath).strip() or base not in target.parents:
        raise ForgeError(f"{what} points outside {base}: {relpath}",
                         f"paths there are relative to {base} (for example r6/scripts/MyMod/MyMod.reds); "
                         "inspect or delete the file that names it")
    return target


def load_json(path: Path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --- hashes -----------------------------------------------------------------

def archive_path(path: str) -> str:
    """Normalise a resource path the way archive hashes expect it.

    Lowercase with backslash separators. Verified against installed ArchiveXL
    mods: every factory path listed in their .xl files hashed to an entry of
    the matching .archive with this rule (see knowledge/facts.json).
    """
    p = path.strip().strip('"').strip("'").replace("/", BS)
    while BS + BS in p:
        p = p.replace(BS + BS, BS)
    return p.lstrip(BS).lower()


def fnv1a64(text: str) -> int:
    h = 0xCBF29CE484222325
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def resource_hash(path: str) -> int:
    return fnv1a64(archive_path(path))


def tweakdb_id(name: str) -> int:
    """TweakDBID without the tdbOffset bytes: CRC32 (zlib) | byte length << 32."""
    raw = name.encode("utf-8")
    if len(raw) > 255:
        raise ForgeError(f"TweakDB name longer than 255 bytes: {name[:40]}...")
    return zlib.crc32(raw) | (len(raw) << 32)


def murmur3_32(data: bytes, seed: int) -> int:
    c1, c2 = 0xCC9E2D51, 0x1B873593
    h = seed & 0xFFFFFFFF
    n = len(data) // 4
    for i in range(n):
        k = struct.unpack_from("<I", data, i * 4)[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    tail = data[n * 4:]
    k = 0
    if len(tail) == 3:
        k ^= tail[2] << 16
    if len(tail) >= 2:
        k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
    h ^= len(data)
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & 0xFFFFFFFF
    h ^= h >> 16
    return h


RECORD_TYPE_SEED = 0x5EEDBA5E


def record_type_key(type_name: str) -> int:
    """Key stored per record in tweakdb.bin: Murmur3 of the bare type name."""
    t = type_name
    if t.startswith("gamedata"):
        t = t[len("gamedata"):]
    if t.endswith("_Record"):
        t = t[: -len("_Record")]
    return murmur3_32(t.encode("utf-8"), RECORD_TYPE_SEED)


# --- files ------------------------------------------------------------------

def file_version(path: Path) -> str | None:
    """Four-part file version from the PE version resource (Windows only)."""
    if os.name != "nt" or not path.is_file():
        return None
    try:
        import ctypes
        from ctypes import wintypes

        ver = ctypes.WinDLL("version", use_last_error=True)
        size = ver.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(str(path), 0, size, buf):
            return None
        ptr = ctypes.c_void_p()
        length = wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(length)):
            return None

        class FixedInfo(ctypes.Structure):
            _fields_ = [(n, wintypes.DWORD) for n in (
                "sig", "struc", "ms", "ls", "pms", "pls", "mask", "flags", "os", "type", "sub", "dms", "dls")]

        fi = ctypes.cast(ptr, ctypes.POINTER(FixedInfo)).contents
        if fi.ms == 0 and fi.ls == 0:
            return None
        return f"{fi.ms >> 16}.{fi.ms & 0xFFFF}.{fi.ls >> 16}.{fi.ls & 0xFFFF}"
    except (OSError, AttributeError, ValueError):
        return None


def product_version(path: Path) -> str | None:
    """The ProductVersion string of the PE version resource (Windows only), e.g. '2.51' for the game exe.

    The first language/code page pair the file lists is used; None when the file has no such string.
    """
    if os.name != "nt" or not path.is_file():
        return None
    try:
        import ctypes
        from ctypes import wintypes

        ver = ctypes.WinDLL("version", use_last_error=True)
        size = ver.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(str(path), 0, size, buf):
            return None
        ptr = ctypes.c_void_p()
        length = wintypes.UINT()
        pairs = []
        if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(length)) and length.value >= 4:
            words = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD))
            pairs = [(words[i], words[i + 1]) for i in range(0, length.value // 2 - 1, 2)]
        pairs += [(0x0409, 0x04B0), (0x0409, 0x04E4)]  # US English, Unicode / Windows-1252
        for lang, cp in pairs:
            key = f"\\StringFileInfo\\{lang:04x}{cp:04x}\\ProductVersion"
            if ver.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(length)) and length.value:
                text = ctypes.wstring_at(ptr.value, length.value).rstrip("\x00").strip()
                if text:
                    return text
        return None
    except (OSError, AttributeError, ValueError):
        return None


def rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def read_text(path: Path, limit: int | None = None) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(limit) if limit else f.read()


def stat_files(root: Path, suffixes: tuple[str, ...]) -> list[tuple[str, int, int]]:
    """(path, size, mtime_ns) of every matching file under root, sorted.

    os.scandir hands back size and time with the directory listing on Windows, so
    this costs one pass over the folders and no stat call per file.
    """
    out: list[tuple[str, int, int]] = []
    stack = [str(root)] if Path(root).is_dir() else []
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                    elif e.name.lower().endswith(suffixes):
                        st = e.stat()
                        out.append((e.path, st.st_size, st.st_mtime_ns))
        except OSError:
            continue
    out.sort()
    return out


def iter_files(root: Path, suffixes: tuple[str, ...] | None = None):
    if not root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if suffixes is None or name.lower().endswith(suffixes):
                yield Path(dirpath) / name
