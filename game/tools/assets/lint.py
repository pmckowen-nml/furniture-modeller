#!/usr/bin/env python3
"""Asset lint for game/assets. Exit 0 when clean, 1 with one line per problem.

    python game/tools/assets/lint.py [--assets DIR] [--data DIR] [--json]
    python game/tools/assets/lint.py --write-own     # rebuild models/own/MANIFEST.json after a Blender build

Checks:
  1. every asset file is listed in a MANIFEST.json beside it, with a matching sha256;
  2. every manifest entry has an allowed licence, a source and its files on disk;
  3. every material named by a bundled design export has a look in materials/map.json, and every texture
     the map names exists;
  4. every model named in workshop.json exists (downloaded .gltf or own .glb).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

GAME = pathlib.Path(__file__).resolve().parents[2]
ALLOWED = {"CC0-1.0", "CC-BY-4.0"}
MANIFESTED = ("materials", "models", "hdri", "models/own")
# Files that are not assets: tables, generated credits, Godot's import sidecars.
SKIP_NAMES = {"MANIFEST.json", "CREDITS.txt", "map.json", "workshop.json", "sizes.json"}
SKIP_SUFFIXES = {".import", ".uid"}


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _asset_files(root: pathlib.Path) -> list[pathlib.Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name in SKIP_NAMES or p.suffix in SKIP_SUFFIXES or "_cache" in p.parts:
            continue
        out.append(p)
    return out


def _manifest_dir(assets: pathlib.Path, path: pathlib.Path) -> str | None:
    rel = path.relative_to(assets).as_posix()
    for sub in sorted(MANIFESTED, key=len, reverse=True):
        if rel.startswith(sub + "/"):
            return sub
    return None


def look_key(looks: dict, material: str) -> str:
    best = ""
    for key in looks:
        if material.startswith(key) and len(key) > len(best):
            best = key
    return best


def lint(assets: pathlib.Path, data: pathlib.Path) -> list[str]:
    problems: list[str] = []
    listed: dict[str, dict] = {}
    for sub in MANIFESTED:
        mpath = assets / sub / "MANIFEST.json"
        if not mpath.exists():
            continue
        for a in json.loads(mpath.read_text())["assets"]:
            if a.get("license") not in ALLOWED:
                problems.append(f"{sub}/{a['id']}: licence {a.get('license')!r} is not allowed ({sorted(ALLOWED)})")
            if not a.get("source"):
                problems.append(f"{sub}/{a['id']}: no source")
            for f in a["files"]:
                rel = f"{sub}/{a['id']}/{f['file']}"
                listed[rel] = f
                if not (assets / rel).exists():
                    problems.append(f"{rel}: in the manifest, not on disk")
    for path in _asset_files(assets):
        rel = path.relative_to(assets).as_posix()
        if _manifest_dir(assets, path) is None:
            problems.append(f"{rel}: outside the manifested folders {MANIFESTED}")
            continue
        rec = listed.get(rel)
        if rec is None:
            problems.append(f"{rel}: not in any MANIFEST.json")
        elif rec["sha256"] != sha256(path):
            problems.append(f"{rel}: sha256 differs from the manifest")
    table = json.loads((assets / "materials" / "map.json").read_text())
    looks = table["looks"]
    for key, look in list(looks.items()) + list(table.get("room", {}).items()):
        for field in ("texture", "detail"):
            name = look.get(field, "")
            if name and not (assets / "materials" / name).is_dir():
                problems.append(f"map.json {key}: texture set {name!r} is missing")
    for export in sorted(data.glob("*.json")):
        if export.name == "index.json":
            continue
        for part in json.loads(export.read_text()).get("parts", []):
            if not look_key(looks, str(part["material"])):
                problems.append(f"{export.name}: material {part['material']!r} of part {part['id']} has no look in map.json")
    layout = json.loads((assets / "workshop.json").read_text())
    items = list(layout.get("props", []))
    for st in layout["stations"].values():
        items += st.get("items", [])
    if layout.get("lamp", {}).get("model"):
        items.append({"model": layout["lamp"]["model"]})
    for item in items:
        mid = item.get("model")
        if mid and not ((assets / "models" / mid / f"{mid}.gltf").exists()
                        or (assets / "models" / "own" / mid / f"{mid}.glb").exists()):
            problems.append(f"workshop.json: model {mid!r} is missing")
        key = item.get("stock") or item.get("slab")
        if key and not look_key(looks, key):
            problems.append(f"workshop.json: look {key!r} is not in map.json")
    return sorted(set(problems))


def write_own(assets: pathlib.Path) -> None:
    own = assets / "models" / "own"
    sizes = json.loads((own / "sizes.json").read_text())
    entries = []
    for mid in sorted(sizes):
        glb = own / mid / f"{mid}.glb"
        entries.append({
            "id": mid, "kind": "model", "source": "built in Blender for this project", "authors": ["Patrick McKowen"],
            "license": "CC0-1.0", "build_script": "game/tools/blender/build_tools.py",
            "dimensions_m": sizes[mid]["size_m"], "triangles": sizes[mid]["triangles"],
            "files": [{"file": glb.name, "sha256": sha256(glb), "bytes": glb.stat().st_size}],
        })
    (own / "MANIFEST.json").write_text(json.dumps({"assets": entries}, indent=1, sort_keys=True) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--assets", type=pathlib.Path, default=GAME / "assets")
    ap.add_argument("--data", type=pathlib.Path, default=GAME / "data")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-own", action="store_true")
    args = ap.parse_args()
    if args.write_own:
        write_own(args.assets)
    problems = lint(args.assets, args.data)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, indent=1))
    else:
        for p in problems:
            print(p)
        print(f"asset lint: {'ok' if not problems else str(len(problems)) + ' problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
