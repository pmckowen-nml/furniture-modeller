"""Axis-aligned box geometry over resolved parts. x is width, y depth (front is 0), z height."""
from __future__ import annotations

from itertools import combinations

TOL = 0.5  # mm


def extents(a: dict, b: dict) -> list[float]:
    """Per axis overlap length of two boxes; negative is the gap between them."""
    return [
        min(a["pos"][k] + a["size"][k], b["pos"][k] + b["size"][k]) - max(a["pos"][k], b["pos"][k]) for k in range(3)
    ]


def touching(a: dict, b: dict, tol: float = TOL) -> bool:
    """Face contact or penetration: no gap on any axis, and real extent on at least two axes."""
    ext = extents(a, b)
    return all(e >= -tol for e in ext) and sum(1 for e in ext if e > tol) >= 2


def penetrating(a: dict, b: dict, tol: float = TOL) -> bool:
    return all(e > tol for e in extents(a, b))


def bounding_box(parts: list[dict]) -> tuple[list[float], list[float]]:
    lo = [min(p["pos"][k] for p in parts) for k in range(3)]
    hi = [max(p["pos"][k] + p["size"][k] for p in parts) for k in range(3)]
    return lo, hi


def contact_dims(a: dict, b: dict) -> list[float]:
    """The two largest overlap extents of touching boxes (the contact face), longest first."""
    ext = sorted((max(e, 0.0) for e in extents(a, b)), reverse=True)
    return ext[:2]


def parts_by_id(design: dict) -> dict:
    return {p["id"]: p for p in design["parts"]}


def joint_pairs(design: dict, joint: dict) -> list[tuple[str, str]]:
    """Touching (a, b) instance pairs of a joint, in id order."""
    by_id = parts_by_id(design)
    pairs = []
    for ia in sorted(joint["a"]):
        for ib in sorted(joint["b"]):
            if ia in by_id and ib in by_id and ia != ib and touching(by_id[ia], by_id[ib]):
                pairs.append((ia, ib))
    return pairs


def components(parts: list[dict]) -> list[list[str]]:
    """Connected groups of parts under `touching`; the largest first."""
    parent = {p["id"]: p["id"] for p in parts}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in combinations(parts, 2):
        if touching(a, b):
            parent[find(a["id"])] = find(b["id"])
    groups: dict = {}
    for p in parts:
        groups.setdefault(find(p["id"]), []).append(p["id"])
    return sorted(groups.values(), key=lambda g: (-len(g), g[0]))
