#!/usr/bin/env python3
"""Restore the third-party CC0 assets listed in the manifests (they are not committed).

    python game/tools/assets/restore.py

Reads game/assets/{materials,models,hdri}/MANIFEST.json and downloads every listed file that is
missing or whose sha256 differs, from the URL recorded when it was first fetched (Poly Haven, CC0).
Each download is checked against the recorded sha256. Our own Blender builds (models/own) are
committed and are never downloaded. Exit 0 when every file is present and verified.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import urllib.request

ASSETS = pathlib.Path(__file__).resolve().parents[2] / "assets"
SUBDIRS = ("materials", "models", "hdri")
UA = {"User-Agent": "asset-restore/1.0"}


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def missing(assets: pathlib.Path = ASSETS) -> list[tuple[pathlib.Path, dict]]:
    """Every manifest-listed third-party file that is absent or has the wrong sha256."""
    out = []
    for sub in SUBDIRS:
        mpath = assets / sub / "MANIFEST.json"
        if not mpath.exists():
            continue
        for a in json.loads(mpath.read_text())["assets"]:
            for f in a["files"]:
                if "url" not in f:
                    continue
                dest = assets / sub / a["id"] / f["file"]
                if not dest.exists() or sha256(dest) != f["sha256"]:
                    out.append((dest, f))
    return out


def main() -> int:
    todo = missing()
    for dest, f in todo:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(f["url"], headers=UA), timeout=300) as r:
            data = r.read()
        got = hashlib.sha256(data).hexdigest()
        if got != f["sha256"]:
            print(f"{dest.relative_to(ASSETS)}: sha256 {got[:12]} != manifest {f['sha256'][:12]}", file=sys.stderr)
            return 1
        dest.write_bytes(data)
        print(f"restored {dest.relative_to(ASSETS)} ({len(data)} bytes)")
    print(f"{len(todo)} restored, all third-party assets present and verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
