#!/usr/bin/env bash
# Regenerate library, schematics and *placed (unrouted)* PCBs from hw/scripts/design.py.
# WARNING: overwrites hw/<board>/<board>.kicad_pcb (routing is lost).
set -euo pipefail
cd "$(dirname "$0")/.."
tools/kicad.sh bash -c 'python3 hw/scripts/gen_lib.py && python3 hw/scripts/gen_sch.py "$@" &&
  for b in ${@:-carrier mic}; do python3 hw/scripts/gen_pcb.py $b; done' _ "$@"
