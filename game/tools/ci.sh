#!/bin/sh
# Game CI, run from the repo root: ./game/tools/ci.sh {assets|bundle|smoke|mutant|build|tour}
# GODOT is the Godot 4.7.x binary (default: godot). The macOS preset and the smoke use the same renderer,
# "forward_plus" (project.godot); --headless swaps in the dummy display driver only.
set -eu
GODOT="${GODOT:-godot}"
PY="${PYTHON:-.venv/bin/python}"
RENDERER="forward_plus"
OUT="${OUT:-build}"

case "${1:-}" in
assets)
    "$PY" game/tools/assets/lint.py
    ;;
bundle)
    # The bundled exports are derived output: regenerate and require no difference.
    "$PY" -m furniture_core.bundle game/data
    git diff --exit-code -- game/data
    ;;
smoke)
    "$GODOT" --headless --path game --import
    "$GODOT" --headless --rendering-method "$RENDERER" --path game res://scenes/smoke.tscn
    for f in game/data/*.json; do
        slug=$(basename "$f" .json)
        [ "$slug" = index ] && continue
        "$GODOT" --headless --rendering-method "$RENDERER" --path game res://scenes/smoke.tscn -- "--design=$slug"
    done
    ;;
mutant)
    # A mutant export with one part removed must make the smoke fail.
    mkdir -p "$OUT"
    for f in game/data/*.json; do
        slug=$(basename "$f" .json)
        [ "$slug" = index ] && continue
        "$PY" game/tools/make_mutant.py "$f" "$OUT/$slug.mutant.json"
        if "$GODOT" --headless --rendering-method "$RENDERER" --path game res://scenes/smoke.tscn -- \
            "--export=$(pwd)/$OUT/$slug.mutant.json"; then
            echo "mutant $slug passed the smoke: the smoke is blind to a missing part" >&2
            exit 1
        fi
        echo "mutant $slug refused, as it must be"
    done
    ;;
build)
    # Needs the Godot export templates for the same version. Output: build/furniture-sim-macos.zip and
    # build/furniture-sim-linux/, with a sha256 file for each.
    mkdir -p "$OUT/furniture-sim-linux"
    "$GODOT" --headless --path game --export-release "macOS" "../$OUT/furniture-sim-macos.zip"
    "$GODOT" --headless --path game --export-release "Linux" "../$OUT/furniture-sim-linux/furniture-sim.x86_64"
    (cd "$OUT" && tar czf furniture-sim-linux.tar.gz furniture-sim-linux)
    (cd "$OUT" && sha256sum furniture-sim-macos.zip > furniture-sim-macos.zip.sha256 \
        && sha256sum furniture-sim-linux.tar.gz > furniture-sim-linux.tar.gz.sha256)
    cat "$OUT"/*.sha256
    ;;
tour)
    # Needs a renderer: run under xvfb-run. OpenGL here because CI runners usually have no Vulkan device;
    # the smoke above is what pins "forward_plus".
    mkdir -p "$OUT/tour"
    "$GODOT" --rendering-driver opengl3 --rendering-method gl_compatibility --path game res://scenes/tour.tscn -- \
        "--out=$(pwd)/$OUT/tour"
    ls "$OUT/tour"
    ;;
*)
    echo "usage: $0 {assets|bundle|smoke|mutant|build|tour}" >&2
    exit 2
    ;;
esac
