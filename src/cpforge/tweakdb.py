"""TweakDB: record existence from tweakdb.bin, names from tweakdb*.str, mod records from YAML."""
from __future__ import annotations

import functools
import gzip
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path

from .util import ForgeError, home_dir, rel, stat_files, tweakdb_id

BIN_MAGIC = 0x0BB1DB47
STR_MAGIC = 0x0BB1DB57
LOW40 = (1 << 40) - 1


def read_bin(path: Path) -> dict[int, int]:
    """Return {TweakDBID (low 40 bits): type key} for every record in a tweakdb.bin."""
    data = Path(path).read_bytes()
    if len(data) < 32:
        raise ForgeError(f"not a tweakdb.bin: {path}")
    magic, _bv, _pv, _chk, _fo, ro, _qo, _go = struct.unpack_from("<IiiIiiii", data, 0)
    if magic != BIN_MAGIC:
        raise ForgeError(f"not a tweakdb.bin (magic {magic:#x}): {path}")
    out = {}
    try:
        count = struct.unpack_from("<i", data, ro)[0]
        base = ro + 4
        for i in range(count):
            tid, key = struct.unpack_from("<QI", data, base + i * 12)
            out[tid & LOW40] = key
    except struct.error as e:
        raise ForgeError(f"tweakdb.bin is truncated or damaged: {path}", "verify the game files in your launcher") from e
    return out


def _red_string(data: bytes, pos: int) -> tuple[str, int]:
    b = data[pos]
    pos += 1
    ascii_ = bool(b & 0x80)
    length = b & 0x3F
    if b & 0x40:
        shift = 6
        while True:
            c = data[pos]
            pos += 1
            length |= (c & 0x7F) << shift
            shift += 7
            if not c & 0x80:
                break
    if ascii_:
        return data[pos:pos + length].decode("latin-1"), pos + length
    return data[pos:pos + 2 * length].decode("utf-16-le", "replace"), pos + 2 * length


def read_str(path: Path) -> dict[str, list[str]]:
    """Names from a tweakdb .str file (written by REDmod deploy)."""
    data = Path(path).read_bytes()
    if len(data) < 20:
        raise ForgeError(f"not a tweakdb .str file: {path}")
    magic, _ver, nrec, nflat, nq = struct.unpack_from("<IIIII", data, 0)
    if magic != STR_MAGIC:
        raise ForgeError(f"not a tweakdb .str file: {path}")
    pos = 20
    out: dict[str, list[str]] = {"records": [], "flats": [], "queries": []}
    try:
        for key, n in (("records", nrec), ("flats", nflat), ("queries", nq)):
            for _ in range(n):
                s, pos = _red_string(data, pos)
                out[key].append(s)
    except IndexError as e:
        raise ForgeError(f"tweakdb .str file is truncated: {path}", "deploy REDmod again to rewrite it") from e
    return out


class TweakDB:
    """Vanilla records plus whatever installed mods add. Lazy and read-only."""

    def __init__(self, game_root: Path):
        self.root = game_root
        self._ids: dict[int, int] | None = None
        self._names: list[str] | None = None
        self.sources: list[str] = []

    @property
    def ids(self) -> dict[int, int]:
        if self._ids is None:
            self._ids = {}
            for p in (self.root / "r6/cache/tweakdb.bin", self.root / "r6/cache/tweakdb_ep1.bin"):
                if p.is_file():
                    self._ids.update(read_bin(p))
                    self.sources.append(rel(p, self.root))
        return self._ids

    def exists(self, name: str) -> bool:
        return tweakdb_id(name) in self.ids

    def type_key(self, name: str) -> int | None:
        return self.ids.get(tweakdb_id(name))

    def names(self) -> list[str]:
        """Best available record-name list: REDmod .str, else the index of .tweak sources."""
        if self._names is None:
            self._names = []
            for p in (self.root / "r6/cache/modded/tweakdb_ep1.str", self.root / "r6/cache/modded/tweakdb.str"):
                if p.is_file():
                    self._names = read_str(p)["records"]
                    self.sources.append(rel(p, self.root))
                    break
        return self._names


