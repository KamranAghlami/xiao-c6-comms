#!/usr/bin/env bash
# Checks + outputs for every board. Same script locally (tools/kicad.sh) and in CI.
#   ERC  : fail on any error
#   DRC  : fail on any error or schematic-parity issue; unrouted nets allowed
#          only while ALLOW_UNROUTED=1 (placement phase)
#   out  : schematic PDF, 2D top/bottom PNGs, (FAB=1) gerbers/drill/BOM/CPL
# usage: hw/scripts/ci.sh [outdir]   (default build/)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HW="$(dirname "$HERE")"
OUT="$(realpath -m "${1:-build}")"
mkdir -p "$OUT"
BOARDS="${BOARDS:-carrier}"
status=0

for b in $BOARDS; do
  d="$HW/$b"; mkdir -p "$OUT/$b"
  echo "::group::$b ERC"
  kicad-cli sch erc --format json --severity-all -o "$OUT/$b/erc.json" "$d/$b.kicad_sch" >/dev/null
  python3 "$HERE/check_reports.py" erc "$OUT/$b/erc.json" || status=1
  echo "::endgroup::"

  echo "::group::$b DRC"
  kicad-cli pcb drc --format json --schematic-parity --severity-all \
    -o "$OUT/$b/drc.json" "$d/$b.kicad_pcb" >/dev/null
  python3 "$HERE/check_reports.py" drc "$OUT/$b/drc.json" ${ALLOW_UNROUTED:+--allow-unrouted} || status=1
  echo "::endgroup::"

  kicad-cli sch export pdf -o "$OUT/$b/${b}_schematic.pdf" "$d/$b.kicad_sch" >/dev/null
  "$HERE/render.sh" "$b" "$OUT/img"

  if [ "${FAB:-0}" = "1" ]; then
    f="$OUT/$b/fab"; rm -rf "$f"; mkdir -p "$f/gerbers"
    kicad-cli pcb export gerbers --no-protel-ext --subtract-soldermask \
      -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
      -o "$f/gerbers/" "$d/$b.kicad_pcb" >/dev/null
    kicad-cli pcb export drill --format excellon --excellon-separate-th -o "$f/gerbers/" "$d/$b.kicad_pcb" >/dev/null
    kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp \
      -o "$f/${b}_cpl_raw.csv" "$d/$b.kicad_pcb" >/dev/null
    kicad-cli sch export bom --fields 'Value,Reference,Footprint,LCSC,MPN,${QUANTITY}' \
      --labels 'Comment,Designator,Footprint,LCSC Part #,MPN,Qty' --group-by Value,Footprint,LCSC \
      --exclude-dnp -o "$f/${b}_bom.csv" "$d/$b.kicad_sch" >/dev/null
    python3 "$HERE/jlc_cpl.py" "$f/${b}_cpl_raw.csv" "$f/${b}_cpl.csv"
    (cd "$f/gerbers" && python3 -c "import shutil;shutil.make_archive('../${b}_gerbers','zip','.')")
  fi
done
exit $status
