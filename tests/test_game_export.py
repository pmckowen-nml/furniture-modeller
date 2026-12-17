"""furniture-game/2 export: schema, internal consistency, golden files, and a mutant for each consistency check.

Golden refresh: UPDATE_GOLDEN=1 pytest tests/test_game_export.py, review the diff, commit tests/golden/."""
import copy
import json

import pytest
from jsonschema import Draft7Validator

from furniture_core import export_game, resolve
from furniture_core.loader import SCHEMA_PATH

from conftest import SEEDS, assert_golden, load_seed

GAME_SCHEMA = json.loads((SCHEMA_PATH.parent / "game_v2.json").read_text())


def export(catalog, slug):
    return export_game(resolve(load_seed(slug)), catalog)


def problems(data):
    """Consistency rules the game relies on; empty when the export is sound."""
    out = []
    ids = {p["id"] for p in data["parts"]}
    last = data["steps"][-1]["n"]
    lo = [min(p["pos_mm"][k] for p in data["parts"]) for k in range(3)]
    hi = [max(p["pos_mm"][k] + p["size_mm"][k] for p in data["parts"]) for k in range(3)]
    diff = [round(hi[k] - lo[k] - data["overall_mm"][k], 3) for k in range(3)]
    if any(abs(v) > 1.0 for v in diff):
        out.append(f"assembled bounding box differs from overall by {diff} mm")
    handled = {pid for s in data["steps"] for pid in s["parts"]}
    if handled != ids:
        out.append(f"steps do not cover parts: {sorted(ids ^ handled)}")
    for p in data["parts"]:
        if not 1 <= p["appear_step"] <= last:
            out.append(f"{p['id']}: appear_step {p['appear_step']} outside 1..{last}")
    seen = set()
    for s in data["steps"]:
        if not set(s["depends_on"]) <= seen:
            out.append(f"step {s['id']} listed before its dependencies")
        seen.add(s["id"])
    if data["steps"][-1]["visible_parts"] != len(ids):
        out.append("last step does not show every part")
    if data["cut_plans"]["unplaced"]:
        out.append("unplaced parts in the cut plan")
    return out


@pytest.mark.parametrize("slug", SEEDS)
def test_schema(catalog, slug):
    errors = [e.message for e in Draft7Validator(GAME_SCHEMA).iter_errors(export(catalog, slug))]
    assert errors == []


@pytest.mark.parametrize("slug", SEEDS)
def test_consistent(catalog, slug):
    assert problems(export(catalog, slug)) == []


@pytest.mark.parametrize("slug", SEEDS)
def test_golden(catalog, slug):
    assert_golden(f"{slug}.game", export(catalog, slug))


def test_shapes_and_stations(catalog):
    bench = export(catalog, "steel-bench")
    assert {p["shape"]["kind"] for p in bench["parts"] if p["class"] == "tube"} == {"tube"}
    assert {s["station"] for s in bench["steps"]} >= {"chop-saw", "weld-table", "finish-booth"}
    weld = next(j for j in bench["joints"] if j["type"] == "fillet_weld")
    assert weld["consumables"]["weld_length_mm"] > 0 and weld["pairs"]
    chair = export(catalog, "lounge-chair")
    assert chair["steps"][-1]["id"] == "install-padding"


# Mutants: each corrupts a good export in one way and `problems` or the schema must object.
def mutate(catalog, how):
    data = copy.deepcopy(export(catalog, "bookcase"))
    how(data)
    return data


MUTANTS = {
    "part removed from parts": lambda d: d["parts"].pop(),
    "part removed from steps": lambda d: [s["parts"].remove(d["parts"][0]["id"]) for s in d["steps"] if d["parts"][0]["id"] in s["parts"]],
    "part moved": lambda d: d["parts"][0]["size_mm"].__setitem__(2, d["parts"][0]["size_mm"][2] + 5),
    "appear step out of range": lambda d: d["parts"][0].__setitem__("appear_step", 99),
    "steps out of order": lambda d: d["steps"].reverse(),
}


@pytest.mark.parametrize("name", MUTANTS)
def test_mutants_are_caught(catalog, name):
    data = mutate(catalog, MUTANTS[name])
    assert problems(data), name


def test_schema_mutant(catalog):
    data = export(catalog, "bookcase")
    del data["steps"][0]["station"]
    assert list(Draft7Validator(GAME_SCHEMA).iter_errors(data))
    data = export(catalog, "bookcase")
    data["format"] = "furniture-game/1"
    assert list(Draft7Validator(GAME_SCHEMA).iter_errors(data))
