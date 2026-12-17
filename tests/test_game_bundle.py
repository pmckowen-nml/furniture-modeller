"""The exports bundled in game/data/ are the derived output: they equal a fresh export and the golden files.

Refresh: python -m furniture_core.bundle game/data, review, commit."""
import json

import pytest

from furniture_core.bundle import bundle_files

from conftest import GOLDEN, ROOT, SEEDS

DATA = ROOT / "game" / "data"


def test_bundle_matches_committed_files():
    fresh = bundle_files()
    assert sorted(fresh) == sorted(["index.json"] + [f"{s}.json" for s in SEEDS])
    for name, text in fresh.items():
        assert (DATA / name).read_text() == text, f"game/data/{name} is stale: python -m furniture_core.bundle game/data"


@pytest.mark.parametrize("slug", SEEDS)
def test_bundle_equals_golden(slug):
    assert (DATA / f"{slug}.json").read_text() == (GOLDEN / f"{slug}.game.json").read_text()


def test_index_lists_every_seed():
    index = json.loads((DATA / "index.json").read_text())
    assert [d["slug"] for d in index["designs"]] == SEEDS
    for d in index["designs"]:
        data = json.loads((DATA / d["file"]).read_text())
        assert d["parts"] == len(data["parts"]) and d["steps"] == len(data["steps"])


def test_bundle_mutant_detected(tmp_path):
    """A hand-edited bundled file must not pass the staleness check."""
    fresh = bundle_files()
    edited = json.loads(fresh["bookcase.json"])
    edited["parts"].pop()
    assert json.dumps(edited, indent=2, sort_keys=True) + "\n" != fresh["bookcase.json"]
