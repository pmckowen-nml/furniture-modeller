"""Bundled game exports: one `furniture-game/2` file per seed design plus `index.json`, for `game/data/`.

`python -m furniture_core.bundle game/data` rewrites them; CI regenerates and compares with the committed files."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .catalog import load_catalog
from .export import FORMAT, export_game
from .loader import REPO_ROOT, load_yaml, resolve

INDEX_FORMAT = "furniture-game-index/1"


def dump(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def bundle_files(design_dir=None, catalog_dir=None) -> dict:
    """{file name: text} for every design in `designs/`, in slug order, plus the index."""
    design_dir = Path(design_dir) if design_dir else REPO_ROOT / "designs"
    catalog = load_catalog(catalog_dir)
    files, entries = {}, []
    for path in sorted(design_dir.glob("*.yaml")):
        data = export_game(resolve(load_yaml(path)), catalog)
        name = f"{data['slug']}.json"
        files[name] = dump(data)
        entries.append({"slug": data["slug"], "name": data["name"], "file": name, "parts": len(data["parts"]),
                        "steps": len(data["steps"])})
    files["index.json"] = dump({"format": INDEX_FORMAT, "export_format": FORMAT, "designs": entries})
    return files


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m furniture_core.bundle OUT_DIR", file=sys.stderr)
        return 2
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for name, text in bundle_files().items():
        (out / name).write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
