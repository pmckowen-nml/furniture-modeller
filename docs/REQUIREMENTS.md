# Requirements

The goal: a tool that helps build furniture, covering the woodworking (or welding), the cushions and the
sewing. A piece is described once, as data, with layers; everything a maker needs is derived from that
document: the bill of materials, the cutting plans, the build steps and the checks. A Godot workshop shows
the same document in 3D, step by step.

| # | Requirement | Status |
|---|---|---|
| R1 | Furniture models with layers, across a wide variety of furniture types | Schema v1 and three seed designs; the wider type library is planned |
| R2 | Covers woodworking, welding, cushions and sewing | Frame layers done; cushion and cover derivations planned |
| R3 | A core library with a CLI, and a separate 3D viewer that holds no furniture logic | Done: `furniture_core`, `game/` |
| R4 | Bill of materials | Done: `furniture bom` |
| R5 | Steps in cutting materials | Done: `furniture cuts` (1D and 2D cut plans) |
| R6 | Create, read, update and delete designs from an app and tools | CLI reads and checks designs; an API and app are planned |
| R7 | Reliable and effective: every derivation is checked and tested before more is built on it | Checks, golden files, mutants |
