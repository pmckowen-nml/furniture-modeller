"""One mutant per check: a bad fixture that its own check must fail on and no other check may flag.

Each mutator edits the bookcase document in place, or a derived plan, BOM or step list (copies are passed in),
and returns the keyword overrides for `run_checks`."""
from __future__ import annotations


def _part(doc, pid):
    return next(p for p in doc["parts"] if p["id"] == pid)


def schema(doc, base):
    del doc["slug"]
    return {}


def expressions(doc, base):
    _part(doc, "side")["l"] = "height + no_such_parameter"
    return {}


def stock_fit(doc, base):
    _part(doc, "stile")["material"] = "ply_back_6"  # a 6 mm sheet cannot hold a 19 mm stile
    return {}


def closure(doc, base):
    doc["overall"]["w"] = "width + 10"
    return {}


def joints(doc, base):
    next(j for j in doc["joints"] if j["type"] == "pocket_screw")["b"] = ["stile", "back"]  # back is nowhere near
    return {}


def floating(doc, base):
    doc["parts"].append(
        {"id": "orphan", "layer": "frame", "material": "poplar_1x2", "l": 100, "w": 38, "t": 19,
         "box": {"pos": [300, 100, 900], "size": [100, 38, 19]}}  # floats in the cavity, inside the bounding box
    )
    return {}


def overlap(doc, base):
    doc["parts"].append(
        {"id": "intruder", "layer": "frame", "material": "poplar_1x2", "l": 100, "w": 38, "t": 19,
         "box": {"pos": [0, 100, 1000], "size": [100, 38, 19]}}  # cuts into side_1 with no joint to allow it
    )
    return {}


def cuts_cover(doc, base):
    plan = next(p for p in base["plans"]["plans"] if p["kind"] == "2d")
    plan["stock"][0]["placements"].pop()  # one part is no longer placed
    return {"plans": base["plans"]}


def cuts_fit(doc, base):
    plan = next(p for p in base["plans"]["plans"] if p["kind"] == "1d")
    plan["stock"][0]["cuts"][0]["length"] += 2000.0  # longer than the stock piece
    return {"plans": base["plans"]}


def cuts_fit_grain(doc, base):
    plan = next(p for p in base["plans"]["plans"] if p["kind"] == "2d")
    for s in plan["stock"]:
        for c in s["placements"]:
            if c["part"] == "back":
                c["w"], c["h"], c["rotated"] = c["h"], c["w"], True  # grain runs the wrong way
    return {"plans": base["plans"]}


def bom(doc, base):
    base["bom"]["lines"][0]["to_buy"] += 1
    return {"bom": base["bom"]}


def steps_dag(doc, base):
    steps = base["steps"]
    join = next(s for s in steps if s["kind"] == "join")
    cut = next(s for s in steps if s["id"] == join["depends_on"][0])
    cut["depends_on"] = cut["depends_on"] + [join["id"]]  # cut waits on the join that waits on the cut
    return {"steps": steps}


def steps_order(doc, base):
    steps = base["steps"]
    next(s for s in steps if s["kind"] == "join")["depends_on"] = []  # joined before anything is cut
    return {"steps": steps}


# name -> (mutator, the one check that must fail)
MUTANTS = {
    "schema": (schema, "schema"),
    "expressions": (expressions, "expressions"),
    "stock_fit": (stock_fit, "stock_fit"),
    "closure": (closure, "closure"),
    "joints": (joints, "joints"),
    "floating": (floating, "floating"),
    "overlap": (overlap, "overlap"),
    "cuts_cover": (cuts_cover, "cuts_cover"),
    "cuts_fit": (cuts_fit, "cuts_fit"),
    "cuts_fit_grain": (cuts_fit_grain, "cuts_fit"),
    "bom": (bom, "bom"),
    "steps_dag": (steps_dag, "steps_dag"),
    "steps_order": (steps_order, "steps_order"),
}
