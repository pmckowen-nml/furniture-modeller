import pytest

from furniture_core import build_steps, resolve
from furniture_core.steps import CycleError, ancestors, topological

from conftest import SEEDS, load_seed


@pytest.mark.parametrize("slug", SEEDS)
def test_steps_are_in_topological_order(catalog, slug):
    steps = build_steps(resolve(load_seed(slug)), catalog)
    position = {s["id"]: n for n, s in enumerate(steps)}
    assert [s["n"] for s in steps] == list(range(1, len(steps) + 1))
    for s in steps:
        for dep in s["depends_on"]:
            assert position[dep] < position[s["id"]]


@pytest.mark.parametrize("slug", SEEDS)
def test_every_part_is_cut_before_it_is_joined(catalog, slug):
    design = resolve(load_seed(slug))
    steps = build_steps(design, catalog)
    cut_step = {pid: s["id"] for s in steps if s["kind"] == "cut" for pid in s["parts"]}
    assert set(cut_step) == {p["id"] for p in design["parts"]}  # every part is cut by some step
    built = set()
    for s in steps:
        for j in s["joints"]:
            built.add(j)
            joint = design["joints"][j]
            for pid in joint["a"] + joint["b"]:
                assert cut_step[pid] in ancestors(steps, s["id"])
    assert built == set(range(len(design["joints"])))


def test_finish_comes_before_upholstery_layers(catalog):
    steps = build_steps(resolve(load_seed("lounge-chair")), catalog)
    order = [s["id"] for s in steps]
    assert order.index("finish-01") < order.index("install-suspension") < order.index("install-padding")


def test_steps_are_deterministic(catalog):
    a = build_steps(resolve(load_seed("bookcase")), catalog)
    b = build_steps(resolve(load_seed("bookcase")), catalog)
    assert a == b


def test_cycle_is_rejected():
    steps = [
        {"id": "a", "depends_on": ["b"], "phase": 0},
        {"id": "b", "depends_on": ["a"], "phase": 0},
    ]
    with pytest.raises(CycleError):
        topological(steps)
    with pytest.raises(CycleError):
        topological([{"id": "a", "depends_on": ["ghost"], "phase": 0}])
