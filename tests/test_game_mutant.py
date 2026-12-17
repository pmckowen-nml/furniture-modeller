"""The mutant export used by the game smoke: one part removed, bounding box intact, and the export rules object."""
import importlib.util
import json

import pytest

from conftest import ROOT, SEEDS
from test_game_export import problems

spec = importlib.util.spec_from_file_location("make_mutant", ROOT / "game" / "tools" / "make_mutant.py")
make_mutant = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_mutant)


@pytest.mark.parametrize("slug", SEEDS)
def test_mutant_drops_one_part_and_is_caught(slug):
    data = json.loads((ROOT / "game" / "data" / f"{slug}.json").read_text())
    assert problems(data) == []
    mutant = make_mutant.mutate(data)
    assert len(mutant["parts"]) == len(data["parts"]) - 1
    ids = {p["id"] for p in mutant["parts"]}
    # The game rejects it: a step lists a part that is gone.
    assert any(pid not in ids for s in mutant["steps"] for pid in s["parts"])


def test_mutant_keeps_bounding_box_when_it_can():
    data = json.loads((ROOT / "game" / "data" / "bookcase.json").read_text())
    mutant = make_mutant.mutate(data)
    assert make_mutant.bbox(mutant["parts"]) == make_mutant.bbox(data["parts"])
