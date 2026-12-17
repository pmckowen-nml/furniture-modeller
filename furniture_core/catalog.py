"""Stock catalog: loads `catalog/*.yaml`, and lints it."""
from __future__ import annotations

from pathlib import Path

import yaml

from .loader import REPO_ROOT

DEFAULT_DIR = REPO_ROOT / "catalog"

PLAN_1D = {"lumber", "tube", "webbing"}
PLAN_2D = {"sheet", "foam"}
COUNTED = {"hardware", "finish", "consumable"}

# US nominal softwood dimension -> actual, in mm (inch values 3/4, 1 1/2, 2 1/2, 3 1/2, 5 1/2, 7 1/4).
NOMINAL_ACTUAL_MM = {"1": 19.05, "2": 38.1, "3": 63.5, "4": 88.9, "6": 139.7, "8": 184.15}

REQUIRED = {
    "lumber": ["section", "length"],
    "tube": ["section", "length"],
    "webbing": ["section", "length"],
    "sheet": ["size", "thickness"],
    "foam": ["size", "thickness"],
    "hardware": ["pack"],
    "finish": ["coverage_m2"],
    "consumable": ["pack"],
}


class Catalog:
    def __init__(self, classes: dict, stock: list[dict]):
        self.classes = classes
        self.stock_list = stock
        self.stock = {}
        for item in stock:
            self.stock.setdefault(item["sku"], item)

    def item(self, sku: str):
        return self.stock.get(sku)

    def class_params(self, cls: str) -> dict:
        return self.classes.get(cls, {})


def load_catalog(directory=None) -> Catalog:
    directory = Path(directory) if directory else DEFAULT_DIR
    classes, stock = {}, []
    for path in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(path.read_text()) or {}
        classes.update(data.get("classes", {}))
        for item in data.get("stock", []):
            stock.append(dict(item, source=path.name))
    return Catalog(classes, stock)


def lint_catalog(catalog: Catalog) -> list[str]:
    errors, seen = [], set()
    for item in catalog.stock_list:
        sku = item.get("sku", "<missing sku>")
        if sku in seen:
            errors.append(f"{sku}: duplicate sku")
        seen.add(sku)
        cls = item.get("class")
        if cls not in REQUIRED:
            errors.append(f"{sku}: unknown class {cls!r}")
            continue
        if cls not in catalog.classes:
            errors.append(f"{sku}: class {cls!r} has no entry under `classes`")
        for key in REQUIRED[cls] + ["name", "unit", "price"]:
            if key not in item:
                errors.append(f"{sku}: missing {key}")
        if not isinstance(item.get("price", 0), (int, float)) or item.get("price", 0) < 0:
            errors.append(f"{sku}: price must be a non-negative number")
        for key in ("section", "size"):
            if key in item and (len(item[key]) != 2 or any(v <= 0 for v in item[key])):
                errors.append(f"{sku}: {key} must be two positive numbers")
        for key in ("length", "thickness", "pack", "coverage_m2"):
            if key in item and not item[key] > 0:
                errors.append(f"{sku}: {key} must be positive")
        nominal = item.get("nominal")
        if cls == "lumber" and nominal and "section" in item:
            try:
                want = sorted(NOMINAL_ACTUAL_MM[p] for p in nominal.split("x"))
            except KeyError:
                errors.append(f"{sku}: unknown nominal size {nominal!r}")
            else:
                if any(abs(a - b) > 0.6 for a, b in zip(sorted(item["section"]), want)):
                    errors.append(f"{sku}: section {item['section']} is not the actual size of nominal {nominal}")
    for cls, params in catalog.classes.items():
        for key in ("kerf", "end_trim", "waste"):
            if key in params and params[key] < 0:
                errors.append(f"class {cls}: {key} must not be negative")
    return errors
