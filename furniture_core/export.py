"""Game export (`export.game`, format `furniture-game/2`): everything the sim needs so GDScript never recomputes.

Parts with size, position, rotation, material and shape; stock items; the derived cut plans; joints with the mating
transform and consumables; the step DAG with station, tool and estimate; the finish schedule. Read-only derivation."""
from __future__ import annotations

from .cutplan import build_cut_plans
from .geometry import bounding_box, contact_dims, extents, joint_pairs, parts_by_id
from .steps import build_steps

FORMAT = "furniture-game/2"
LAYERS = ["frame", "joints", "panels", "suspension", "padding", "upholstery", "hardware", "finish"]

CUT_STATION = {"lumber": "mitre-saw", "tube": "chop-saw", "sheet": "table-saw", "foam": "foam-cutter",
               "webbing": "fabric-table"}
INSTALL_STATION = {"suspension": "assembly-bench", "padding": "assembly-bench", "upholstery": "sewing-machine"}


def weld_lengths(design: dict) -> list[dict]:
    """Weld length per weld joint: the given length, else 2(a + b) of each contact face [G, docs/PRIOR-ART.md]."""
    by_id = parts_by_id(design)
    out = []
    for i, j in enumerate(design["joints"]):
        if not j["type"].endswith("_weld"):
            continue
        if "weld_length" in j:
            total = j["weld_length"]
        else:
            total = sum(2 * sum(contact_dims(by_id[a], by_id[b])) for a, b in joint_pairs(design, j))
        out.append({"joint": i + 1, "type": j["type"], "weld_length_mm": round(total, 3)})
    return out


def _r(values) -> list[float]:
    return [round(v, 3) for v in values]


def _step_station(step: dict, design: dict, by_id: dict) -> str:
    kind = step["kind"]
    if kind == "cut":
        cls = design["materials"][by_id[step["parts"][0]]["material"]]["class"]
        return CUT_STATION.get(cls, "mitre-saw")
    if kind == "join":
        return "weld-table" if step["trade"] == "weld" else "assembly-bench"
    if kind == "finish":
        return "finish-booth"
    return INSTALL_STATION.get(step["id"].removeprefix("install-"), "assembly-bench")


def _shape(part: dict, cls: str, item) -> dict:
    size = part["size"]
    if cls == "tube":
        axis = max(range(3), key=lambda k: size[k])
        return {"kind": "tube", "axis": "xyz"[axis], "wall_mm": (item or {}).get("wall", 2.0)}
    if part.get("mitre"):
        return {"kind": "mitred", "mitre_deg": {"a": part["mitre"].get("a", 0), "b": part["mitre"].get("b", 0)}}
    return {"kind": "box"}


def _mating(a: dict, b: dict, appear: dict) -> dict:
    """The later part (ties: b) moves along the contact normal, the axis of least overlap, to its place."""
    mover, fixed = (a, b) if appear[a["id"]] > appear[b["id"]] else (b, a)
    ext = extents(a, b)
    axis = min(range(3), key=lambda k: ext[k])
    sign = 1 if fixed["pos"][axis] + fixed["size"][axis] / 2 >= mover["pos"][axis] + mover["size"][axis] / 2 else -1
    approach = [0, 0, 0]
    approach[axis] = sign
    lo = [max(a["pos"][k], b["pos"][k]) for k in range(3)]
    return {
        "mover": mover["id"],
        "fixed": fixed["id"],
        "mover_to_pos_mm": _r(mover["pos"]),
        "approach": approach,
        "contact_pos_mm": _r(lo),
        "contact_size_mm": _r([max(e, 0.0) for e in ext]),
    }


