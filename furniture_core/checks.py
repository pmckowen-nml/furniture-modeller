"""The verifier. Every check has a mutant in tests/mutants.py that it must fail on, and only it.

Checks run in dependency order: a document that fails `schema` is not resolved, one that fails `expressions`
is not inspected further, so a mutant is reported by exactly the check that owns the defect."""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass

from .bom import build_bom, fastener_counts
from .catalog import PLAN_1D, PLAN_2D
from .cutplan import EPS, build_cut_plans
from .expr import ExpressionError
from .geometry import TOL, bounding_box, components, joint_pairs, parts_by_id, penetrating, touching
from .loader import resolve, schema_errors
from .steps import CycleError, ancestors, build_steps, topological

CHECKS = [
    "schema", "expressions", "stock_fit", "closure", "joints", "floating", "overlap",
    "cuts_cover", "cuts_fit", "bom", "steps_dag", "steps_order",
]

PENETRATION_OK = {"dado", "rabbet", "mortise_tenon"}  # joints that declare one part sits inside another


@dataclass
class Issue:
    check: str
    severity: str  # error | warning
    message: str
    subject: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _err(check, message, subject=""):
    return Issue(check, "error", message, subject)


def failed_checks(issues) -> set:
    return {i.check for i in issues if i.severity == "error"}


def check_stock_fit(design, catalog):
    """Every part has a material whose stock item exists, has the same class, and can hold the part's section."""
    out = []
    for p in design["parts"]:
        mat = design["materials"].get(p["material"])
        if mat is None:
            out.append(_err("stock_fit", f"unknown material {p['material']!r}", p["id"]))
            continue
        item = catalog.item(mat["stock"])
        if item is None:
            out.append(_err("stock_fit", f"material {p['material']!r}: unknown stock sku {mat['stock']!r}", p["id"]))
            continue
        if item["class"] != mat["class"]:
            out.append(_err("stock_fit", f"material {p['material']!r} is class {mat['class']} but {item['sku']} is "
                            f"{item['class']}", p["id"]))
            continue
        if item["class"] in PLAN_1D:
            t, w = item["section"]
            ok = (p["t"] <= t + TOL and p["w"] <= w + TOL) or (p["t"] <= w + TOL and p["w"] <= t + TOL)
            if not ok:
                out.append(_err("stock_fit", f"section {p['t']:.1f} x {p['w']:.1f} does not fit {item['sku']} "
                                f"({t} x {w})", p["id"]))
        elif item["class"] in PLAN_2D:
            if abs(p["t"] - item["thickness"]) > TOL:
                out.append(_err("stock_fit", f"thickness {p['t']:.1f} but {item['sku']} is {item['thickness']}", p["id"]))
    return out


def check_closure(design):
    """The assembled bounding box equals the declared overall size; each part's box matches its l, w, t."""
    out = []
    lo, hi = bounding_box(design["parts"])
    got = [hi[k] - lo[k] for k in range(3)]
    want = [design["overall"]["w"], design["overall"]["d"], design["overall"]["h"]]
    for axis, g, w in zip("wdh", got, want):
        if abs(g - w) > TOL:
            out.append(_err("closure", f"assembled {axis} is {g:.2f} mm, declared {w:.2f} mm", axis))
    if any(abs(lo[k]) > TOL for k in range(3)):
        out.append(_err("closure", f"assembly does not start at the origin: {[round(v, 2) for v in lo]}"))
    for p in design["parts"]:
        if any(abs(a - b) > TOL for a, b in zip(sorted([p["l"], p["w"], p["t"]]), sorted(p["size"]))):
            out.append(_err("closure", f"box size {p['size']} does not match l, w, t "
                            f"{[p['l'], p['w'], p['t']]}", p["id"]))
    return out


def check_joints(design):
    """Every joint names existing parts, and each side touches the other within tolerance."""
    out, by_id = [], parts_by_id(design)
    for i, j in enumerate(design["joints"]):
        label = f"joint {i + 1} ({j['type']})"
        unknown = [x for x in j["a"] + j["b"] if x not in by_id]
        for x in unknown:
            out.append(_err("joints", f"{label} names unknown part {x!r}", x))
        if unknown:
            continue
        pairs = joint_pairs(design, j)
        for side, other in (("a", "b"), ("b", "a")):
            for x in j[side]:
                if not any(x in pair for pair in pairs):
                    out.append(_err("joints", f"{label}: {x} touches none of {j[other]}", x))
    return out


