#!/usr/bin/env bash
# Run a command inside the pinned KiCad container with the repo mounted at /w.
# Memory-capped so it can't starve the host.
set -euo pipefail
IMAGE="${KICAD_IMAGE:-kicad/kicad:9.0.9}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec docker run --rm -i -m "${KICAD_MEM:-900m}" -u "$(id -u):$(id -g)" \
  -e HOME=/tmp -v "$ROOT":/w -w /w "$IMAGE" "$@"
