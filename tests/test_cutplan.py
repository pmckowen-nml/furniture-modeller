"""Property tests: every part placed exactly once, no stock piece exceeded (seeded random, no extra dependency)."""
import random

import pytest

from furniture_core import build_cut_plans, resolve
from furniture_core.cutplan import plan_1d, plan_2d

from conftest import SEEDS, load_seed

EPS = 1e-6


def _check_1d(plan, pieces):
    placed = [c["part"] for s in plan["stock"] for c in s["cuts"]]
    assert sorted(placed) == sorted(pid for pid, _ in pieces)
    for s in plan["stock"]:
        total = sum(c["length"] for c in s["cuts"]) + plan["kerf"] * (len(s["cuts"]) - 1) + 2 * plan["end_trim"]
        assert total <= plan["stock_length"] + EPS
        assert s["offcut"] >= -EPS


def _check_2d(plan, parts):
    placed = [c["part"] for s in plan["stock"] for c in s["placements"]]
    assert sorted(placed) == sorted(p["id"] for p in parts)
    by_id = {p["id"]: p for p in parts}
    sw, sh = plan["sheet"]
    k = plan["kerf"]
    for s in plan["stock"]:
        pl = s["placements"]
        for c in pl:
            assert c["x"] >= -EPS and c["y"] >= -EPS and c["x"] + c["w"] <= sw + EPS and c["y"] + c["h"] <= sh + EPS
            p = by_id[c["part"]]
            assert sorted([c["w"], c["h"]]) == pytest.approx(sorted([p["l"], p["w"]]))
            if p["grain"] == "l":
                assert not c["rotated"] and c["w"] == pytest.approx(p["l"])
            if p["grain"] == "w":
                assert c["rotated"] and c["w"] == pytest.approx(p["w"])
        for i, a in enumerate(pl):
            for b in pl[i + 1:]:
                assert (a["x"] + a["w"] + k <= b["x"] + EPS or b["x"] + b["w"] + k <= a["x"] + EPS
                        or a["y"] + a["h"] + k <= b["y"] + EPS or b["y"] + b["h"] + k <= a["y"] + EPS)


@pytest.mark.parametrize("seed", range(40))
def test_1d_random(catalog, seed):
    rng = random.Random(seed)
    item = catalog.item("poplar-1x2-8ft")
    params = catalog.class_params("lumber")
    pieces = [(f"p{i}", rng.uniform(50, 2000)) for i in range(rng.randint(1, 40))]
    plan, unplaced = plan_1d(item["sku"], item, params, pieces)
    assert unplaced == []
    _check_1d(plan, pieces)


def test_1d_oversize_is_unplaced_not_dropped(catalog):
    item = catalog.item("poplar-1x2-8ft")
    plan, unplaced = plan_1d(item["sku"], item, catalog.class_params("lumber"), [("long", 3000.0), ("ok", 500.0)])
    assert [u["part"] for u in unplaced] == ["long"]
    assert [c["part"] for s in plan["stock"] for c in s["cuts"]] == ["ok"]


@pytest.mark.parametrize("seed", range(40))
def test_2d_random(catalog, seed):
    rng = random.Random(seed)
    item = catalog.item("ply-birch-3q-4x8")
    params = catalog.class_params("sheet")
    parts = [
        {"id": f"p{i}", "l": rng.uniform(80, 1200), "w": rng.uniform(80, 600), "t": 18.0,
         "grain": rng.choice(["l", "w", "none"])}
        for i in range(rng.randint(1, 30))
    ]
    plan, unplaced = plan_2d(item["sku"], item, params, parts)
    placed = {p for s in plan["stock"] for p in (c["part"] for c in s["placements"])}
    assert placed | {u["part"] for u in unplaced} == {p["id"] for p in parts}
    _check_2d(plan, [p for p in parts if p["id"] in placed])


def test_2d_part_spanning_the_sheet_fits(catalog):
    item = catalog.item("ply-birch-3q-4x8")
    parts = [{"id": "full", "l": 2438.4, "w": 1219.2, "t": 18.0, "grain": "l"}]
    plan, unplaced = plan_2d(item["sku"], item, catalog.class_params("sheet"), parts)
    assert unplaced == [] and len(plan["stock"]) == 1


def test_2d_grain_lock_blocks_rotation(catalog):
    item = catalog.item("ply-birch-3q-4x8")
    # 1500 along grain does not fit across the 1219 width, so a grain "w" part of l=1500 must go unplaced
    parts = [{"id": "x", "l": 1500.0, "w": 300.0, "t": 18.0, "grain": "w"}]
    plan, unplaced = plan_2d(item["sku"], item, catalog.class_params("sheet"), parts)
    assert plan["stock"] == [] and [u["part"] for u in unplaced] == ["x"]


@pytest.mark.parametrize("slug", SEEDS)
def test_seed_plans_place_every_part_once(catalog, slug):
    design = resolve(load_seed(slug))
    plans = build_cut_plans(design, catalog)
    assert plans["unplaced"] == []
    by_id = {p["id"]: p for p in design["parts"]}
    placed = []
    for plan in plans["plans"]:
        if plan["kind"] == "1d":
            pieces = [(c["part"], by_id[c["part"]]["l"]) for s in plan["stock"] for c in s["cuts"]]
            _check_1d(plan, pieces)
            placed += [p for p, _ in pieces]
        else:
            parts = [by_id[c["part"]] for s in plan["stock"] for c in s["placements"]]
            _check_2d(plan, parts)
            placed += [p["id"] for p in parts]
    assert sorted(placed) == sorted(by_id)
