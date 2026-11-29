#!/usr/bin/env bash
# Flat 2D top/bottom views (copper + mask + silk + fab outlines/refs) as PNG.
# usage: render.sh <board> <outdir>     (run inside the KiCad+rsvg container)
set -euo pipefail
b="$1"; out="$2"; mkdir -p "$out"
pcb="$(dirname "$0")/../$b/$b.kicad_pcb"
common=(--mode-single --page-size-mode 2 --exclude-drawing-sheet --drill-shape-opt 2 --sp)
kicad-cli pcb export svg "${common[@]}" -l Edge.Cuts,F.Cu,F.Mask,F.SilkS,F.Fab \
  -o "$out/${b}_top.svg" "$pcb" >/dev/null
kicad-cli pcb export svg "${common[@]}" --mirror -l Edge.Cuts,B.Cu,B.Mask,B.SilkS,B.Fab \
  -o "$out/${b}_bottom.svg" "$pcb" >/dev/null
for s in top bottom; do
  rsvg-convert -w "${RENDER_W:-1000}" -b '#0d1b2a' "$out/${b}_$s.svg" -o "$out/${b}_$s.png"
done
echo "rendered $out/${b}_{top,bottom}.png"
