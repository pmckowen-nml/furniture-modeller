#!/bin/sh
# Screenshot tour on a desktop: game/tools/tour.sh OUT_DIR [SLUG]. TOUR_CLEAN=1 hides HUD, labels and dimensions.
# Uses the OpenGL renderer: on macOS a Metal window that is not on the visible desktop gets no frames and the
# run never ends. The picture is drawn off-screen at full size (tour.gd), the window is only a carrier.
set -eu
OUT="$1"; mkdir -p "$OUT"
ARGS="--out=$OUT"; [ -n "${2:-}" ] && ARGS="$ARGS --design=$2"
[ -n "${TOUR_CLEAN:-}" ] && ARGS="$ARGS --clean"
${GODOT:-godot} --rendering-driver opengl3 --rendering-method gl_compatibility --resolution 280x170 \
    --path "$(dirname "$0")/.." res://scenes/tour.tscn -- $ARGS > "$OUT/tour.log" 2>&1 &
PID=$!; N=0
while kill -0 $PID 2>/dev/null; do
    sleep 2; N=$((N+2))
    [ $N -gt "${TOUR_TIMEOUT:-120}" ] && { kill $PID; echo "tour did not finish" >&2; exit 1; }
done
ls "$OUT"
