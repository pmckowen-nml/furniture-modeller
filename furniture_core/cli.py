"""`furniture` CLI over files: check, bom, cuts, steps, export. Every subcommand takes --json."""
from __future__ import annotations

import argparse
import json
import sys

import yaml

from .bom import build_bom
from .catalog import lint_catalog, load_catalog
from .checks import failed_checks, run_checks
from .cutplan import build_cut_plans
from .export import export_game
from .loader import find_design, load_yaml, resolve, schema_errors
from .steps import build_steps
from .units import format_inches


def _dump(obj) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True))


def _load(args):
    """(doc, design, catalog); raises on a missing file or an invalid document."""
    catalog = load_catalog(args.catalog)
    doc = load_yaml(find_design(args.design))
    errors = schema_errors(doc)
    if errors:
        raise ValueError("invalid design document:\n  " + "\n  ".join(errors))
    return doc, resolve(doc), catalog


def cmd_check(args) -> int:
    catalog = load_catalog(args.catalog)
    doc = load_yaml(find_design(args.design))
    issues = run_checks(doc, catalog)
    lint = lint_catalog(catalog)
    bad = failed_checks(issues)
    result = {
        "design": doc.get("slug"),
        "ok": not bad and not lint,
        "failed": sorted(bad),
        "issues": [i.to_dict() for i in issues],
        "catalog_lint": lint,
    }
    if args.json:
        _dump(result)
    else:
        print(f"{result['design']}: {'ok' if result['ok'] else 'FAILED'}")
        for i in issues:
            print(f"  [{i.severity}] {i.check}: {i.message}")
        for m in lint:
            print(f"  [catalog] {m}")
    return 0 if result["ok"] else 1


def cmd_bom(args) -> int:
    _, design, catalog = _load(args)
    bom = build_bom(design, build_cut_plans(design, catalog), catalog)
    if args.json:
        _dump(bom)
        return 0
    for l in bom["lines"]:
        print(f"{l['to_buy']:>4} {l['unit']:<5} {l['sku']:<28} waste {l['waste'] * 100:5.1f}%  ${l['cost']:.2f}")
    print(f"total ${bom['total_cost']:.2f}")
    return 0


def cmd_cuts(args) -> int:
    _, design, catalog = _load(args)
    plans = build_cut_plans(design, catalog)
    if args.json:
        _dump(plans)
        return 0
    for plan in plans["plans"]:
        print(f"{plan['sku']} ({plan['kind']}), kerf {plan['kerf']} mm")
        for s in plan["stock"]:
            if plan["kind"] == "1d":
                cuts = ", ".join(f"{c['part']} {format_inches(c['length'])}" for c in s["cuts"])
                print(f"  #{s['n']}: {cuts}; offcut {format_inches(s['offcut'])}")
            else:
                cuts = ", ".join(f"{c['part']} @({c['x']:.0f},{c['y']:.0f})" for c in s["placements"])
                print(f"  #{s['n']}: {cuts}")
    for u in plans["unplaced"]:
        print(f"UNPLACED {u['part']}: {u['reason']}")
    return 0


def cmd_steps(args) -> int:
    _, design, catalog = _load(args)
    steps = build_steps(design, catalog)
    if args.json:
        _dump(steps)
        return 0
    for s in steps:
        print(f"{s['n']:>2}. [{s['trade']}] {s['title']} ({len(s['parts'])} parts, ~{s['est_minutes']} min)")
    return 0


def cmd_export(args) -> int:
    if args.format not in ("game", "furniture-game/2"):
        print(f"furniture: unknown export format {args.format!r} (only: game)", file=sys.stderr)
        return 2
    _, design, catalog = _load(args)
    data = export_game(design, catalog)
    text = json.dumps(data, indent=2, sort_keys=True)
    if args.output:
        with open(args.output, "w") as fh:
            fh.write(text + "\n")
    else:
        print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="furniture", description="Furniture as data: BOM, cut plans, steps, checks.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn, help_ in [
        ("check", cmd_check, "run every check; exit 1 on a failure"),
        ("bom", cmd_bom, "bill of materials"),
        ("cuts", cmd_cuts, "1D and 2D cut plans"),
        ("steps", cmd_steps, "build steps in order"),
        ("export", cmd_export, "viewer JSON (export.game)"),
    ]:
        p = sub.add_parser(name, help=help_)
        p.add_argument("design", help="path to a design file, or a slug in designs/")
        p.add_argument("--json", action="store_true", help="machine-readable output")
        p.add_argument("--catalog", default=None, help="catalog directory (default: ./catalog in the repo)")
        if name == "export":
            p.add_argument("--format", default="game", help="export format: game (furniture-game/2)")
            p.add_argument("-o", "--output", default=None, help="write to a file instead of stdout")
        p.set_defaults(fn=fn)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (FileNotFoundError, ValueError, OSError, yaml.YAMLError) as e:
        print(f"furniture: {e}", file=sys.stderr)
        return 2