def export_game(design: dict, catalog, steps=None) -> dict:
    steps = steps if steps is not None else build_steps(design, catalog)
    by_id = parts_by_id(design)
    plans = build_cut_plans(design, catalog)
    cut_ref = {}
    for plan in plans["plans"]:
        for s in plan["stock"]:
            for c in s["cuts"] if plan["kind"] == "1d" else s["placements"]:
                cut_ref[c["part"]] = {"sku": plan["sku"], "stock_n": s["n"]}

    # A part appears in the scrubber at the first join or install step that handles it, else at its cut.
    appear = {}
    for s in steps:
        if s["kind"] in ("join", "install"):
            for pid in s["parts"]:
                appear.setdefault(pid, s["n"])
    for s in steps:
        for pid in s["parts"]:
            appear.setdefault(pid, s["n"])

    skus = sorted({design["materials"][p["material"]]["stock"] for p in design["parts"]})
    skus += sorted({j["fasteners"]["sku"] for j in design["joints"] if "fasteners" in j})
    skus += sorted({c["product"] for f in design["finish"] for c in f["coats"]})
    stock = []
    for sku in dict.fromkeys(skus):
        item = catalog.item(sku)
        if item is not None:
            stock.append({k: v for k, v in item.items() if k != "source"})

    parts = []
    for p in design["parts"]:
        mat = design["materials"][p["material"]]
        part = {
            "id": p["id"], "base": p["base"], "layer": p["layer"], "material": p["material"], "class": mat["class"],
            "stock_sku": mat["stock"], "pos_mm": _r(p["pos"]), "size_mm": _r(p["size"]),
            "rotation_deg": [0.0, 0.0, 0.0], "shape": _shape(p, mat["class"], catalog.item(mat["stock"])),
            "grain": p["grain"], "cut_length_mm": round(p["l"], 3), "appear_step": appear[p["id"]],
        }
        if p["id"] in cut_ref:
            part["cut_ref"] = cut_ref[p["id"]]
        parts.append(part)

    welds = {w["joint"]: w for w in weld_lengths(design)}
    joints = []
    for i, j in enumerate(design["joints"]):
        step = next((s["id"] for s in steps if i in s["joints"]), None)
        pairs = [{"a": a, "b": b, **_mating(by_id[a], by_id[b], appear)} for a, b in joint_pairs(design, j)]
        consumables = {"glue": bool(j["glue"])}
        if "fasteners" in j:
            consumables["fasteners"] = dict(j["fasteners"])
        if i + 1 in welds:
            consumables["weld_length_mm"] = welds[i + 1]["weld_length_mm"]
        joint = {"n": i + 1, "type": j["type"], "a": j["a"], "b": j["b"], "step": step, "pairs": pairs,
                 "consumables": consumables}
        if "depth" in j:
            joint["depth_mm"] = round(j["depth"], 3)
        joints.append(joint)

    out_steps = [
        {
            "n": s["n"], "id": s["id"], "kind": s["kind"], "trade": s["trade"], "title": s["title"],
            "parts": s["parts"], "joints": [k + 1 for k in s["joints"]], "depends_on": s["depends_on"],
            "station": _step_station(s, design, by_id), "tool": (s["tools"] or [None])[0], "tools": s["tools"],
            "est_minutes": s["est_minutes"],
            "visible_parts": sum(1 for v in appear.values() if v <= s["n"]),
        }
        for s in steps
    ]

    lo, hi = bounding_box(design["parts"])
    return {
        "format": FORMAT,
        "slug": design["slug"],
        "name": design["name"],
        "overall_mm": [design["overall"]["w"], design["overall"]["d"], design["overall"]["h"]],
        "bbox_mm": {"min": _r(lo), "max": _r(hi), "size": _r([hi[k] - lo[k] for k in range(3)])},
        "layers": LAYERS,
        "parts": parts,
        "stock": stock,
        "cut_plans": plans,
        "joints": joints,
        "steps": out_steps,
        "finish": [{"parts": f["parts"], "sand": f["sand"], "coats": f["coats"]} for f in design["finish"]],
        "cover": {"panels": [], "seams": [j["n"] for j in joints if j["type"] == "seam"]},
        "welds": list(welds.values()),
    }
