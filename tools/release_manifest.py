"""Manifest of a release asset: python tools/release_manifest.py <source.zip> --version X.Y.Z --commit <sha>

Prints one JSON document: the asset's size and SHA-256, and the path, size and
SHA-256 of every file inside it, so an extracted or installed tree can be
compared with what was published. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path


def manifest(zip_path: Path, version: str, commit: str) -> dict:
    data = zip_path.read_bytes()
    files = []
    with zipfile.ZipFile(zip_path) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            body = z.read(info)
            files.append({"path": info.filename.split("/", 1)[-1], "bytes": len(body),
                          "sha256": hashlib.sha256(body).hexdigest()})
    return {
        "name": "Cyberpunk Forge",
        "version": version,
        "commit": commit,
        "asset": {"file": zip_path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
        "rebuild": f"TZ=UTC git archive --format=zip --prefix=Cyberpunk-Forge-{version}/ -o {zip_path.name} {commit}",
        "requires": {"python": ">=3.10", "os": "Windows for install, compile and deploy; the checks run anywhere"},
        "file_count": len(files),
        "files": files,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("zip", type=Path)
    p.add_argument("--version", required=True)
    p.add_argument("--commit", required=True)
    a = p.parse_args(argv)
    if not a.zip.is_file():
        print(json.dumps({"error": f"no such file: {a.zip}"}))
        return 2
    print(json.dumps(manifest(a.zip, a.version, a.commit), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