def check_floating(design):
    groups = components(design["parts"])
    return [_err("floating", f"part {x} touches no part of the main assembly", x) for g in groups[1:] for x in g]


def check_overlap(design):
    """No two solid parts overlap, except pairs a dado, rabbet or mortise-tenon joint declares."""
    allowed = set()
    for j in design["joints"]:
        if j["type"] in PENETRATION_OK:
            for a in j["a"]:
                for b in j["b"]:
                    allowed.add(frozenset((a, b)))
    out, parts = [], design["parts"]
    for n, a in enumerate(parts):
        for b in parts[n + 1:]:
            if penetrating(a, b) and frozenset((a["id"], b["id"])) not in allowed:
                out.append(_err("overlap", f"{a['id']} and {b['id']} overlap with no joint to allow it", a["id"]))
    return out


def _plan_part_ids(plans):
    for plan in plans["plans"]:
        for s in plan["stock"]:
            for c in s["cuts"] if plan["kind"] == "1d" else s["placements"]:
                yield plan["sku"], c["part"]


def check_cuts_cover(design, plans):
    """Every part is in exactly one cut plan, once."""
    out, seen = [], {}
    for _, pid in _plan_part_ids(plans):
        seen[pid] = seen.get(pid, 0) + 1
    skipped = {u["part"] for u in plans["unplaced"]}  # reported by cuts_fit
    ids = {p["id"] for p in design["parts"]}
    for pid in sorted(ids - skipped):
        if seen.get(pid, 0) != 1:
            out.append(_err("cuts_cover", f"part {pid} is placed {seen.get(pid, 0)} times, expected once", pid))
    for pid in sorted(set(seen) - ids):
        out.append(_err("cuts_cover", f"cut plan places unknown part {pid}", pid))
    return out


def check_cuts_fit(design, plans):
    """No cut exceeds its stock: kerf and end trim counted, grain honoured, lengths match the part."""
    out, by_id = [], parts_by_id(design)
    for u in plans["unplaced"]:
        out.append(_err("cuts_fit", f"part {u['part']} cannot be cut: {u['reason']}", u["part"]))
    for plan in plans["plans"]:
        kerf = plan["kerf"]
        for s in plan["stock"]:
            where = f"{plan['sku']} #{s['n']}"
            if plan["kind"] == "1d":
                total = sum(c["length"] for c in s["cuts"]) + kerf * (len(s["cuts"]) - 1) + 2 * plan["end_trim"]
                if total > plan["stock_length"] + EPS:
                    out.append(_err("cuts_fit", f"{where}: cuts need {total:.1f} mm of a {plan['stock_length']:.1f} mm "
                                    "piece", where))
                for c in s["cuts"]:
                    p = by_id.get(c["part"])
                    if p and abs(c["length"] - p["l"]) > TOL:
                        out.append(_err("cuts_fit", f"{where}: cut {c['part']} is {c['length']:.1f}, part is "
                                        f"{p['l']:.1f}", c["part"]))
            else:
                sw, sh = plan["sheet"]
                pl = s["placements"]
                for c in pl:
                    p = by_id.get(c["part"])
                    if c["x"] < -EPS or c["y"] < -EPS or c["x"] + c["w"] > sw + EPS or c["y"] + c["h"] > sh + EPS:
                        out.append(_err("cuts_fit", f"{where}: {c['part']} lies outside the sheet", c["part"]))
                    if p:
                        want = (p["w"], p["l"]) if c["rotated"] else (p["l"], p["w"])
                        if abs(c["w"] - want[0]) > TOL or abs(c["h"] - want[1]) > TOL:
                            out.append(_err("cuts_fit", f"{where}: {c['part']} placed size does not match the part",
                                            c["part"]))
                        grain = p.get("grain", "none")
                        if (grain == "l" and c["rotated"]) or (grain == "w" and not c["rotated"]):
                            out.append(_err("cuts_fit", f"{where}: {c['part']} violates its grain direction", c["part"]))
                for n, a in enumerate(pl):
                    for b in pl[n + 1:]:
                        apart = (a["x"] + a["w"] + kerf <= b["x"] + EPS or b["x"] + b["w"] + kerf <= a["x"] + EPS
                                 or a["y"] + a["h"] + kerf <= b["y"] + EPS or b["y"] + b["h"] + kerf <= a["y"] + EPS)
                        if not apart:
                            out.append(_err("cuts_fit", f"{where}: {a['part']} and {b['part']} overlap or leave no "
                                            "room for the kerf", a["part"]))
    return out


