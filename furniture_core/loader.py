"""Load a design document, validate it against schema v1, resolve parameters and repeats."""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from jsonschema import Draft7Validator

from .expr import ExpressionError, evaluate, resolve_parameters, to_int

SCHEMA_PATH = Path(__file__).resolve().parent / "schema" / "design_v1.json"
REPO_ROOT = Path(__file__).resolve().parent.parent


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text())


def load_yaml(path) -> dict:
    with open(path) as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: design document must be a mapping")
    return doc


def find_design(name_or_path: str) -> Path:
    """A path to a design file, or a slug of a design in `designs/`."""
    p = Path(name_or_path)
    if p.exists():
        return p
    candidate = REPO_ROOT / "designs" / f"{name_or_path}.yaml"
    if candidate.exists():
        return candidate
    raise FileNotFoundError(f"no design file or slug {name_or_path!r}")


def schema_errors(doc) -> list[str]:
    validator = Draft7Validator(load_schema())
    out = []
    for err in sorted(validator.iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path]):
        where = "/".join(str(p) for p in err.absolute_path) or "(document)"
        out.append(f"{where}: {err.message}")
    return out


def _as_list(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else [value]


def resolve(doc: dict) -> dict:
    """Evaluate every expression and expand repeats into plain part instances.

    The result holds floats in millimetres: params, overall, parts (one record per
    physical part, ids `base` or `base_1..base_n`), joints (a and b as instance id lists)."""
    params = resolve_parameters(doc.get("parameters", {}))

    def num(expr, what):
        try:
            return evaluate(expr, params)
        except ExpressionError as e:
            raise ExpressionError(f"{what}: {e}") from None

    overall = {k: num(doc["overall"][k], f"overall.{k}") for k in ("w", "d", "h")}
    parts, groups, seen = [], {}, set()
    for raw in doc["parts"]:
        pid = raw["id"]
        what = f"part {pid}"
        if "repeat" in raw:
            n = to_int(num(raw["repeat"]["n"], f"{what}.repeat.n"), f"{what}.repeat.n")
            if n < 1:
                raise ExpressionError(f"{what}.repeat.n must be at least 1")
            pitch = [num(x, f"{what}.repeat.pitch") for x in raw["repeat"]["pitch"]]
        else:
            n, pitch = 1, [0.0, 0.0, 0.0]
        pos = [num(x, f"{what}.box.pos") for x in raw["box"]["pos"]]
        size = [num(x, f"{what}.box.size") for x in raw["box"]["size"]]
        dims = {k: num(raw[k], f"{what}.{k}") for k in ("l", "w", "t")}
        groups[pid] = []
        for i in range(n):
            iid = f"{pid}_{i + 1}" if "repeat" in raw else pid
            if iid in seen:
                raise ExpressionError(f"duplicate part id {iid!r}")
            seen.add(iid)
            groups[pid].append(iid)
            parts.append(
                {
                    "id": iid,
                    "base": pid,
                    "layer": raw["layer"],
                    "material": raw["material"],
                    **dims,
                    "grain": raw.get("grain", "none"),
                    "pos": [pos[k] + i * pitch[k] for k in range(3)],
                    "size": list(size),
                    "mitre": raw.get("mitre"),
                }
            )

    def expand(tokens):
        out = []
        for tok in _as_list(tokens):
            out.extend(groups.get(tok, [tok]))
        return out

    joints = []
    for j in doc.get("joints", []):
        rec = {"type": j["type"], "a": expand(j["a"]), "b": expand(j["b"]), "glue": j.get("glue", False)}
        for key in ("depth", "weld_length"):
            if key in j:
                rec[key] = num(j[key], f"joint {j['type']}.{key}")
        if "fasteners" in j:
            f = j["fasteners"]
            rec["fasteners"] = {"sku": f["sku"]}
            for key in ("qty", "spacing"):
                if key in f:
                    rec["fasteners"][key] = num(f[key], f"joint {j['type']}.fasteners.{key}")
        joints.append(rec)

    finish = []
    for f in doc.get("finish", []):
        finish.append({"parts": expand(f["parts"]), "sand": list(f.get("sand", [])), "coats": list(f.get("coats", []))})

    return {
        "slug": doc["slug"],
        "name": doc["name"],
        "params": params,
        "overall": overall,
        "materials": doc["materials"],
        "parts": parts,
        "joints": joints,
        "finish": finish,
    }