# --- TweakXL YAML -------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def yaml_loader():
    """(yaml module, Loader class, True when the loader is libyaml's).

    libyaml (CSafeLoader, in the PyYAML wheels) is the default: about five times
    faster, and it reads what TweakXL's own parser reads. The pure-Python scanner
    rejects a tab used as spacing after a value ("found character '\t' that cannot
    start any token"), which several released mods contain and the game loads fine.
    """
    try:
        import yaml
    except ImportError as e:
        raise ForgeError("PyYAML is not installed", "pip install pyyaml (Install.ps1 does this)") from e
    base = getattr(yaml, "CSafeLoader", None)

    class Loader(base or yaml.SafeLoader):
        pass

    def tagged(loader, tag_suffix, node):
        if isinstance(node, yaml.SequenceNode):
            value = loader.construct_sequence(node, deep=True)
        elif isinstance(node, yaml.MappingNode):
            value = loader.construct_mapping(node, deep=True)
        else:
            value = loader.construct_scalar(node)
        return {"$tag": "!" + tag_suffix, "value": value}

    Loader.add_multi_constructor("!", tagged)
    return yaml, Loader, base is not None


def parse_yaml(path: Path):
    yaml, Loader, fast = yaml_loader()
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        return yaml.load(text, Loader=Loader)
    except yaml.YAMLError as e:
        # Without libyaml: read spacing tabs the way libyaml and TweakXL do.
        if fast or "\t" not in text or "'\\t' that cannot start any token" not in str(e):
            raise
        return yaml.load(_spacing_tabs(text), Loader=Loader)


def _spacing_tabs(text: str) -> str:
    """Tabs outside quoted scalars become spaces; a tab inside quotes is part of the value and stays."""
    out = []
    for line in text.split("\n"):
        if "\t" in line:
            quote, chars = "", []
            for i, ch in enumerate(line):
                if quote:
                    if ch == quote and not (quote == '"' and line[i - 1] == "\\"):
                        quote = ""
                elif ch in "'\"":
                    quote = ch
                chars.append(" " if ch == "\t" and not quote else ch)
            line = "".join(chars)
        out.append(line)
    return "\n".join(out)


def split_records(doc) -> dict:
    """Split a parsed TweakXL document into new/changed records and flat edits."""
    records, flats = {}, {}
    for key, value in doc.items():
        key = str(key)
        if isinstance(value, dict) and not value.get("$tag"):
            records[key] = {"type": value.get("$type"), "base": value.get("$base"),
                            "instances": "$instances" in value, "fields": [k for k in value if not str(k).startswith("$")]}
        else:
            flats[key] = value
    return {"records": records, "flats": flats}


def yaml_records(path: Path, doc=None) -> dict:
    """Records and flats of one TweakXL YAML file (pass doc when the file is already parsed)."""
    doc = (parse_yaml(path) if doc is None else doc) or {}
    if not isinstance(doc, dict):
        raise ForgeError(f"{path}: top level must be a mapping of record names")
    return split_records(doc)


# --- installed tweaks: one parse per file, remembered between runs ------------------

SCAN_SCHEMA = 1


def _is_tagged(v) -> bool:
    """An array operation: `!append x` on the value, or on every list item (`- !append x`)."""
    if isinstance(v, dict):
        return "$tag" in v
    return isinstance(v, list) and bool(v) and all(isinstance(i, dict) and "$tag" in i for i in v)


def _digest(value) -> str:
    return hashlib.blake2b(repr(value).encode("utf-8", "replace"), digest_size=8).hexdigest()


