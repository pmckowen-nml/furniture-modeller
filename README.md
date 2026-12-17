# furniture-modeller

Design a piece of furniture **as data**, and get everything needed to build it: the bill of materials, the
cutting plans, the build steps in order, and a set of checks that prove the design is buildable. A Godot
workshop then shows the same document in 3D, one build step at a time.

It covers the frame (woodworking or welding) today; cushions and sewn covers are modelled in the schema and
are the next derivations.

## Why

A furniture plan is usually a drawing plus a cut list someone typed by hand, and the two drift apart. Here
there is one source of truth, a small YAML document with parameters and expressions, and every other artefact
is derived from it. Change `shelves: 4` to `shelves: 5` and the BOM, cut plans, steps and 3D view all follow.

## Quick start

Python 3.10+.

```sh
uv venv && uv pip install -e . pytest        # or: python -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/furniture check bookcase
.venv/bin/furniture bom steel-bench
.venv/bin/furniture cuts lounge-chair
.venv/bin/furniture steps bookcase
.venv/bin/furniture export bookcase -o bookcase.json    # the 3D viewer's input
.venv/bin/pytest -q
```

`DESIGN` is a file path or a slug in `designs/`. Exit codes: 0 ok, 1 a check failed, 2 unreadable input.
Every command takes `--json`.

## Worked example

The bookcase (`designs/bookcase.yaml`) is declared with parameters and expressions:

```yaml
parameters:
  width: 30in
  height: 72in
  depth: 11.25in
  shelves: 4
  ply: 18              # actual thickness of nominal 3/4 in plywood
  gap: (height - (shelves + 2) * ply) / (shelves + 1)
parts:
  - {id: shelf, layer: panels, material: ply_birch_18, l: width - 2*ply + 2*dado, w: body_d - 6, t: ply,
     repeat: {n: shelves, pitch: [0, 0, gap + ply]}, ...}
```

and the derivations come out of it:

```console
$ furniture check bookcase
bookcase: ok

$ furniture bom bookcase
   1 pack  brad-18ga-1in                waste  96.0%  $7.00
   1 ea    ply-birch-1q-4x8             waste  53.1%  $48.00
   1 ea    ply-birch-3q-4x8             waste  29.7%  $92.00
   1 pack  pocket-screw-1q25-fine       waste  92.0%  $8.00
   3 ea    poplar-1x2-8ft               waste  31.2%  $28.50
   2 qt    waterborne-poly              waste  14.6%  $48.00
total $231.50

$ furniture cuts bookcase
ply-birch-3q-4x8 (2d), kerf 3.2 mm
  #1: side_1 @(0,0), side_2 @(0,264), bottom @(0,528), top @(0,792), shelf_1 @(741,528), ...
poplar-1x2-8ft (1d), kerf 3.2 mm
  #1: stile_1 72"; offcut 23 1/16"
  #3: rail_1 27", rail_2 27"; offcut 40 29/32"

$ furniture steps bookcase
 1. [wood] Cut ply_back_6 (1 parts, ~13 min)
 2. [wood] Cut ply_birch_18 (8 parts, ~34 min)
 ...
 7. [wood] Join: pocket screw (4 parts, ~13 min)
10. [finish] Sand and finish 12 parts (12 parts, ~68 min)
```

Prices in `catalog/` are placeholders.

## Design notes

- **Schema first.** Designs are validated against a JSON Schema (`furniture_core/schema/design_v1.json`)
  before anything is resolved. Lengths are millimetres unless written with a unit (`30in`); parameters and
  expressions are evaluated by a small, safe expression evaluator (`expr.py`), not `eval`.
- **One module per concern.** `loader` (schema + resolution), `geometry` (boxes, contact, overlap),
  `cutplan` (1D best-fit-decreasing for boards and tube; 2D guillotine packing for sheets, with kerf, trim
  and grain), `bom` (stock, packs, waste), `steps` (a dependency graph of cuts, joins and finishing,
  topologically ordered), `checks`, `export`. The CLI only parses, calls and formats.
- **The verifier is tested against mutants.** There are twelve checks, run in dependency order: schema,
  expressions, stock fit, closure, joints, floating parts, overlap, cuts cover every part, cuts fit the
  stock, BOM matches the plans, steps form a DAG, and steps respect the joints. `tests/mutants.py` holds one
  broken design per check, and each mutant must be caught by its own check *and by no other*. That way a
  check can't pass because a different check happened to cover for it.
- **Golden files** in `tests/golden/` pin the BOM, cut plans and viewer export for each seed design.
  Refresh them with `UPDATE_GOLDEN=1 pytest tests/test_golden.py` and review the diff.
- **The viewer holds no furniture logic.** The Godot game reads only the `export` JSON: part sizes,
  positions, layers, step order, stations and tools. A Godot smoke test checks, for each design, that every
  layer has nodes, that stepping forward and back shows the right part count at every step, and that the
  assembled size matches the design to within 1 mm. A mutant export with one part removed must make the
  smoke test fail.
- `docs/PRIOR-ART.md` records the research behind the choices (packing libraries, material taxonomy, joint
  rules, upholstery numbers), with each claim tagged by how well it is sourced.

## The 3D workshop (Godot 4.7)

See [`game/README.md`](game/README.md) for controls and details. The third-party CC0 models, textures and
HDRI (Poly Haven) are not committed, to keep the repository small. Fetch them, verified against the sha256
in each `MANIFEST.json`, then run the game:

```sh
python game/tools/assets/restore.py
godot --path game -- --design=bookcase
```

## Tests

```sh
.venv/bin/pytest -q                       # 224 passed, 6 skipped (asset tests need restore.py); 230 after restoring
python game/tools/assets/lint.py          # manifests, sha256, licences, material map, workshop models
sh game/tools/ci.sh bundle                # bundled viewer exports equal a fresh export
GODOT=godot sh game/tools/ci.sh smoke     # headless smoke for every seed design
GODOT=godot sh game/tools/ci.sh mutant    # a broken export must fail the smoke
```

CI (GitHub Actions) runs the Python tests on Ubuntu and macOS, then restores the assets and runs the asset
lint, the bundle check, the Godot headless smoke and the mutant check on Ubuntu.

## Known gaps

- The 2D packer is a simple guillotine packer of my own. The plan format doesn't depend on the solver, so
  swapping in PackingSolver only touches `furniture_core/cutplan.py`. The 2D plan doesn't emit ordered
  saw cuts yet.
- Catalog prices are placeholders, and schema v1 boxes are axis-aligned.
- Cushion and cover derivations (foam cuts, fabric layout, yardage) are designed but not built yet.

## Licence

The code is MIT (see `LICENSE`). The models in `game/assets/models/own/` were built for this project and
are CC0. The third-party assets are CC0, from Poly Haven, and are credited in `game/assets/CREDITS.txt`.
