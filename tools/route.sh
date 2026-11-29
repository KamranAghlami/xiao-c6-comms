#!/usr/bin/env bash
# Full board flow: regenerate placed PCB + GND fanout -> Freerouting -> import -> GND pours.
#   tools/route.sh            # autoroute from scratch (~2 min on 1 vCPU)
#   REUSE_SES=1 tools/route.sh  # re-import build/carrier.ses (placement must be unchanged)
set -euo pipefail
cd "$(dirname "$0")/.."
B=carrier
FR_VER=2.5.0
mkdir -p build/tools
tools/kicad.sh bash -c "python3 hw/scripts/gen_lib.py && python3 hw/scripts/gen_sch.py && python3 hw/scripts/gen_pcb.py $B --dsn /w/build/$B.dsn"
if [ "${REUSE_SES:-0}" != 1 ]; then
  [ -f build/tools/freerouting-$FR_VER.jar ] || curl -sfL -o build/tools/freerouting-$FR_VER.jar \
    "https://github.com/freerouting/freerouting/releases/download/v$FR_VER/freerouting-$FR_VER.jar"
  docker run --rm -m 800m -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/build:/b" eclipse-temurin:25-jre \
    java -Xmx550m -jar /b/tools/freerouting-$FR_VER.jar -de /b/$B.dsn -do /b/$B.ses \
    -mp "${PASSES:-40}" -mt 1 --gui.enabled=false 2>&1 | grep -E "could not be routed|Net '|stage completed|saved" || true
fi
tools/kicad.sh bash -c "python3 hw/scripts/gen_pcb.py $B --ses /w/build/$B.ses && python3 hw/scripts/gen_pcb.py $B --pours"