def scan_file(path: Path) -> dict:
    """What one installed TweakXL file does, in the small form the scans need.

    records: names it defines or changes. touched: records it reaches (flats count
    for their record). sets: [field, digest of the plain value] for every value it
    sets outright; array operations (!append ...) are left out because they combine.
    """
    try:
        doc = parse_yaml(path) or {}
    except OSError as e:  # locked or unreadable right now: reported, and read again next time
        return {"error": str(e)[:160], "retry": True}
    except Exception as e:  # a broken third-party file must not stop the scan
        return {"error": str(e)[:160]}
    if not isinstance(doc, dict):
        return {"records": [], "touched": [], "sets": []}
    records, touched, sets = [], [], []
    for key, value in doc.items():
        key = str(key)
        if isinstance(value, dict) and "$tag" not in value:
            records.append(key)
            touched.append(key)
            for field, v in value.items():
                if not str(field).startswith("$") and not _is_tagged(v):
                    sets.append([f"{key}.{field}", _digest(v)])
        else:
            touched.append(key.rsplit(".", 1)[0])
            if not _is_tagged(value):
                sets.append([key, _digest(value)])
    return {"records": records, "touched": touched, "sets": sets}


_SCANS: dict[str, tuple] = {}


def installed_scans(game_root: Path) -> dict[str, dict]:
    """{game-relative path: scan_file result} for every YAML under r6/tweaks.

    A file is parsed again only when its size or modification time changed; the
    rest comes from <forge home>/cache. A full load order is tens of megabytes of
    YAML (51 s to parse, then well under a second from the cache).
    """
    key = str(game_root)
    listing = stat_files(game_root / "r6/tweaks", (".yaml", ".yml"))
    memo = _SCANS.get(key)
    if memo and memo[0] == listing:  # same files as a moment ago in this process
        return memo[1]
    cache_path = home_dir() / "cache" / f"tweaks-{zlib.crc32(os.path.normcase(key).encode('utf-8')):08x}.json.gz"
    old: dict = {}
    try:
        with gzip.open(cache_path, "rt", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("schema") == SCAN_SCHEMA and data.get("loader") == yaml_loader()[2] and isinstance(data["files"], dict):
            old = data["files"]
    except (OSError, EOFError, ValueError, KeyError, AttributeError, zlib.error):
        old = {}
    files: dict = {}
    parsed = 0
    for path, size, mtime in listing:
        r = rel(Path(path), game_root)
        hit = old.get(r)
        if (isinstance(hit, list) and len(hit) == 3 and hit[0] == size and hit[1] == mtime
                and isinstance(hit[2], dict) and not hit[2].get("retry")
                and ("error" in hit[2] or all(isinstance(hit[2].get(k), list) for k in ("records", "touched", "sets")))):
            files[r] = hit
        else:
            files[r] = [size, mtime, scan_file(Path(path))]
            parsed += 1
    if parsed or len(files) != len(old):
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_name(cache_path.name + f".{os.getpid()}.tmp")
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=4) as f:
                json.dump({"schema": SCAN_SCHEMA, "loader": yaml_loader()[2], "game": key, "files": files}, f)
            os.replace(tmp, cache_path)
        except OSError:
            pass  # a read-only home only costs the next run its speed
    _SCANS[key] = (listing, {r: v[2] for r, v in files.items()})
    return _SCANS[key][1]


def installed_yaml_records(game_root: Path) -> dict[str, list[str]]:
    """Record name -> list of r6/tweaks files that define or change it."""
    out: dict[str, list[str]] = {}
    for relp, scan in installed_scans(game_root).items():
        for name in scan.get("records", ()):
            out.setdefault(name, []).append(relp)
    return out


def references(value) -> list[str]:
    """Strings in a YAML value that look like TweakDB record names (Package.Name)."""
    out = []
    if isinstance(value, dict):
        for v in value.values():
            out += references(v)
    elif isinstance(value, list):
        for v in value:
            out += references(v)
    elif isinstance(value, str):
        v = value.strip()
        if "." in v and " " not in v and not v.startswith(("$", "LocKey", "base\\", "ep1\\")) and "\\" not in v \
                and v.split(".")[0][:1].isupper() and not v.replace(".", "").isdigit():
            out.append(v)
    return out
