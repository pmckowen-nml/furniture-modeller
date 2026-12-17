"""Bill of materials: stock from the cut plans, fasteners from the joints, finish from the surface area."""
from __future__ import annotations

import math

from .geometry import contact_dims, joint_pairs, parts_by_id


def _line(item: dict, needed: float, measure: str, to_buy: int, purchased: float, source: str) -> dict:
    return {
        "sku": item["sku"],
        "name": item["name"],
        "class": item["class"],
        "unit": item["unit"],
        "measure": measure,
        "needed": round(needed, 3),
        "purchased": round(purchased, 3),
        "to_buy": to_buy,
        "waste": round(1 - needed / purchased, 4) if purchased else 0.0,
        "cost": round(to_buy * item["price"], 2),
        "source": source,
    }


def fastener_counts(design: dict) -> dict:
    """sku -> number of fasteners, over the touching pairs of every joint."""
    by_id = parts_by_id(design)
    counts: dict = {}
    for joint in design["joints"]:
        f = joint.get("fasteners")
        if not f:
            continue
        for ia, ib in joint_pairs(design, joint):
            if "spacing" in f:
                length = contact_dims(by_id[ia], by_id[ib])[0]
                n = math.ceil(length / f["spacing"]) + 1
            else:
                n = int(round(f.get("qty", 1)))
            counts[f["sku"]] = counts.get(f["sku"], 0) + n
    return counts


def finish_demand(design: dict) -> dict:
    """product sku -> square metres of surface times coats."""
    by_id = parts_by_id(design)
    demand: dict = {}
    for entry in design["finish"]:
        area = 0.0
        for pid in entry["parts"]:
            p = by_id.get(pid)
            if p:
                area += 2 * (p["l"] * p["w"] + p["l"] * p["t"] + p["w"] * p["t"])
        for coat in entry["coats"]:
            demand[coat["product"]] = demand.get(coat["product"], 0.0) + area / 1e6 * coat["n"]
    return demand


def build_bom(design: dict, plans: dict, catalog) -> dict:
    lines = []
    for plan in plans["plans"]:
        item = catalog.item(plan["sku"])
        n = len(plan["stock"])
        if plan["kind"] == "1d":
            needed = sum(c["length"] for s in plan["stock"] for c in s["cuts"])
            lines.append(_line(item, needed, "length_mm", n, n * item["length"], "cutplan"))
        else:
            needed = sum(p["w"] * p["h"] for s in plan["stock"] for p in s["placements"])
            area = plan["sheet"][0] * plan["sheet"][1]
            lines.append(_line(item, needed, "area_mm2", n, n * area, "cutplan"))
    for sku, count in sorted(fastener_counts(design).items()):
        item = catalog.item(sku)
        if item is None:
            continue
        waste = catalog.class_params(item["class"]).get("waste", 0.0)
        packs = max(1, math.ceil(count * (1 + waste) / item["pack"] - 1e-9))
        lines.append(_line(item, count, "count", packs, packs * item["pack"], "joints"))
    for sku, m2 in sorted(finish_demand(design).items()):
        item = catalog.item(sku)
        if item is None:
            continue
        waste = catalog.class_params(item["class"]).get("waste", 0.0)
        units = max(1, math.ceil(m2 * (1 + waste) / item["coverage_m2"] - 1e-9))
        lines.append(_line(item, m2, "m2_coats", units, units * item["coverage_m2"], "finish"))
    lines.sort(key=lambda l: l["sku"])
    return {"lines": lines, "total_cost": round(sum(l["cost"] for l in lines), 2)}
