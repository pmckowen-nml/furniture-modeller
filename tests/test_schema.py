import copy

import pytest

from furniture_core import resolve, schema_errors
from furniture_core.expr import ExpressionError

from conftest import SEEDS, load_seed


def test_there_are_three_seed_designs():
    assert SEEDS == ["bookcase", "lounge-chair", "steel-bench"]


@pytest.mark.parametrize("slug", SEEDS)
def test_seed_matches_schema(slug):
    assert schema_errors(load_seed(slug)) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.pop("slug"),
        lambda d: d.update(schema_version=2),
        lambda d: d.update(extra_key=1),
        lambda d: d["parts"][0].pop("box"),
        lambda d: d["parts"][0].update(layer="nowhere"),
        lambda d: d["parts"][0].update(id="Bad Id"),
        lambda d: d["joints"][0].update(type="glue_magic"),
        lambda d: d["materials"]["ply_birch_18"].update({"class": "gold"}),
        lambda d: d["parameters"].update(width=[1]),
    ],
)
def test_schema_rejects(mutate):
    doc = load_seed("bookcase")
    mutate(doc)
    assert schema_errors(doc)


def test_bookcase_resolves():
    d = resolve(load_seed("bookcase"))
    assert d["params"]["width"] == pytest.approx(762.0)
    assert d["overall"] == {"w": pytest.approx(762.0), "d": pytest.approx(285.75), "h": pytest.approx(1828.8)}
    ids = [p["id"] for p in d["parts"]]
    assert ids.count("shelf_1") == 1 and "shelf_4" in ids and "shelf_5" not in ids
    assert len(ids) == len(set(ids))
    dado = d["joints"][2]
    assert dado["a"] == ["shelf_1", "shelf_2", "shelf_3", "shelf_4"] and dado["b"] == ["side_1", "side_2"]
    # repeat advances the box by the pitch
    s1, s2 = [p for p in d["parts"] if p["id"] in ("shelf_1", "shelf_2")]
    assert s2["pos"][2] - s1["pos"][2] == pytest.approx(d["params"]["gap"] + d["params"]["ply"])


def test_duplicate_part_id_is_an_expression_error():
    doc = load_seed("bookcase")
    doc["parts"].append(copy.deepcopy(doc["parts"][1]))
    with pytest.raises(ExpressionError):
        resolve(doc)


def test_repeat_count_must_be_whole():
    doc = load_seed("bookcase")
    doc["parameters"]["shelves"] = 2.5
    with pytest.raises(ExpressionError):
        resolve(doc)
