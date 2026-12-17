"""Asset lint (game/tools/assets/lint.py): the real tree is clean, and each kind of fault is caught."""
import importlib.util
import json
import pathlib
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("asset_lint", ROOT / "game" / "tools" / "assets" / "lint.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

_rspec = importlib.util.spec_from_file_location("asset_restore", ROOT / "game" / "tools" / "assets" / "restore.py")
restore = importlib.util.module_from_spec(_rspec)
_rspec.loader.exec_module(restore)
# Third-party CC0 assets are not committed; game/tools/assets/restore.py downloads them (CI does).
NOT_RESTORED = "third-party assets not restored: run python game/tools/assets/restore.py"
needs_assets = pytest.mark.skipif(bool(restore.missing()), reason=NOT_RESTORED)


@needs_assets
def test_tree_is_clean():
    assert lint.lint(ROOT / "game" / "assets", ROOT / "game" / "data") == []


@pytest.fixture()
def tree(tmp_path):
    """A small copy of the asset tree: one texture set, one own model, the tables."""
    if restore.missing():
        pytest.skip(NOT_RESTORED)
    src = ROOT / "game" / "assets"
    assets = tmp_path / "assets"
    (assets / "materials").mkdir(parents=True)
    shutil.copytree(src / "materials" / "ash_veneer", assets / "materials" / "ash_veneer",
                    ignore=shutil.ignore_patterns("*.import"))
    full = json.loads((src / "materials" / "MANIFEST.json").read_text())
    (assets / "materials" / "MANIFEST.json").write_text(
        json.dumps({"assets": [a for a in full["assets"] if a["id"] == "ash_veneer"]}))
    (assets / "materials" / "map.json").write_text(json.dumps(
        {"looks": {"ply": {"texture": "ash_veneer", "tile_mm": 1000}}, "room": {}}))
    (assets / "workshop.json").write_text(json.dumps({"stations": {}, "props": []}))
    data = tmp_path / "data"
    data.mkdir()
    (data / "piece.json").write_text(json.dumps({"parts": [{"id": "side_1", "material": "ply_birch_18"}]}))
    assert lint.lint(assets, data) == []
    return assets, data


def test_unlisted_file_fails(tree):
    assets, data = tree
    (assets / "materials" / "ash_veneer" / "extra.jpg").write_bytes(b"x")
    assert any("not in any MANIFEST" in p for p in lint.lint(assets, data))


def test_changed_file_fails(tree):
    assets, data = tree
    target = next((assets / "materials" / "ash_veneer").glob("albedo.*"))
    target.write_bytes(target.read_bytes() + b"x")
    assert any("sha256 differs" in p for p in lint.lint(assets, data))


def test_licence_outside_allowlist_fails(tree):
    assets, data = tree
    m = json.loads((assets / "materials" / "MANIFEST.json").read_text())
    m["assets"][0]["license"] = "CC-BY-NC-4.0"
    (assets / "materials" / "MANIFEST.json").write_text(json.dumps(m))
    assert any("is not allowed" in p for p in lint.lint(assets, data))


def test_unmapped_material_fails(tree):
    assets, data = tree
    (data / "piece.json").write_text(json.dumps({"parts": [{"id": "top", "material": "marble_30"}]}))
    assert any("has no look" in p for p in lint.lint(assets, data))


def test_missing_workshop_model_fails(tree):
    assets, data = tree
    (assets / "workshop.json").write_text(json.dumps({"stations": {}, "props": [{"model": "band_saw"}]}))
    assert any("model 'band_saw' is missing" in p for p in lint.lint(assets, data))


def test_every_catalog_material_class_is_mapped():
    """Each material the seed designs use resolves to a look (no magenta part in the game)."""
    table = json.loads((ROOT / "game" / "assets" / "materials" / "map.json").read_text())["looks"]
    for export in (ROOT / "game" / "data").glob("*.json"):
        if export.name == "index.json":
            continue
        for part in json.loads(export.read_text())["parts"]:
            assert lint.look_key(table, part["material"]), part["material"]
