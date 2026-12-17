"""Write a mutant export: one part removed from `parts` (steps and sizes untouched). The smoke must fail on it.

usage: python game/tools/make_mutant.py game/data/bookcase.json OUT.json

The part removed is one whose removal leaves the bounding box unchanged, so the smoke has to catch it through the
step and part-count checks and not only through the size check."""
import json
import sys


def bbox(parts):
    lo = [min(p["pos_mm"][k] for p in parts) for k in range(3)]
    hi = [max(p["pos_mm"][k] + p["size_mm"][k] for p in parts) for k in range(3)]
    return lo, hi


def mutate(data: dict) -> dict:
    parts = data["parts"]
    full = bbox(parts)
    for i in range(len(parts) - 1, -1, -1):
        rest = parts[:i] + parts[i + 1:]
        if rest and bbox(rest) == full:
            data = dict(data, parts=rest)
            return data
    return dict(data, parts=parts[:-1])


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[0]) as fh:
        data = json.load(fh)
    with open(argv[1], "w") as fh:
        json.dump(mutate(data), fh, indent=2, sort_keys=True)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
