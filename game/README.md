# Furniture sim (Godot 4.7), slice S1: Guided mode

The game holds no furniture logic: sizes, positions, shapes,
step order, stations and tools come from a `furniture-game/2` export made by the core.

## Run (Mac, Apple silicon, Godot 4.7.2)

```
godot --path game                          # job board, then the workshop
godot --path game -- --design=bookcase     # straight into a bundled design
godot --path game -- --api=http://host:port  # also list designs from the API
```

Renderer: `forward_plus` (Metal on macOS, Vulkan on Linux; it has the ambient occlusion the shop lighting uses), set in `project.godot`; the macOS and Linux export presets
(`export_presets.cfg`) and the headless smoke use the same setting. Controls (keyboard, mouse or trackpad):

| Key | Does |
|---|---|
| WASD, mouse (click to capture) or arrows | walk and look; Esc frees the mouse |
| E | at a station: orbit it (mouse drag or arrows, wheel or pinch zoom). E or Esc to walk away |
| Tab | layer panel |
| X | exploded view |
| V | dimension labels |
| `,` and `.` (or `[` and `]`), Home, End | step back, forward, first, last; the bar at the bottom scrubs too |
| Backspace | back to the job board |

The player walks between stations and orbits only while at one. The plan plinth in the middle holds the piece and
the 1.8 m figure; the station the current step names glows.

## Art

Parts are still generated from the export (`scripts/part_mesh.gd`): bevelled edges, UVs in real millimetres with the
grain along the part, end grain on lumber, plies on sheet edges. Their look comes from `assets/materials/map.json`
(catalog material, by name prefix, to a CC0 texture set, its real tile size and finish). A material with no entry is
drawn magenta and fails the smoke and the lint.

The shop is dressed from `assets/workshop.json`: per station a label, a floor footprint and items. An item is a
downloaded CC0 model (`assets/models/<id>/<id>.gltf`), one of our Blender builds (`assets/models/own/<id>/<id>.glb`),
a stack of stock boards, or a slab; boards and slabs are drawn by the part generator.

```
python game/tools/assets/fetch.py texture|model|hdri ID...     # Poly Haven, CC0; updates MANIFEST.json + CREDITS.txt
blender --background --python game/tools/blender/build_tools.py [-- --only ID...]   # our tools and the 1.8 m figure
python game/tools/assets/lint.py --write-own                    # after a Blender build: refresh models/own/MANIFEST.json
python game/tools/assets/lint.py                                # every file listed, sha256, licence, map, models
game/tools/tour.sh OUT_DIR [SLUG]                               # screenshots (needs a display)
```

| What | Where | Source |
|---|---|---|
| Wood, ply, fabric, concrete, plaster textures (1K) | `assets/materials/` | Poly Haven, CC0 |
| Shop light | `assets/hdri/carpentry_shop_02` | Poly Haven, CC0 |
| Shelving, benches, vise, hand tools, carts, lamps, door | `assets/models/` | Poly Haven, CC0 |
| Mitre saw, chop saw, table saw, foam cutter, sewing machine, weld table, finish booth, clamp rack, figure | `assets/models/own/` | built here in Blender, CC0 |

Every file is listed with its sha256 in the `MANIFEST.json` of its folder; `assets/CREDITS.txt` is generated.

## Data

`game/data/` is derived output: `<slug>.json` per seed design and `index.json`. Never edit by hand:

```
.venv/bin/python -m furniture_core.bundle game/data      # regenerate
.venv/bin/furniture export bookcase --format game --json  # one export
```

`tests/test_game_bundle.py` and CI fail when the bundled files differ from a fresh export or the goldens in
`tests/golden/*.game.json`.

API (assumed shape, no server exists yet): `GET {base}/designs` returns `[{slug, name}]`, and
`GET {base}/designs/{slug}/export.game` returns the export.

## Tests

```
godot --headless --import --path game                                            # exit 0
godot --headless --rendering-method forward_plus --path game res://scenes/smoke.tscn   # all seeds
godot --headless --rendering-method forward_plus --path game res://scenes/smoke.tscn -- --design=bookcase
godot --headless --rendering-method forward_plus --path game res://scenes/smoke.tscn -- --export=FILE
```

The smoke checks per design: the job board lists every bundled seed; every non-empty layer has nodes; hiding a layer
hides its parts; step 0 shows none and the scrubber reaches the last step with the export's part count at each step,
forward and back; the assembled size equals the design's overall within 1 mm; the exploded view moves and restores;
three dimension labels and a 1.8 m figure exist; the workshop builds with every station a step names, the player
starts on foot and orbits only after `go_to`. `game/tools/make_mutant.py` writes an export with one part removed; the
smoke must fail on it. `game/tools/ci.sh` runs all of this (and the builds and the screenshot tour) for CI.

## Builds

`ci.sh build` writes `build/furniture-sim-macos.zip` (arm64, unsigned, so the first launch needs right-click, Open)
and `build/furniture-sim-linux.tar.gz`, each with a `.sha256`. Publishing them as release assets is not automated yet.
