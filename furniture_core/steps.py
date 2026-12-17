"""Build steps: a DAG generated from parts, joints, finish and layers.

cut (per material) -> join (per joint) -> finish -> install suspension -> padding -> upholstery.
Joints that touch a suspension, padding or upholstery part are built by that layer's install step, so finish
comes first where it would collide with upholstery."""
from __future__ import annotations

import heapq

LATE_LAYERS = ["suspension", "padding", "upholstery"]
TRADE_BY_CLASS = {"lumber": "wood", "sheet": "wood", "tube": "weld", "webbing": "upholstery", "foam": "cushion"}
TOOLS_BY_CLASS = {
    "lumber": ["tape measure", "mitre saw"],
    "sheet": ["track saw or table saw", "tape measure"],
    "tube": ["chop saw or band saw", "tape measure"],
    "webbing": ["scissors"],
    "foam": ["electric knife"],
}
WELD_TYPES = {"fillet_weld", "butt_weld", "mitre_weld"}


class CycleError(ValueError):
    pass


def _step(sid, kind, trade, title, parts, depends, minutes, phase, tools=(), joints=()):
    return {
        "id": sid,
        "kind": kind,
        "trade": trade,
        "title": title,
        "parts": sorted(parts),
        "tools": list(tools),
        "depends_on": sorted(set(depends)),
        "est_minutes": int(minutes),
        "phase": phase,
        "joints": list(joints),
    }


def build_steps(design: dict, catalog) -> list[dict]:
    by_id = {p["id"]: p for p in design["parts"]}
    mat_class = {m: spec["class"] for m, spec in design["materials"].items()}
    steps, cut_of = [], {}

    by_mat: dict = {}
    for p in design["parts"]:
        by_mat.setdefault(p["material"], []).append(p["id"])
    for mat in sorted(by_mat):
        cls = mat_class.get(mat, "lumber")
        sid = f"cut-{mat}"
        steps.append(_step(sid, "cut", TRADE_BY_CLASS.get(cls, "wood"), f"Cut {mat}", by_mat[mat], [],
                           10 + 3 * len(by_mat[mat]), 0, TOOLS_BY_CLASS.get(cls, [])))
        for pid in by_mat[mat]:
            cut_of[pid] = sid

    layer_of = {p["id"]: p["layer"] for p in design["parts"]}
    join_steps, late = [], {name: [] for name in LATE_LAYERS}
    for i, joint in enumerate(design["joints"]):
        ids = [x for x in joint["a"] + joint["b"] if x in by_id]
        layers = [layer_of[x] for x in ids if layer_of[x] in LATE_LAYERS]
        if layers:
            late[max(layers, key=LATE_LAYERS.index)].append(i)
            continue
        trade = "weld" if joint["type"] in WELD_TYPES else "wood"
        sid = f"join-{i + 1:02d}-{joint['type']}"
        steps.append(_step(sid, "join", trade, f"Join: {joint['type'].replace('_', ' ')}", ids,
                           [cut_of[x] for x in ids], 5 + 2 * len(ids), 1, joints=[i]))
        join_steps.append(sid)

    finish_steps = []
    for i, entry in enumerate(design["finish"]):
        ids = [x for x in entry["parts"] if x in by_id]
        deps = [s["id"] for s in steps if s["kind"] == "join" and set(s["parts"]) & set(ids)]
        deps += [cut_of[x] for x in ids]
        sid = f"finish-{i + 1:02d}"
        steps.append(_step(sid, "finish", "finish", f"Sand and finish {len(ids)} parts", ids, deps, 20 + 4 * len(ids), 2))
        finish_steps.append(sid)

    previous = finish_steps or join_steps
    for idx, layer in enumerate(LATE_LAYERS):
        ids = {p["id"] for p in design["parts"] if p["layer"] == layer}
        for j in late[layer]:
            ids |= {x for x in design["joints"][j]["a"] + design["joints"][j]["b"] if x in by_id}
        if not ids:
            continue
        sid = f"install-{layer}"
        trade = "upholstery" if layer != "padding" else "cushion"
        steps.append(_step(sid, "install", trade, f"Install {layer}", ids, list(previous) + [cut_of[x] for x in ids],
                           10 + 3 * len(ids), 3 + idx, joints=late[layer]))
        previous = [sid]

    return topological(steps)


def topological(steps: list[dict]) -> list[dict]:
    """Kahn's algorithm, ties broken by (phase, generation order). Raises CycleError on a cycle or a bad edge."""
    index = {s["id"]: n for n, s in enumerate(steps)}
    for s in steps:
        for d in s["depends_on"]:
            if d not in index:
                raise CycleError(f"step {s['id']} depends on unknown step {d}")
    indeg = {s["id"]: len(s["depends_on"]) for s in steps}
    children: dict = {s["id"]: [] for s in steps}
    for s in steps:
        for d in s["depends_on"]:
            children[d].append(s["id"])
    heap = [(s["phase"], index[s["id"]], s["id"]) for s in steps if indeg[s["id"]] == 0]
    heapq.heapify(heap)
    out = []
    while heap:
        _, _, sid = heapq.heappop(heap)
        out.append(steps[index[sid]])
        for c in children[sid]:
            indeg[c] -= 1
            if indeg[c] == 0:
                heapq.heappush(heap, (steps[index[c]]["phase"], index[c], c))
    if len(out) != len(steps):
        raise CycleError("steps contain a cycle: " + ", ".join(sorted(s for s, n in indeg.items() if n > 0)))
    for n, s in enumerate(out, 1):
        s["n"] = n
    return out


def ancestors(steps: list[dict], sid: str) -> set:
    """All steps `sid` depends on, directly or not. Tolerates cycles."""
    by_id = {s["id"]: s for s in steps}
    seen, stack = set(), list(by_id[sid]["depends_on"]) if sid in by_id else []
    while stack:
        cur = stack.pop()
        if cur in seen or cur not in by_id:
            continue
        seen.add(cur)
        stack.extend(by_id[cur]["depends_on"])
    return seen
