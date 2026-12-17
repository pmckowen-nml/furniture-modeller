# Prior art (research fan-out, 2026-11-30)

Two independent web-research agents. Tags: **[V]** page opened, **[S]** search snippet only, **[G]** general
knowledge or inference, unsourced. Anything tagged [S] or [G] is a default to be confirmed, not a fact.

## Decisions taken from this
| Area | Decision | Basis |
|---|---|---|
| 2D sheet nesting | Use **PackingSolver** (MIT, C++ with a pip package and CLI): `rectangleguillotine` with kerf, trims, stages, per-item grain lock; its cut-tree output maps to ordered saw cuts | [V] github.com/fontanf/packingsolver |
| 1D boards and tube | Own best-fit-decreasing first (small, testable). Candidate upgrade: the `bin-packing` Rust crate (MIT; exact column generation with a lower bound, so a plan can report its gap to optimal). It is young and single-author: pin it | [V] crates.io, README read at 0.3.0 |
| Material taxonomy | Follow OpenCutList's split (ideas only, the code is GPL-3): solid wood bought rough by volume with oversize and a waste coefficient; dimensional board bought as fixed sections and lengths; sheet goods with grain flag; edge banding; hardware counted per part and rounded up to packs | [V] docs.opencutlist.org |
| Joints | Typed joint spec per joint site with validation (site reuse, collisions, loop closure), proportional sizing (tenon = fraction of stock). No machine-readable joint rule catalogue exists: ours is new work, one citation per rule | [V] cadbuildr-woodworking metadata (no licence: ideas only), JointSCAD |
| Service shape | Separate `calculate` and `generate` (diagram) steps, one schema for JSON/YAML | [V] opcut (GPL-3: reimplement) |
| Design file format | No established YAML/JSON furniture format was found. Ours is new | both agents |
| Fabric layout | Box-cushion parts are rectangles, so a shelf/skyline strip packer is enough at first. For outlines later: **sparrow** (MIT, Rust, fixed-width strip, per-item allowed rotations, `spyrrow` Python wrapper) | [V] github.com/JeroenGar/sparrow |
| Not suitable | rectpack (no kerf, abandoned 2021), Seamly2D layout (GPL, ignores grainline [S]), cut-optimizer-1d/2d (dormant) | [V]/[S] |

## Nominal vs actual lumber
No reusable Python dataset found. Build a small table from the PS 20 standard in `catalog/`.
Board feet = nominal thickness (in) × nominal width (in) × length (ft) ÷ 12.

## Cushions
- Density (lb/ft³) governs life, not feel: 0.8–1.5 fair, 1.6–2.4 good, 2.5–3.5 high quality [V foambymail.com].
- ILD = pounds to compress a 4 in sample by 25%. Seats: 36 medium, 50 firm, 70 extra firm; firm at least 3 in thick,
  medium at least 4 in [V]. Backs softer; ILD 20–30 is [G].
- Foam is cut oversize: finished cushion + 1 in in length, width and height [V Woodcraft cut list].
- Dacron wrap: one piece (2L + H) × W over top, front and bottom [V Woodcraft].
- Foam sheet sizes (24 × 72, 24 × 108, 30 × 72, 24 × 96 in; 1–6 in thick) are [S]: a supplier table, not constants.

## Box cushion cover (finished L × W × H, zipper at the back) [V Woodcraft]
| Part | Qty | Size (in) |
|---|---|---|
| Faceplate | 2 | (L + 1) × (W + 1) |
| Boxing | 1 | (2L + W) × (H + 3/4) |
| Zipper boxing | 2 | (W + 6) × (H/2 + 7/8) |
| Welt strip (bias) | 2 | (2L + 2W + 3) × 1-3/4 |
| Welt cord | 2 | 2L + 2W + 3 |
| Zipper | 1 | W + 8 |

Seam allowance 1/2 in, welt cord 5/32 in, zipper #4.5 [V]. Another maker sews plates at 3/8 in and cuts the zipper
2 in shorter than the width [S]: seam allowance and the zipper rule are parameters, not constants.
Pattern repeat: extra % = 2 × repeat in inches [V]. Yardage on 54 in fabric: no sourced formula; packed length ÷ 36
rounded up to 1/4 yd [G]. Nap: napped fabric rotation 0° only, plain 0/180°, railroaded 90° [G].

## Suspension (weakly sourced)
Sinuous springs 8–9 gauge seats, 11 gauge backs [S]; 4–5 in on centre [G]. Jute webbing 3.5 in, interwoven, gaps
of 1 in or less [G]. Elastic webbing 2 in, about 10% stretch [G]. Plywood deck 1/2–3/4 in with vent holes [G].
All spacing values ship as editable rules flagged `unverified`.

## Steel
- Tube walls: 16 ga = 0.065 in, 14 ga = 0.083, 11 ga = 0.120 [S]. Stock lengths 20 or 24 ft: a per-supplier field.
- Weight: prefer a lookup table. The formula lb/ft = 3.403 × (outer area − inner area in in²) over-predicts thick
  walls (2×2×1/4: 5.96 calculated vs 5.41 tabulated) [V metalsusa.com chart].
- Kerf is a per-tool parameter (abrasive wheel, cold saw, band saw differ) [S]/[G].
- Mitres: store long-point length; short point = long − w·tan θ per end [G]. Weld length: T-joint 2(a + b);
  mitre at θ: 2a/cos θ + 2b [G]. Vent closed tubes before welding [G].

## Consumables the BOM must carry [G unless noted]
Thread (bonded nylon V-69 indoors, polyester V-92 outdoors), zipper chain and pulls (#4.5 [V]), welt cord 5/32 in
[V], staples, cambric dust cover, webbing, edge roll, spray adhesive, Dacron, tack strip, spring clips.

## Gaps
No authoritative spring or webbing spacing table; no sourced yardage formula; a second cover-patterning source
could not be opened. These rules need hands-on practice or a book reference before they are trusted.