def check_bom(design, plans, bom, catalog):
    """The BOM equals the cut plans plus fasteners and finish."""
    out, lines = [], {l["sku"]: l for l in bom["lines"]}
    for plan in plans["plans"]:
        line = lines.get(plan["sku"])
        if line is None:
            out.append(_err("bom", f"no BOM line for {plan['sku']}", plan["sku"]))
        elif line["to_buy"] != len(plan["stock"]):
            out.append(_err("bom", f"{plan['sku']}: BOM buys {line['to_buy']}, cut plan uses {len(plan['stock'])}",
                            plan["sku"]))
    for sku, count in fastener_counts(design).items():
        line = lines.get(sku)
        if line is None or abs(line["needed"] - count) > EPS:
            out.append(_err("bom", f"{sku}: BOM needs {line and line['needed']}, joints need {count}", sku))
    planned = {p["sku"] for p in plans["plans"]}
    for sku, line in lines.items():
        item = catalog.item(sku)
        if item is None:
            out.append(_err("bom", f"BOM line for unknown stock item {sku}", sku))
        elif abs(line["cost"] - round(line["to_buy"] * item["price"], 2)) > 0.005:
            out.append(_err("bom", f"{sku}: cost does not equal quantity times price", sku))
        if line["source"] == "cutplan" and sku not in planned:
            out.append(_err("bom", f"{sku}: BOM line has no cut plan", sku))
    if abs(bom["total_cost"] - round(sum(l["cost"] for l in bom["lines"]), 2)) > 0.005:
        out.append(_err("bom", "total cost is not the sum of the lines"))
    return out


def check_steps_dag(steps):
    try:
        topological(copy.deepcopy(steps))
    except CycleError as e:
        return [_err("steps_dag", str(e))]
    return []


def check_steps_order(design, steps):
    """Every joint is built by a step, and every part of it is cut by an earlier step."""
    out = []
    try:
        topological(copy.deepcopy(steps))
    except CycleError:
        return out  # reported by steps_dag
    cut_step = {}
    for s in steps:
        if s["kind"] == "cut":
            for pid in s["parts"]:
                cut_step[pid] = s["id"]
    built = set()
    for s in steps:
        if s["kind"] == "cut":
            continue
        before = ancestors(steps, s["id"])
        for j in s["joints"]:
            built.add(j)
            joint = design["joints"][j]
            for pid in joint["a"] + joint["b"]:
                if cut_step.get(pid) not in before:
                    out.append(_err("steps_order", f"step {s['id']} joins {pid} before it is cut", s["id"]))
    for i in range(len(design["joints"])):
        if i not in built:
            out.append(_err("steps_order", f"joint {i + 1} is built by no step"))
    return out


def run_checks(doc, catalog, plans=None, bom=None, steps=None) -> list[Issue]:
    """Run every check. `plans`, `bom` and `steps` override the derived ones (used by the mutants)."""
    issues = [_err("schema", m) for m in schema_errors(doc)]
    if issues:
        return issues
    try:
        design = resolve(doc)
    except ExpressionError as e:
        return [_err("expressions", str(e))]
    issues += check_stock_fit(design, catalog)
    issues += check_closure(design)
    issues += check_joints(design)
    issues += check_floating(design)
    issues += check_overlap(design)
    plans = plans if plans is not None else build_cut_plans(design, catalog)
    issues += check_cuts_cover(design, plans)
    issues += check_cuts_fit(design, plans)
    bom = bom if bom is not None else build_bom(design, plans, catalog)
    issues += check_bom(design, plans, bom, catalog)
    steps = steps if steps is not None else build_steps(design, catalog)
    issues += check_steps_dag(steps)
    issues += check_steps_order(design, steps)
    return issues
