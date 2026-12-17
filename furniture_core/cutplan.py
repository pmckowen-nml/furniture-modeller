"""Cut plans: 1D best-fit decreasing (boards, tube, webbing) and 2D guillotine nesting with grain (sheets, foam).

The 2D packer is our own guillotine free-rectangle packer. docs/PRIOR-ART.md chooses PackingSolver for it; that
swap is not done (see README), so the plan format here stays solver neutral: sheet, placements with x/y/w/h,
rotated flag. Mitred parts carry their long-point length in `l`, which is the length cut from stock."""
from __future__ import annotations

from .catalog import PLAN_1D, PLAN_2D

EPS = 1e-9


def stock_item(design: dict, catalog, part: dict):
    mat = design["materials"].get(part["material"])
    return catalog.item(mat["stock"]) if mat else None


def plan_1d(sku: str, item: dict, params: dict, pieces: list[tuple[str, float]]):
    """Best-fit decreasing. A stock piece holds sum(len) + kerf * (n - 1) <= length - 2 * end_trim."""
    kerf, trim = params.get("kerf", 0.0), params.get("end_trim", 0.0)
    cap = item["length"] - 2 * trim
    bins, unplaced = [], []
    for pid, length in sorted(pieces, key=lambda p: (-p[1], p[0])):
        if length > cap + EPS:
            unplaced.append({"part": pid, "reason": f"length {length:.1f} exceeds usable stock length {cap:.1f}"})
            continue
        best = None
        for b in bins:
            need = length + (kerf if b["cuts"] else 0.0)
            rem = cap - b["used"] - need
            if rem >= -EPS and (best is None or rem < best[0]):
                best = (rem, b)
        if best is None:
            bins.append({"cuts": [{"part": pid, "length": length}], "used": length})
        else:
            b = best[1]
            b["used"] += length + (kerf if b["cuts"] else 0.0)
            b["cuts"].append({"part": pid, "length": length})
    stock = [
        {"n": i + 1, "cuts": b["cuts"], "used": round(b["used"], 3), "offcut": round(cap - b["used"], 3)}
        for i, b in enumerate(bins)
    ]
    plan = {"sku": sku, "kind": "1d", "stock_length": item["length"], "kerf": kerf, "end_trim": trim, "stock": stock}
    return plan, unplaced


def _orientations(part: dict):
    """Placed (x extent, y extent, rotated) options. x runs along the sheet length, the grain direction."""
    l, w = part["l"], part["w"]
    grain = part.get("grain", "none")
    if grain == "l":
        return [(l, w, False)]
    if grain == "w":
        return [(w, l, True)]
    return [(l, w, False), (w, l, True)]


def plan_2d(sku: str, item: dict, params: dict, parts: list[dict]):
    """Guillotine free-rectangle packing. Each item occupies its size plus one kerf; the sheet gets one kerf of
    slack so a part that spans the sheet still fits. Splits keep every free rectangle guillotine-cuttable."""
    kerf = params.get("kerf", 0.0)
    sheet_w, sheet_h = item["size"][1], item["size"][0]  # x along the length (grain), y across
    sheets, unplaced = [], []
    order = sorted(parts, key=lambda p: (-(p["l"] * p["w"]), p["id"]))
    for part in order:
        opts = _orientations(part)
        choice = None  # (score, sheet index, free index, option)
        for si, sh in enumerate(sheets):
            for fi, (fx, fy, fw, fh) in enumerate(sh["free"]):
                for (pw, ph, rot) in opts:
                    if pw + kerf <= fw + EPS and ph + kerf <= fh + EPS:
                        score = (min(fw - pw - kerf, fh - ph - kerf), max(fw - pw - kerf, fh - ph - kerf))
                        if choice is None or score < choice[0]:
                            choice = (score, si, fi, (pw, ph, rot))
            if choice is not None:
                break  # first sheet that takes it
        if choice is None:
            fits = [(pw, ph, rot) for (pw, ph, rot) in opts if pw <= sheet_w + EPS and ph <= sheet_h + EPS]
            if not fits:
                unplaced.append({"part": part["id"], "reason": f"{part['l']:.1f} x {part['w']:.1f} does not fit a "
                                 f"{sheet_w:.1f} x {sheet_h:.1f} sheet with grain {part.get('grain', 'none')}"})
                continue
            sheets.append({"free": [(0.0, 0.0, sheet_w + kerf, sheet_h + kerf)], "placements": []})
            choice = (None, len(sheets) - 1, 0, fits[0])
        _, si, fi, (pw, ph, rot) = choice
        sh = sheets[si]
        fx, fy, fw, fh = sh["free"].pop(fi)
        sh["placements"].append(
            {"part": part["id"], "x": fx, "y": fy, "w": pw, "h": ph, "rotated": rot}
        )
        sw, sh_ = pw + kerf, ph + kerf
        if fw - sw < fh - sh_:  # split along the shorter leftover axis
            right = (fx + sw, fy, fw - sw, sh_)
            top = (fx, fy + sh_, fw, fh - sh_)
        else:
            right = (fx + sw, fy, fw - sw, fh)
            top = (fx, fy + sh_, sw, fh - sh_)
        for rect in (right, top):
            if rect[2] > EPS and rect[3] > EPS:
                sh["free"].append(rect)
    stock = []
    for i, sh in enumerate(sheets):
        used = sum(p["w"] * p["h"] for p in sh["placements"])
        stock.append(
            {
                "n": i + 1,
                "placements": sh["placements"],
                "used_area": round(used, 3),
                "offcut_area": round(sheet_w * sheet_h - used, 3),
            }
        )
    plan = {"sku": sku, "kind": "2d", "sheet": [sheet_w, sheet_h], "kerf": kerf, "stock": stock}
    return plan, unplaced


def build_cut_plans(design: dict, catalog) -> dict:
    """{'plans': [one plan per stock sku, sorted by sku], 'unplaced': [{part, reason}]}."""
    by_sku: dict = {}
    unplaced = []
    for part in design["parts"]:
        item = stock_item(design, catalog, part)
        if item is None:
            unplaced.append({"part": part["id"], "reason": "no stock item for its material"})
            continue
        if item["class"] not in PLAN_1D | PLAN_2D:
            unplaced.append({"part": part["id"], "reason": f"class {item['class']} is not cut from stock"})
            continue
        by_sku.setdefault(item["sku"], []).append(part)
    plans = []
    for sku in sorted(by_sku):
        item = catalog.item(sku)
        params = catalog.class_params(item["class"])
        if item["class"] in PLAN_1D:
            plan, bad = plan_1d(sku, item, params, [(p["id"], p["l"]) for p in by_sku[sku]])
        else:
            plan, bad = plan_2d(sku, item, params, by_sku[sku])
        plans.append(plan)
        unplaced.extend(bad)
    return {"plans": plans, "unplaced": sorted(unplaced, key=lambda u: u["part"])}
